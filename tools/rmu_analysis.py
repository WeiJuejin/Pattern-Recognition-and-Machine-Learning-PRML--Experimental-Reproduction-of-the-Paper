# -*- coding: utf-8 -*-
"""RMU（Residual Marginal Utility，残差更新边际效用）指标计算。

对单个训练完成的 ViT 检查点计算三组指标（全部在验证集上，冻结主体参数）：

指标一：残差更新幅度
    R_l^attn = ||Δ_l^attn||₂ / (||x_l||₂+ε)，  Δ_l^attn = z_l - x_l
    R_l^mlp  = ||Δ_l^mlp||₂ / (||z_l||₂+ε)，   Δ_l^mlp  = x_{l+1} - z_l
    R_l^block= ||x_{l+1}-x_l||₂ / (||x_l||₂+ε)
    分别按 CLS Token（向量 L2）与全部 Token（Frobenius）统计，
    逐图像计算后取均值与标准差。

指标二：局部任务收益（线性 Probe）
    在 Block 输入 CLS 表示 x_l 与输出 CLS 表示 x_{l+1} 上分别训练独立线性分类头
    （特征用训练集统计量标准化，Probe 在训练集特征上训练、验证集特征上评估），
    U_l^local = CE_probe(x_l) - CE_probe(x_{l+1})，正值表示该 Block 提升了线性可分性。
    同时记录 Probe 准确率。

指标三：全局任务收益（单 Block 推理跳过）
    U_l^global = CE_val^{(-l)} - CE_val，正值表示跳过该 Block 后验证损失上升
    （原模型依赖该层）。同时记录准确率变化，并保存逐样本交叉熵用于困难样本分析。

用法：python tools/rmu_analysis.py --results results/rmu_s0
输出：results/<exp_id>/rmu_metrics.json 与 rmu_metrics.csv
"""
import argparse
import csv
import json
import os
import sys

import numpy as np
import torch
import torch.nn as nn

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.data import load_all
from src.vit import build_model

EPS = 1e-8


# ---------------- 前向工具 ----------------
@torch.no_grad()
def forward_track(model, x):
    """前向并返回各阶段表示：positions = [x_0, z_0, x_1, z_1, ..., z_{L-1}, x_L]。"""
    B = x.shape[0]
    h = model.patch_embed(x).flatten(2).transpose(1, 2)
    h = torch.cat([model.cls_token.expand(B, -1, -1), h], dim=1) + model.pos_embed
    positions = [h]
    for blk in model.blocks:
        z = blk.ln1(h)
        z = h + blk.alpha_attn() * blk.attn(z)
        h2 = blk.ln2(z)
        h2 = z + blk.alpha_mlp() * blk.mlp(h2)
        positions.append(z)
        positions.append(h2)
        h = h2
    return positions  # 长度 2L+1


@torch.no_grad()
def forward_skip(model, x, skip_idx):
    """跳过第 skip_idx 个 Block 的前向。"""
    B = x.shape[0]
    h = model.patch_embed(x).flatten(2).transpose(1, 2)
    h = torch.cat([model.cls_token.expand(B, -1, -1), h], dim=1) + model.pos_embed
    for li, blk in enumerate(model.blocks):
        if li == skip_idx:
            continue
        z = blk.ln1(h)
        z = h + blk.alpha_attn() * blk.attn(z)
        h2 = blk.ln2(z)
        h2 = z + blk.alpha_mlp() * blk.mlp(h2)
        h = h2
    h = model.ln_f(h)
    return model.head(h[:, 0])


@torch.no_grad()
def forward_cls_positions(model, x):
    """返回各 Block 输入/输出的 CLS 表示：cls[l] = x_l 的 CLS（l=0..L）。"""
    B = x.shape[0]
    h = model.patch_embed(x).flatten(2).transpose(1, 2)
    h = torch.cat([model.cls_token.expand(B, -1, -1), h], dim=1) + model.pos_embed
    cls_list = [h[:, 0].clone()]
    for blk in model.blocks:
        z = blk.ln1(h)
        z = h + blk.alpha_attn() * blk.attn(z)
        h2 = blk.ln2(z)
        h2 = z + blk.alpha_mlp() * blk.mlp(h2)
        h = h2
        cls_list.append(h[:, 0].clone())
    return cls_list


@torch.no_grad()
def eval_loss_acc(model, batcher, device, skip_idx=None, per_sample=False):
    """在数据集上评估（可跳过某 Block），返回 (CE均值, 准确率, 逐样本CE)。"""
    model.eval()
    ce_sum, correct, n = 0.0, 0, 0
    per = []
    for x, y in batcher:
        x, y = x.to(device), y.to(device)
        if skip_idx is None:
            logits = model(x)
        else:
            logits = forward_skip(model, x, skip_idx)
        ce = nn.functional.cross_entropy(logits, y, reduction="none")
        ce_sum += float(ce.sum())
        correct += int((logits.argmax(1) == y).sum())
        n += y.numel()
        if per_sample:
            per.append(ce.cpu())
    return ce_sum / n, correct / n, torch.cat(per) if per_sample else None


