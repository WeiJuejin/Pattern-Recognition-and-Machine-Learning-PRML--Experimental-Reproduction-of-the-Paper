# -*- coding: utf-8 -*-
"""生成 RMU 实验清单（3 个随机种子，单一模型配置）。

模型：Pre-LN ViT，patch 4×4（64 patch）、dim 128、6 Block、4 头、MLP 隐层 512、CLS 分类。
训练：AdamW lr 1e-3、wd 0.05、batch 128、warmup 5 + 余弦退火、40 epoch（任务书建议 100，
因 CPU 算力限制调整为 40，如实记录）、梯度裁剪 1.0、种子 {0,1,2}、每进程 4 线程。
"""
import json
import os

BASE = {
    "img_size": 32, "patch_size": 4, "num_classes": 10,
    "dim": 128, "num_heads": 4, "mlp_hidden": 512,
    "batch_size": 128, "lr": 1e-3, "weight_decay": 0.05,
    "epochs": 40, "warmup_epochs": 5, "clip_norm": 1.0,
    "threads": 12, "data_root": "data",
    "residual_mode": "standard",
}


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    exps = []
    for s in [0, 1, 2]:
        cfg = dict(BASE)
        cfg.update({"exp_id": f"rmu_s{s}", "depth": 6, "seed": s})
        exps.append(cfg)

    out = os.path.join(root, "experiments.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(exps, f, ensure_ascii=False, indent=1)
    cfg_dir = os.path.join(root, "configs")
    os.makedirs(cfg_dir, exist_ok=True)
    for e in exps:
        with open(os.path.join(cfg_dir, e["exp_id"] + ".json"), "w", encoding="utf-8") as f:
            json.dump(e, f, ensure_ascii=False, indent=1)
    print(f"共 {len(exps)} 个实验，清单已写入 {out}")


if __name__ == "__main__":
    main()
