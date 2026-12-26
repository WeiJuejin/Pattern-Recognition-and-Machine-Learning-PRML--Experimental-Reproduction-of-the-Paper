# -*- coding: utf-8 -*-
"""多进程实验启动器：按清单顺序、最多 N 路并发跑训练（可断点续跑）。

用法：python tools/launch.py [--jobs 4] [--max-runs K]
跳过 results/<exp_id>/final_metrics.json 已存在（status=done）的实验。
"""
import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def run_done(res_dir):
    fm = os.path.join(res_dir, "final_metrics.json")
    if not os.path.exists(fm):
        return False
    try:
        with open(fm, encoding="utf-8") as f:
            return json.load(f).get("status") == "done"
    except Exception:
        return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--max-runs", type=int, default=10 ** 9)
    ap.add_argument("--filter", type=str, default="", help="只跑 exp_id 包含该子串的实验")
    args = ap.parse_args()

    with open(os.path.join(ROOT, "experiments.json"), encoding="utf-8") as f:
        exps = json.load(f)
    if args.filter:
        exps = [e for e in exps if args.filter in e["exp_id"]]

    pending = []
    for e in exps:
        res_dir = os.path.join(ROOT, "results", e["exp_id"])
        if run_done(res_dir):
            print(f"[skip done] {e['exp_id']}")
            continue
        pending.append(e)

    print(f"待运行 {len(pending)} 个实验，并发 {args.jobs}")
    running = []  # (Popen, exp_id, logfile)
    started = 0
    ok, fail = 0, 0
    while pending or running:
        while pending and len(running) < args.jobs and started < args.max_runs + len(
                [r for r in running]):
            e = pending.pop(0)
            res_dir = os.path.join(ROOT, "results", e["exp_id"])
            os.makedirs(res_dir, exist_ok=True)
            logf = open(os.path.join(ROOT, "logs", e["exp_id"] + ".log"), "a", encoding="utf-8")
            cfg_path = os.path.join(ROOT, "configs", e["exp_id"] + ".json")
            p = subprocess.Popen(
                [sys.executable, "-m", "src.train", "--config", cfg_path, "--out", res_dir],
                cwd=ROOT, stdout=logf, stderr=subprocess.STDOUT)
            running.append((p, e["exp_id"], logf))
            started += 1
            print(f"[start] {e['exp_id']}  (running={len(running)}, pending={len(pending)})",
                  flush=True)
        time.sleep(5)
        still = []
        for p, exp_id, logf in running:
            rc = p.poll()
            if rc is None:
                still.append((p, exp_id, logf))
            else:
                logf.close()
                if rc == 0 and run_done(os.path.join(ROOT, "results", exp_id)):
                    ok += 1
                    print(f"[done] {exp_id} ({ok} ok / {fail} fail)", flush=True)
                else:
                    fail += 1
                    print(f"[FAIL rc={rc}] {exp_id}", flush=True)
        running = still
    print(f"全部结束：{ok} 成功 / {fail} 失败")


if __name__ == "__main__":
    main()