# ---------------- 指标一：更新幅度 ----------------
@torch.no_grad()
def magnitudes_per_block(model, batcher, device, L):
    """按 Block 统计更新幅度比（逐图像比值的均值/标准差）。返回 out[l][key]。"""
    acc = {l: {k: [] for k in ("attn_cls", "attn_all", "mlp_cls", "mlp_all",
                               "block_cls", "block_all")}
           for l in range(L)}
    for x, _ in batcher:
        x = x.to(device)
        pos = forward_track(model, x)
        for l in range(L):
            xl, zl, xl1 = pos[2 * l], pos[2 * l + 1], pos[2 * l + 2]
            pairs = (("attn", zl - xl, xl), ("mlp", xl1 - zl, zl), ("block", xl1 - xl, xl))
            for key, d, base in pairs:
                acc[l][f"{key}_cls"].extend(
                    (d[:, 0].norm(dim=1) / (base[:, 0].norm(dim=1) + EPS)).cpu().tolist())
                acc[l][f"{key}_all"].extend(
                    (d.flatten(1).norm(dim=1) / (base.flatten(1).norm(dim=1) + EPS)).cpu().tolist())
    out = {}
    for l in range(L):
        out[l] = {k: {"mean": float(np.mean(v)), "std": float(np.std(v))}
                  for k, v in acc[l].items()}
    return out


# ---------------- 指标二：线性 Probe ----------------
def extract_cls_features(model, batcher, device, L):
    """提取所有图像在各 Block 输入/输出的 CLS 特征。返回 (N, L+1, D) 数组与标签。"""
    model.eval()
    feats, labels = [], []
    for x, y in batcher:
        x = x.to(device)
        cls_list = forward_cls_positions(model, x)
        feats.append(torch.stack(cls_list, dim=1).cpu())  # (B, L+1, D)
        labels.append(y)
    return torch.cat(feats).numpy(), torch.cat(labels).numpy()


def train_probe(feats_train, y_train, feats_val, y_val, seed=0, epochs=150, lr=5e-3, bs=8192):
    """训练一个线性 Probe（特征已标准化），返回验证 (CE, acc, 逐样本CE, 预测)。"""
    torch.manual_seed(seed)
    D = feats_train.shape[1]
    C = int(y_train.max()) + 1
    xt = torch.tensor(feats_train, dtype=torch.float32)
    yt = torch.tensor(y_train, dtype=torch.long)
    xv = torch.tensor(feats_val, dtype=torch.float32)
    yv = torch.tensor(y_val, dtype=torch.long)
    head = nn.Linear(D, C)
    opt = torch.optim.Adam(head.parameters(), lr=lr)
    n = xt.shape[0]
    g = torch.Generator().manual_seed(seed)
    for ep in range(epochs):
        perm = torch.randperm(n, generator=g)
        for s in range(0, n, bs):
            idx = perm[s:s + bs]
            opt.zero_grad()
            loss = nn.functional.cross_entropy(head(xt[idx]), yt[idx])
            loss.backward()
            opt.step()
    with torch.no_grad():
        logits = head(xv)
        ce_per = nn.functional.cross_entropy(logits, yv, reduction="none")
        ce = float(ce_per.mean())
        acc = float((logits.argmax(1) == yv).float().mean())
        pred = logits.argmax(1)
    return ce, acc, ce_per.numpy(), pred.numpy()


def probe_utilities(model, train_b, val_b, device, L, seed):
    """提取特征并逐位置训练 Probe，返回每位置 CE/acc 与逐位置逐样本 CE。"""
    print("  提取训练集特征...", flush=True)
    ft, yt = extract_cls_features(model, train_b, device, L)
    print("  提取验证集特征...", flush=True)
    fv, yv = extract_cls_features(model, val_b, device, L)
    # 标准化：仅用训练集统计量
    mu = ft.mean(axis=0, keepdims=True)      # (1, L+1, D)
    sd = ft.std(axis=0, keepdims=True) + 1e-8
    ft_n = (ft - mu) / sd
    fv_n = (fv - mu) / sd
    positions = {}
    per_ce = {}
    for p in range(L + 1):
        ce, accf, ce_per, _ = train_probe(
            ft_n[:, p, :], yt, fv_n[:, p, :], yv, seed=seed + p)
        positions[p] = {"ce": ce, "acc": accf}
        per_ce[p] = ce_per.tolist()
        print(f"  Probe x_{p}: CE={ce:.4f} acc={accf:.4f}", flush=True)
    return positions, per_ce


