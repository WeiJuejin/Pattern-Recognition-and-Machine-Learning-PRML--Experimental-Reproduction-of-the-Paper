# -*- coding: utf-8 -*-
"""训练入口：python -m src.train --config <config.json> --out <results_dir>

训练配置（AdamW + warmup 余弦退火）、每个 epoch 的指标与训练动态统计、
最优检查点保存与最终测试集评估（Accuracy / Macro-F1 / 逐类指标 / 混淆矩阵）。

组间公平性：数据划分种子固定（data.SPLIT_SEED），仅模型初始化与增强顺序随 --seed 变化；
梯度裁剪对所有实验组统一启用（max_norm=1.0）。
"""
import argparse
import ctypes
import json
import math
import os
import platform
import random
import sys
import time

import numpy as np
import torch
import torch.nn as nn

from src.data import load_all
from src.vit import build_model


def set_seed(seed: int):
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)


def warmup_cosine_lambda(step: int, warmup_steps: int, total_steps: int, eta_min_ratio: float = 0.0033):
    if step < warmup_steps:
        return step / max(1, warmup_steps)
    t = (step - warmup_steps) / max(1, total_steps - warmup_steps)
    cos = 0.5 * (1.0 + math.cos(math.pi * min(1.0, t)))
    return eta_min_ratio + (1.0 - eta_min_ratio) * cos


def param_grad_norms(model: nn.Module, depth: int):
    """按 block × 模块（attn/mlp）计算参数梯度 L2 范数。"""
    ga = [0.0] * depth
    gm = [0.0] * depth
    for i, blk in enumerate(model.blocks):
        s = 0.0
        for p in list(blk.attn.parameters()) + list(blk.ln1.parameters()):
            if p.grad is not None:
                s += float(p.grad.detach().float().pow(2).sum())
        ga[i] = math.sqrt(s)
        s = 0.0
        for p in list(blk.mlp.parameters()) + list(blk.ln2.parameters()):
            if p.grad is not None:
                s += float(p.grad.detach().float().pow(2).sum())
        gm[i] = math.sqrt(s)
    return ga, gm


@torch.no_grad()
def evaluate(model, batcher, device):
    model.eval()
    loss_sum, correct, n = 0.0, 0, 0
    all_pred, all_y = [], []
    ce = nn.functional.cross_entropy
    for x, y in batcher:
        x, y = x.to(device), y.to(device)
        logits = model(x)
        loss_sum += float(ce(logits, y, reduction="sum"))
        pred = logits.argmax(1)
        correct += int((pred == y).sum())
        n += y.numel()
        all_pred.append(pred.cpu())
        all_y.append(y.cpu())
    return loss_sum / n, correct / n, torch.cat(all_pred), torch.cat(all_y)


def forward_with_activations(model, x):
    """逐 block 前向并 retain_grad，返回 (logits, [各 block 输出张量])。
    block_io[0] 为 Patch Embedding+位置编码输出（X_0），block_io[l] 为第 l 个 Block 输出。"""
    B = x.shape[0]
    h = model.patch_embed(x).flatten(2).transpose(1, 2)
    h = torch.cat([model.cls_token.expand(B, -1, -1), h], dim=1) + model.pos_embed
    h.retain_grad()
    block_io = [h]
    for blk in model.blocks:
        h = blk(h)
        h.retain_grad()
        block_io.append(h)
    h = model.ln_f(h)
    logits = model.head(h[:, 0])
    return logits, block_io


def fixed_batch_analysis(model, x_fixed, y_fixed, device, depth):
    """在固定验证批上：收集残差分支 RMS 统计 + 反向传播得到 H_l 与参数梯度。"""
    model.eval()
    x, y = x_fixed.to(device), y_fixed.to(device)
    stats = []
    with torch.no_grad():  # 1) 前向收集残差分支 RMS（无需梯度）
        model(x, collect=stats)
    # 2) 带梯度的前向（retain_grad）+ 反向，得到 H_l 与参数梯度
    logits, block_io = forward_with_activations(model, x)
    loss = nn.functional.cross_entropy(logits, y)
    model.zero_grad(set_to_none=True)
    loss.backward()
    h_norms = [float(t.grad.detach().pow(2).sum().sqrt()) if t.grad is not None else 0.0
               for t in block_io]
    ga, gm = param_grad_norms(model, depth)
    model.zero_grad(set_to_none=True)
    return {"rms": stats, "h_grads": h_norms, "grad_attn_fixed": ga, "grad_mlp_fixed": gm,
            "loss_fixed": float(loss)}


