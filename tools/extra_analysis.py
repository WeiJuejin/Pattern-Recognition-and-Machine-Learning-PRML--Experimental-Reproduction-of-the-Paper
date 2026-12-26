# -*- coding: utf-8 -*-
"""补充分析：逐位置 CLS 特征范数 + B4/B5 逐样本收益分布。

输出（每个种子）：
  results/rmu_s{K}/feature_norms.json   各位置 x_0..x_6 的 CLS 范数（逐图像均值±标准差）
  results/rmu_s{K}/per_sample.npz       基线逐样本 CE、跳过 B4/B5 的逐样本 CE、
                                        Probe(4)/Probe(5) 的逐样本 CE、困难样本掩码
"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import numpy as np
import torch
import torch.nn as nn

from src.vit import build_model
from src.data import load_all, EvalBatcher, load_cifar10, stratified_split

L = 6
BATCH = 256
SKIP_BLOCKS = [4, 5]
PROBE_POS = [4, 5, 6]  # U_local(B4) 用 pos4 与 pos5 的 Probe


def train_probe_ft(ft_tr, y_tr, ft_va, y_va, seed, epochs=150, lr=5e-3, bs=8192):
    torch.manual_seed(seed)
    D = ft_tr.shape[1]
    C = int(y_tr.max()) + 1
    xt = torch.tensor(ft_tr, dtype=torch.float32)
    yt = torch.tensor(y_tr, dtype=torch.long)
    xv = torch.tensor(ft_va, dtype=torch.float32)
    yv = torch.tensor(y_va, dtype=torch.long)
    head = nn.Linear(D, C)
    opt = torch.optim.Adam(head.parameters(), lr=lr)
    g = torch.Generator().manual_seed(seed)
    n = xt.shape[0]
    for _ in range(epochs):
        perm = torch.randperm(n, generator=g)
        for s in range(0, n, bs):
            idx = perm[s:s + bs]
            opt.zero_grad()
            nn.functional.cross_entropy(head(xt[idx]), yt[idx]).backward()
            opt.step()
    with torch.no_grad():
        logits = head(xv)
        return nn.functional.cross_entropy(logits, yv, reduction="none").numpy()


@torch.no_grad()
def forward_cls_positions(model, x):
    B = x.shape[0]
    h = model.patch_embed(x).flatten(2).transpose(1, 2)
    h = torch.cat([model.cls_token.expand(B, -1, -1), h], dim=1) + model.pos_embed
    cls = [h[:, 0].clone()]
    for blk in model.blocks:
        z = blk.ln1(h)
        z = h + blk.alpha_attn() * blk.attn(z)
        h2 = blk.ln2(z)
        h2 = z + blk.alpha_mlp() * blk.mlp(h2)
        h = h2
        cls.append(h[:, 0].clone())
    return cls


@torch.no_grad()
def forward_skip(model, x, skip):
    B = x.shape[0]
    h = model.patch_embed(x).flatten(2).transpose(1, 2)
    h = torch.cat([model.cls_token.expand(B, -1, -1), h], dim=1) + model.pos_embed
    for li, blk in enumerate(model.blocks):
        if li == skip:
            continue
        z = blk.ln1(h)
        z = h + blk.alpha_attn() * blk.attn(z)
        h2 = blk.ln2(z)
        h2 = z + blk.alpha_mlp() * blk.mlp(h2)
        h = h2
    h = model.ln_f(h)
    return model.head(h[:, 0])


def main():
    for seed in (0, 1, 2):
        res = f"results/rmu_s{seed}"
        cfg = json.load(open(os.path.join(res, "config.json"), encoding="utf-8"))
        model = build_model(cfg)
        model.load_state_dict(torch.load(os.path.join(res, "ckpt_best.pt"),
                                         map_location="cpu", weights_only=False)["model"])
        model.eval()
        torch.set_num_threads(8)

        _, val_b, _ = load_all(cfg["data_root"], BATCH, cfg["seed"])

        # 1) 基线逐样本 CE + 跳过 B4/B5 的逐样本 CE
        base_ce = []
        skip_ce = {l: [] for l in SKIP_BLOCKS}
        feats = {p: [] for p in PROBE_POS}
        ys = []
        model.eval()
        with torch.no_grad():
            for x, y in val_b:
                x, y = x.to("cpu"), y.to("cpu")
                logits = model(x)
                base_ce.append(nn.functional.cross_entropy(logits, y, reduction="none"))
                for l in SKIP_BLOCKS:
                    lg = forward_skip(model, x, l)
                    skip_ce[l].append(nn.functional.cross_entropy(lg, y, reduction="none"))
                cls = forward_cls_positions(model, x)
                for p in PROBE_POS:
                    feats[p].append(cls[p])
                ys.append(y)
        base = torch.cat(base_ce).numpy()
        skip = {l: torch.cat(v).numpy() for l, v in skip_ce.items()}
        y_all = torch.cat(ys).numpy()
        hard = base >= np.quantile(base, 0.8)

        # 2) Probe(4)/Probe(5) 逐样本 CE（训练/验证特征分离）
        train_x, train_y, _, _ = load_cifar10(cfg["data_root"])
        tr_idx, _ = stratified_split(train_y)
        train_b = EvalBatcher(train_x[tr_idx], train_y[tr_idx], BATCH)
        ft_tr, y_tr = [], []
        with torch.no_grad():
            for x, y in train_b:
                cls = forward_cls_positions(model, x)
                ft_tr.append(torch.stack([cls[p] for p in PROBE_POS], dim=1))
                y_tr.append(y)
        ft_tr = torch.cat(ft_tr).numpy()
        y_tr = torch.cat(y_tr).numpy()
        ft_va = torch.stack([torch.cat(feats[p]) for p in PROBE_POS], dim=1).numpy()
        y_va = torch.cat(ys).numpy()
        mu = ft_tr.mean(axis=0, keepdims=True)
        sd = ft_tr.std(axis=0, keepdims=True) + 1e-8
        probe_ce = {}
        for i, p in enumerate(PROBE_POS):
            probe_ce[p] = train_probe_ft(ft_tr[:, i, :], y_tr, ft_va[:, i, :], y_va,
                                         seed=seed + p)

        np.savez(os.path.join(res, "per_sample.npz"),
                 base_ce=base, hard_mask=hard, y=y_all,
                 **{f"skip{l}_ce": skip[l] for l in SKIP_BLOCKS},
                 **{f"probe{p}_ce": probe_ce[p] for p in PROBE_POS})

        # 3) 逐位置 CLS 特征范数（x_0..x_6）
        with torch.no_grad():
            norms = {p: [] for p in range(L + 1)}
            for x, _ in val_b:
                cls = forward_cls_positions(model, x.to("cpu"))
                for p in range(L + 1):
                    norms[p].extend(cls[p].norm(dim=1).cpu().tolist())
        fn = {str(p): {"mean": float(np.mean(norms[p])), "std": float(np.std(norms[p]))}
              for p in range(L + 1)}
        json.dump(fn, open(os.path.join(res, "feature_norms.json"), "w"), indent=1)

        # 摘要打印
        print(f"seed {seed}: hard n={int(hard.sum())}")
        for l in SKIP_BLOCKS:
            print(f"  skip B{l}: dCE hard={np.mean(skip[l][hard]-base[hard]):+.3f} "
                  f"normal={np.mean(skip[l][~hard]-base[~hard]):+.3f} "
                  f"all={np.mean(skip[l]-base):+.3f}")
        dl = probe_ce[4] - probe_ce[5]
        print(f"  U_local(B4): hard={np.mean(dl[hard]):+.3f} normal={np.mean(dl[~hard]):+.3f}")
        print(f"  feature norms:", [round(fn[str(p)]["mean"], 2) for p in range(L + 1)])


if __name__ == "__main__":
    main()
