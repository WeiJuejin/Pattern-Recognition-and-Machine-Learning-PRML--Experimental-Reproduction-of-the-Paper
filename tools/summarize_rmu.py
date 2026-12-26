# -*- coding: utf-8 -*-
"""汇总 3 个种子的 RMU 指标为报告三线表数据。

输出：
  results/rmu_summary.csv       逐 Block：R_*、Probe、U_local、U_global（Mean±Std）
  results/rmu_summary.md        markdown 三线表源
  results/model_summary.csv     训练配置与最终性能（逐种子 + 均值）
用法：python tools/summarize_rmu.py
"""
import csv
import glob
import json
import os

import numpy as np

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
L = 6


def main():
    seeds = []
    for p in sorted(glob.glob(os.path.join(RES, "rmu_s*", "rmu_metrics.json"))):
        with open(p, encoding="utf-8") as f:
            seeds.append(json.load(f))
    if not seeds:
        print("尚无 rmu_metrics.json")
        return

    def ms(getter):
        vals = [getter(s) for s in seeds]
        return np.mean(vals), np.std(vals)

    lines_md = []
    with open(os.path.join(RES, "rmu_summary.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["block", "R_attn_cls", "R_mlp_cls", "R_block_cls",
                    "R_attn_all", "R_mlp_all", "R_block_all",
                    "probe_ce_in", "probe_acc_in", "U_local_ce", "U_local_acc",
                    "U_global_dce", "U_global_dacc"])
        lines_md.append("| Block | $R^{attn}$ (CLS) | $R^{mlp}$ (CLS) | $R^{block}$ (CLS) |"
                        " Probe CE 入 | Probe CE 出 | $U^{local}$ | $U^{global}$ (ΔCE) | $U^{global}$ (ΔAcc%) |")
        lines_md.append("|---|---|---|---|---|---|---|---|---|")
        for l in range(L):
            row = []
            for get in (lambda s: s["magnitudes"][str(l)]["attn_cls"]["mean"],
                        lambda s: s["magnitudes"][str(l)]["mlp_cls"]["mean"],
                        lambda s: s["magnitudes"][str(l)]["block_cls"]["mean"],
                        lambda s: s["magnitudes"][str(l)]["attn_all"]["mean"],
                        lambda s: s["magnitudes"][str(l)]["mlp_all"]["mean"],
                        lambda s: s["magnitudes"][str(l)]["block_all"]["mean"],
                        lambda s: s["probes"][str(l)]["ce"],
                        lambda s: s["probes"][str(l)]["acc"],
                        lambda s: s["probes"][str(l + 1)]["ce"],
                        lambda s: s["probes"][str(l + 1)]["acc"],
                        lambda s: s["local_utility_ce"][str(l)],
                        lambda s: s["local_utility_acc"][str(l)],
                        lambda s: s["global_utility"][str(l)]["d_ce"],
                        lambda s: s["global_utility"][str(l)]["d_acc"]):
                m, sd = ms(get)
                row.append((m, sd))
            w.writerow([l] + [f"{m:.4f}±{sd:.4f}" for m, sd in row])
            lines_md.append(
                f"| {l} | {row[0][0]:.3f}±{row[0][1]:.3f} | {row[1][0]:.3f}±{row[1][1]:.3f} | "
                f"{row[2][0]:.3f}±{row[2][1]:.3f} | {row[6][0]:.3f}±{row[6][1]:.3f} | "
                f"{row[8][0]:.3f}±{row[8][1]:.3f} | {row[10][0]:+.4f}±{row[10][1]:.4f} | "
                f"{row[12][0]:+.4f}±{row[12][1]:.4f} | {row[13][0]*100:+.2f}±{row[13][1]*100:.2f} |")

    with open(os.path.join(RES, "rmu_summary.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines_md) + "\n")

    # 训练性能汇总
    with open(os.path.join(RES, "model_summary.csv"), "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["exp_id", "seed", "test_acc", "test_macro_f1", "best_val_acc",
                    "params", "active_train_min"])
        accs, f1s, mins = [], [], []
        for s in seeds:
            eid = s["exp_id"]
            fm_path = os.path.join(RES, eid, "final_metrics.json")
            with open(fm_path, encoding="utf-8") as f:
                fm = json.load(f)
            log_path = os.path.join(RES, eid, "log.jsonl")
            ts = [json.loads(x).get("time_sec", 0) for x in open(log_path, encoding="utf-8")]
            med = sorted(ts)[len(ts) // 2] if ts else 1
            active = sum(min(t, med * 3) for t in ts) / 60
            w.writerow([eid, fm["seed"], f"{fm['test_acc']:.4f}", f"{fm['test_macro_f1']:.4f}",
                        f"{fm['best_val_acc']:.4f}", fm["params"], f"{active:.1f}"])
            accs.append(fm["test_acc"])
            f1s.append(fm["test_macro_f1"])
            mins.append(active)
        w.writerow(["mean", "", f"{np.mean(accs):.4f}", f"{np.mean(f1s):.4f}", "",
                    seeds[0]["params"], f"{np.mean(mins):.1f}"])

    print("\n".join(lines_md))
    print(f"\n汇总完成：{len(seeds)} 个种子 -> results/rmu_summary.csv, rmu_summary.md, model_summary.csv")


if __name__ == "__main__":
    main()