def macro_f1_and_perclass(y_true, y_pred, num_classes=10):
    y_true = y_true.numpy()
    y_pred = y_pred.numpy()
    conf = np.zeros((num_classes, num_classes), dtype=np.int64)
    for t, p in zip(y_true, y_pred):
        conf[t, p] += 1
    per = {}
    f1s = []
    for c in range(num_classes):
        tp = conf[c, c]
        fp = conf[:, c].sum() - tp
        fn = conf[c, :].sum() - tp
        prec = tp / max(1, tp + fp)
        rec = tp / max(1, tp + fn)
        f1 = 2 * prec * rec / max(1e-12, prec + rec)
        f1s.append(f1)
        per[str(c)] = {"acc": float(conf[c].sum() and tp / conf[c].sum()),
                       "precision": float(prec), "recall": float(rec), "f1": float(f1)}
    return float(np.mean(f1s)), per, conf.tolist()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", required=True)
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    with open(args.config, encoding="utf-8") as f:
        cfg = json.load(f)
    with open(os.path.join(args.out, "config.json"), "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)

    seed = cfg["seed"]
    set_seed(seed)
    torch.set_num_threads(cfg.get("threads", 4))
    device = "cpu"

    # 训练期间阻止系统空闲休眠（仅 Windows；不阻止用户手动关机）
    if sys.platform == "win32":
        try:
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000 | 0x00000001 | 0x00000040)
        except Exception:
            pass

    model = build_model(cfg).to(device)
    n_params = sum(p.numel() for p in model.parameters())
    n_opt_params = sum(p.numel() for g in model.param_groups(0.05) for p in g["params"])
    n_no_decay = sum(p.numel() for g in model.param_groups(0.05)
                     for p in g["params"] if g["weight_decay"] == 0.0)

    train_b, val_b, test_b = load_all(cfg["data_root"], cfg["batch_size"], seed)

    opt = torch.optim.AdamW(model.param_groups(cfg["weight_decay"]), lr=cfg["lr"])
    iters_per_epoch = len(train_b)
    total_steps = cfg["epochs"] * iters_per_epoch
    warmup_steps = cfg["warmup_epochs"] * iters_per_epoch
    sched = torch.optim.lr_scheduler.LambdaLR(opt, lambda s: warmup_cosine_lambda(s, warmup_steps, total_steps))
    clip_norm = cfg.get("clip_norm", 1.0)

    x_fixed, y_fixed = next(iter(val_b))  # 固定 128 张验证图（批大小 128）
    x_fixed = x_fixed[:64]
    y_fixed = y_fixed[:64]

    log_path = os.path.join(args.out, "log.jsonl")
    logf = open(log_path, "a", encoding="utf-8")
    best_val_acc, best_epoch = -1.0, -1

    t_start = time.time()
    status = "done"
    clipped_count = 0
    nan_happened = False
    for epoch in range(cfg["epochs"]):
        model.train()
        t0 = time.time()
        loss_sum, correct, n = 0.0, 0, 0
        last_ga, last_gm = None, None
        for x, y in train_b.epoch():
            opt.zero_grad(set_to_none=True)
            logits = model(x)
            loss = nn.functional.cross_entropy(logits, y)
            if not torch.isfinite(loss):
                nan_happened = True
                break
            loss.backward()
            gn = torch.nn.utils.clip_grad_norm_(model.parameters(), clip_norm)
            if float(gn) > clip_norm:
                clipped_count += 1
            opt.step()
            sched.step()
            loss_sum += float(loss.detach()) * y.numel()
            correct += int((logits.argmax(1) == y).sum())
            n += y.numel()
            last_ga, last_gm = param_grad_norms(model, cfg["depth"])
        if nan_happened:
            status = "nan"
            break
        train_time = time.time() - t0

        val_loss, val_acc, _, _ = evaluate(model, val_b, device)
        train_loss, train_acc = loss_sum / n, correct / n
        fb = fixed_batch_analysis(model, x_fixed, y_fixed, device, cfg["depth"])

        rec = {
            "epoch": epoch,
            "train_loss": train_loss, "train_acc": train_acc,
            "val_loss": float(val_loss), "val_acc": float(val_acc),
            "lr": sched.get_last_lr()[0],
            "grad_attn": last_ga, "grad_mlp": last_gm,
            "clip_frac": clipped_count / max(1, (epoch + 1) * iters_per_epoch),
            "alphas": model.alphas(),
            "fixed_batch": fb,
            "time_sec": train_time,
        }
        logf.write(json.dumps(rec) + "\n")
        logf.flush()

        if val_acc > best_val_acc:
            best_val_acc, best_epoch = float(val_acc), epoch
            torch.save({"model": model.state_dict(), "config": cfg, "epoch": epoch},
                       os.path.join(args.out, "ckpt_best.pt"))

    total_time = time.time() - t_start
    ckpt_path = os.path.join(args.out, "ckpt_best.pt")
    if os.path.exists(ckpt_path):
        sd = torch.load(ckpt_path, map_location="cpu", weights_only=False)
        model.load_state_dict(sd["model"])
    else:
        best_epoch = -1

    t_inf0 = time.time()
    test_loss, test_acc, pred, ytrue = evaluate(model, test_b, device)
    infer_time = time.time() - t_inf0
    macro_f1, per_class, conf = macro_f1_and_perclass(ytrue, pred)

    torch.save({"model": model.state_dict(), "config": cfg, "epoch": cfg["epochs"] - 1},
               os.path.join(args.out, "ckpt_last.pt"))

    metrics = {
        "exp_id": cfg["exp_id"],
        "status": status,
        "best_val_acc": best_val_acc, "best_epoch": best_epoch,
        "final_val_acc": float(val_acc) if not nan_happened else None,
        "final_val_loss": float(val_loss) if not nan_happened else None,
        "final_train_loss": (loss_sum / n) if not nan_happened else None,
        "test_acc": float(test_acc), "test_macro_f1": macro_f1,
        "test_loss": float(test_loss),
        "per_class": per_class, "confusion_matrix": conf,
        "params": n_params, "no_decay_params": n_no_decay,
        "total_time_sec": total_time, "infer_time_sec": infer_time,
        "seed": seed, "epochs_completed": epoch + 1,
        "env": {
            "torch": torch.__version__, "python": platform.python_version(),
            "platform": platform.platform(), "processor": platform.processor(),
            "threads": torch.get_num_threads(),
        },
    }
    with open(os.path.join(args.out, "final_metrics.json"), "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)
    with open(os.path.join(args.out, "status.txt"), "w", encoding="utf-8") as f:
        f.write(status)
    logf.close()
    if sys.platform == "win32":
        try:
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000000)  # 恢复默认电源策略
        except Exception:
            pass
    print(f"[{cfg['exp_id']}] {status}  test_acc={test_acc:.4f}  f1={macro_f1:.4f} "
          f"best_val={best_val_acc:.4f}  time={total_time/60:.1f}min")


if __name__ == "__main__":
    main()