# ---------------- 主流程 ----------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", required=True)
    ap.add_argument("--batch", type=int, default=256)
    args = ap.parse_args()

    res_dir = args.results
    with open(os.path.join(res_dir, "config.json"), encoding="utf-8") as f:
        cfg = json.load(f)
    depth = cfg["depth"]
    device = "cpu"
    # 分析在训练结束后单独运行，可使用更多线程
    torch.set_num_threads(max(8, cfg.get("threads", 4)))

    model = build_model(cfg)
    sd = torch.load(os.path.join(res_dir, "ckpt_best.pt"), map_location="cpu", weights_only=False)
    model.load_state_dict(sd["model"])
    model.eval()

    # 数据划分种子固定；Batcher 用与训练一致的模型种子
    _, val_b, _ = load_all(cfg["data_root"], args.batch, cfg["seed"])
    from src.data import load_cifar10, stratified_split, EvalBatcher
    train_x, train_y, _, _ = load_cifar10(cfg["data_root"])
    tr_idx, _ = stratified_split(train_y)
    train_b = EvalBatcher(train_x[tr_idx], train_y[tr_idx], args.batch)

    print(f"[{cfg['exp_id']}] 指标一：残差更新幅度...", flush=True)
    mags = magnitudes_per_block(model, val_b, device, depth)

    print(f"[{cfg['exp_id']}] 指标三：单 Block 跳过消融...", flush=True)
    ce_base, acc_base, ce_per_base = eval_loss_acc(model, val_b, device, per_sample=True)
    global_util = {}
    per_ce_skip = {}
    for l in range(depth):
        ce_l, acc_l, _ = eval_loss_acc(model, val_b, device, skip_idx=l)
        global_util[l] = {"d_ce": ce_l - ce_base, "d_acc": acc_base - acc_l,
                          "ce_skip": ce_l, "acc_skip": acc_l}
        # 逐样本 CE（用于困难样本分析）
        _, _, per_l = eval_loss_acc(model, val_b, device, skip_idx=l, per_sample=True)
        per_ce_skip[l] = per_l.numpy().tolist()
        print(f"  跳过 Block{l}: dCE={global_util[l]['d_ce']:+.4f} dAcc={global_util[l]['d_acc']:+.4f}",
              flush=True)

    print(f"[{cfg['exp_id']}] 指标二：线性 Probe...", flush=True)
    positions, per_ce_pos = probe_utilities(model, train_b, val_b, device, depth, cfg["seed"])
    local_util = {l: positions[l]["ce"] - positions[l + 1]["ce"] for l in range(depth)}
    local_acc = {l: positions[l + 1]["acc"] - positions[l]["acc"] for l in range(depth)}

    base_ce_per = ce_per_base.numpy()
    thresh = np.quantile(base_ce_per, 0.8)
    hard_mask = base_ce_per >= thresh
    hard = {
        "hard_frac": float(hard_mask.mean()),
        "global_util_hard": {l: float(np.mean(np.array(per_ce_skip[l])[hard_mask] - base_ce_per[hard_mask]))
                             for l in range(depth)},
        "global_util_normal": {l: float(np.mean(np.array(per_ce_skip[l])[~hard_mask] - base_ce_per[~hard_mask]))
                               for l in range(depth)},
        "local_util_hard": {l: float(np.mean(np.array(per_ce_pos[l])[hard_mask] -
                                             np.array(per_ce_pos[l + 1])[hard_mask]))
                            for l in range(depth)},
        "local_util_normal": {l: float(np.mean(np.array(per_ce_pos[l])[~hard_mask] -
                                               np.array(per_ce_pos[l + 1])[~hard_mask]))
                              for l in range(depth)},
    }

    result = {
        "exp_id": cfg["exp_id"],
        "seed": cfg["seed"],
        "depth": depth,
        "val_ce_base": ce_base, "val_acc_base": acc_base,
        "magnitudes": {str(l): mags[l] for l in range(depth)},
        "probes": {str(p): positions[p] for p in range(depth + 1)},
        "local_utility_ce": {str(l): local_util[l] for l in range(depth)},
        "local_utility_acc": {str(l): local_acc[l] for l in range(depth)},
        "global_utility": {str(l): global_util[l] for l in range(depth)},
        "hard_easy": hard,
        "params": sum(p.numel() for p in model.parameters()),
    }
    with open(os.path.join(res_dir, "rmu_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=1)

    # CSV 汇总
    with open(os.path.join(res_dir, "rmu_metrics.csv"), "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["block", "R_attn_cls", "R_mlp_cls", "R_block_cls",
                    "R_attn_all", "R_mlp_all", "R_block_all",
                    "probe_ce_in", "probe_ce_out", "probe_acc_in", "probe_acc_out",
                    "U_local_ce", "U_local_acc", "U_global_dce", "U_global_dacc"])
        for l in range(depth):
            m = mags[l]
            w.writerow([l,
                        f"{m['attn_cls']['mean']:.4f}", f"{m['mlp_cls']['mean']:.4f}",
                        f"{m['block_cls']['mean']:.4f}",
                        f"{m['attn_all']['mean']:.4f}", f"{m['mlp_all']['mean']:.4f}",
                        f"{m['block_all']['mean']:.4f}",
                        f"{positions[l]['ce']:.4f}", f"{positions[l+1]['ce']:.4f}",
                        f"{positions[l]['acc']:.4f}", f"{positions[l+1]['acc']:.4f}",
                        f"{local_util[l]:.4f}", f"{local_acc[l]:.4f}",
                        f"{global_util[l]['d_ce']:.4f}", f"{global_util[l]['d_acc']:.4f}"])
    print(f"[{cfg['exp_id']}] RMU 指标完成 -> rmu_metrics.json / rmu_metrics.csv")


if __name__ == "__main__":
    main()
