# -*- coding: utf-8 -*-
"""RMU 研究全部图表（第二版：英文标签，统一默认蓝，长宽均 <= 6.4 in）。

样式约定：
  图1  训练曲线黑色，标准差浅灰填充；训练损失/验证损失/验证准确率三个子图
  图2  (a) 相对更新幅度 (b) 绝对更新范数 (c) CLS 特征范数随深度（黑线+灰带），
       柱状图全部默认蓝，横坐标统一 Block index
  图3  Probe 验证 CE 与局部任务收益，全部默认蓝
  图4  全局收益，保留两幅子图各自颜色与数值标注
  图5  局部-全局散点，默认蓝，横向舒展，标注 3 种子均值 n=6，p 不显示 0.000
  图6  困难/普通样本逐层收益，第一行共享横坐标，统一默认蓝，保留零参考线
  图7  Block4/5 逐样本收益分布箱线图（探索性），区分困难/普通样本
"""
import json
import os
import sys

import numpy as np
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from scipy import stats

SKILL_SCRIPTS = r"C:\Users\lenovo\.zcode\skills\nature-figure\scripts"
if os.path.isdir(SKILL_SCRIPTS):
    sys.path.insert(0, SKILL_SCRIPTS)
try:
    from audit_panel_alignment import require_matplotlib_panel_alignment  # noqa: E402
except ImportError:  # 本机无该 QA 依赖时自动跳过对齐审计，不影响出图
    require_matplotlib_panel_alignment = None
from audit_panel_alignment import require_matplotlib_panel_alignment  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RES = os.path.join(ROOT, "results")
FIG = os.path.join(ROOT, "figures")
QA = os.path.join(FIG, "qa")
os.makedirs(QA, exist_ok=True)

BLUE = "#1f77b4"          # Matplotlib 默认蓝
BLACK = "black"

matplotlib.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["Arial", "Helvetica", "DejaVu Sans", "sans-serif"],
    "pdf.fonttype": 42,
    "font.size": 8,
    "axes.titlesize": 8,
    "axes.labelsize": 8,
    "xtick.labelsize": 7.5,
    "ytick.labelsize": 7.5,
    "legend.fontsize": 7,
    "axes.spines.right": False,
    "axes.spines.top": False,
    "axes.linewidth": 0.8,
    "legend.frameon": False,
})

SEEDS = [0, 1, 2]
L = 6


def save(fig, name, panels):
    if require_matplotlib_panel_alignment is None:
        fig.savefig(os.path.join(FIG, name + ".png"), dpi=300, bbox_inches="tight")
        fig.savefig(os.path.join(QA, name + ".pdf"), bbox_inches="tight")
        plt.close(fig)
        print(f"saved figures/{name}.png (无对齐审计依赖，跳过 QA)")
        return
    require_matplotlib_panel_alignment(
        fig,
        json_out=os.path.join(QA, name + ".alignment.json"),
        overlay_svg=os.path.join(QA, name + ".alignment.svg"),
        tolerance_pt=1.5,
        gutter_tolerance_pt=1.5,
        strict=True,
    )
    fig.savefig(os.path.join(FIG, name + ".png"), dpi=300, bbox_inches="tight")
    fig.savefig(os.path.join(QA, name + ".pdf"), bbox_inches="tight")
    plt.close(fig)
    print(f"saved figures/{name}.png")


def load_metrics(seed):
    p = os.path.join(RES, f"rmu_s{seed}", "rmu_metrics.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def load_logs(seed):
    p = os.path.join(RES, f"rmu_s{seed}", "log.jsonl")
    if not os.path.exists(p):
        return []
    out = []
    with open(p, encoding="utf-8") as f:
        for line in f:
            try:
                out.append(json.loads(line))
            except json.JSONDecodeError:
                pass
    return out


def curve(recs, key):
    return {r["epoch"]: r[key] for r in recs}


def mean_std_over_seeds(values):
    common = set(values[0])
    for v in values[1:]:
        common &= set(v)
    eps = sorted(common)
    arr = np.array([[v[e] for e in eps] for v in values])
    return np.array(eps), arr.mean(0), arr.std(0)


M = {s: load_metrics(s) for s in SEEDS}
M = {s: m for s, m in M.items() if m}
SEEDS_OK = sorted(M)


def load_norms(seed):
    p = os.path.join(RES, f"rmu_s{seed}", "feature_norms.json")
    if not os.path.exists(p):
        return None
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def load_per_sample(seed):
    p = os.path.join(RES, f"rmu_s{seed}", "per_sample.npz")
    if not os.path.exists(p):
        return None
    return np.load(p, allow_pickle=True)


# ---------------- 图1：训练动态（黑线 + 浅灰标准差带） ----------------
def fig1_training():
    keys = [("train_loss", "Training loss"), ("val_loss", "Validation loss"),
            ("val_acc", "Validation accuracy")]
    fig, axes = plt.subplots(1, 3, figsize=(4.6, 1.55), constrained_layout=True)
    for ax, (k, label), tag in zip(axes, keys, "abc"):
        curves = [curve(load_logs(s), k) for s in SEEDS_OK if load_logs(s)]
        eps, m, sd = mean_std_over_seeds(curves)
        ax.plot(eps, m, color=BLACK, lw=1.1)
        ax.fill_between(eps, m - sd, m + sd, color="0.85", alpha=0.6)
        ax.set_xlabel("Epoch")
        ax.set_ylabel(label)
        ax.set_title(f"({tag}) {label}", loc="left", fontsize=8)
    save(fig, "fig1_training_curves", panels=3)


# ---------------- 图2：幅度（相对/绝对）+ CLS 特征范数随深度 ----------------
def fig2_magnitudes():
    fig = plt.figure(figsize=(5.6, 2.0))
    fig.subplots_adjust(left=0.105, right=0.99, bottom=0.30, top=0.90, wspace=0.46)
    axes = [fig.add_subplot(1, 3, i + 1) for i in range(3)]
    xs = np.arange(L)
    # (a) 相对幅度 R_block（CLS）
    vals = np.array([[M[s]["magnitudes"][str(l)]["block_cls"]["mean"] for l in range(L)]
                     for s in SEEDS_OK])
    imstd = np.array([[M[s]["magnitudes"][str(l)]["block_cls"]["std"] for l in range(L)]
                      for s in SEEDS_OK])
    axes[0].bar(xs, vals.mean(0), 0.62, yerr=imstd.mean(0), capsize=2,
                color=BLUE, error_kw=dict(lw=0.7))
    axes[0].set_ylabel("Relative update $R_l$")
    axes[0].set_ylim(0, 7.4)
    # (b) 绝对更新范数（CLS）
    absd, astd = [], []
    for s in SEEDS_OK:
        d = json.load(open(os.path.join(RES, f"rmu_s{s}", "abs_norms.json"), encoding="utf-8"))
        absd.append([d["abs_update_cls"][str(l)]["mean"] for l in range(L)])
        astd.append([d["abs_update_cls"][str(l)]["std"] for l in range(L)])
    absd, astd = np.array(absd), np.array(astd)
    axes[1].bar(xs, absd.mean(0), 0.62, yerr=astd.mean(0), capsize=2,
                color=BLUE, error_kw=dict(lw=0.7))
    axes[1].set_ylabel("Update norm (CLS)")
    axes[1].set_ylim(0, 13)
    # (c) CLS 特征范数随深度（黑线 + 灰带）
    norms = [load_norms(s) for s in SEEDS_OK]
    if all(norms):
        pos = np.arange(L + 1)
        nmean = np.array([[norms[i][str(p)]["mean"] for p in range(L + 1)] for i in range(len(norms))])
        nstd = np.array([[norms[i][str(p)]["std"] for p in range(L + 1)] for i in range(len(norms))])
        axes[2].plot(pos, nmean.mean(0), marker="o", ms=3, color=BLACK, lw=1.1)
        axes[2].fill_between(pos, nmean.mean(0) - nstd.mean(0), nmean.mean(0) + nstd.mean(0),
                             color="0.85", zorder=0)
        axes[2].set_ylabel("CLS feature norm")
    for ax, tag in zip(axes, "abc"):
        ax.set_xlabel("Block index" if ax is not axes[2] else "Representation depth")
        ax.set_title(f"({tag})", loc="left", fontsize=8)
    axes[2].set_xticks(pos, [f"$x_{{{p}}}$" for p in range(L + 1)])
    save(fig, "fig2_update_magnitude", panels=3)


# ---------------- 图3：Probe CE + 局部任务收益（默认蓝） ----------------
def fig3_probe_local():
    fig, axes = plt.subplots(1, 2, figsize=(5.0, 2.1), constrained_layout=True)
    pos = np.arange(L + 1)
    ce = np.array([[M[s]["probes"][str(p)]["ce"] for p in range(L + 1)] for s in SEEDS_OK])
    axes[0].errorbar(pos, ce.mean(0), yerr=ce.std(0), marker="o", ms=3,
                     color=BLUE, capsize=2, lw=1.1)
    axes[0].set_xticks(pos, [f"$x_{{{p}}}$" for p in range(L + 1)])
    axes[0].set_xlabel("Representation position")
    axes[0].set_ylabel("Probe validation CE")
    axes[0].set_title("(a) Linear-probe validation CE", loc="left", fontsize=8)
    u_loc = np.array([[M[s]["local_utility_ce"][str(l)] for l in range(L)] for s in SEEDS_OK])
    xs = np.arange(L)
    axes[1].bar(xs, u_loc.mean(0), 0.62, yerr=u_loc.std(0), capsize=2,
                color=BLUE, error_kw=dict(lw=0.7))
    axes[1].set_xticks(xs, [str(l) for l in range(L)])
    axes[1].set_xlabel("Block index")
    axes[1].set_ylabel("Local utility (probe CE drop)")
    axes[1].set_title("(b) Local utility", loc="left", fontsize=8)
    save(fig, "fig3_probe_local", panels=2)


# ---------------- 图4：全局收益（保留两色与数值标注） ----------------
def fig4_global():
    fig, axes = plt.subplots(1, 2, figsize=(5.0, 2.1), constrained_layout=True)
    dce = np.array([[M[s]["global_utility"][str(l)]["d_ce"] for l in range(L)] for s in SEEDS_OK])
    dac = np.array([[M[s]["global_utility"][str(l)]["d_acc"] for l in range(L)] for s in SEEDS_OK])
    xs = np.arange(L)
    m1, e1 = dce.mean(0), dce.std(0)
    axes[0].bar(xs, m1, 0.6, yerr=e1, capsize=2.5,
                color="#4878CF", alpha=0.9, error_kw=dict(lw=0.7))
    top1 = m1 + e1
    for i, v in enumerate(m1):
        axes[0].text(i, top1[i] + 0.06, f"{v:.2f}", ha="center", fontsize=7)
    axes[0].set_ylim(0, top1.max() * 1.18)
    axes[0].set_xticks(xs, [str(l) for l in range(L)])
    axes[0].set_xlabel("Block index")
    axes[0].set_ylabel("Validation CE increase")
    axes[0].set_title("(a) CE increase when block skipped", loc="left", fontsize=8)
    m2, e2 = dac.mean(0) * 100, dac.std(0) * 100
    axes[1].bar(xs, m2, 0.6, yerr=e2, capsize=2.5,
                color="#D65F5F", alpha=0.9, error_kw=dict(lw=0.7))
    axes[1].set_xticks(xs, [str(l) for l in range(L)])
    axes[1].set_xlabel("Block index")
    axes[1].set_ylabel("Accuracy drop (pp)")
    axes[1].set_title("(b) Accuracy drop when block skipped", loc="left", fontsize=8)
    save(fig, "fig4_global_utility", panels=2)


# ---------------- 图5：局部-全局散点（默认蓝，横向舒展） ----------------
def fig5_scatter():
    fig, ax = plt.subplots(figsize=(3.1, 2.0), constrained_layout=True)
    u_loc = np.array([[M[s]["local_utility_ce"][str(l)] for l in range(L)] for s in SEEDS_OK]).mean(0)
    u_glo = np.array([[M[s]["global_utility"][str(l)]["d_ce"] for l in range(L)] for s in SEEDS_OK]).mean(0)
    ax.scatter(u_loc, u_glo, s=6, color=BLUE, zorder=3)
    offsets = {0: (-4, 6, "right"), 1: (5, 3, "left"), 2: (5, 4, "left"),
               3: (8, -8, "left"), 4: (-6, 5, "right"), 5: (6, -8, "left")}
    for l in range(L):
        dx, dy, ha = offsets[l]
        ax.annotate(f"B{l}", (u_loc[l], u_glo[l]), textcoords="offset points",
                    xytext=(dx, dy), ha=ha, fontsize=6, zorder=4)
    rp, pp = stats.pearsonr(u_loc, u_glo)
    rs, _ = stats.spearmanr(u_loc, u_glo)
    stat_label = (f"Pearson r = {rp:.2f}\n"
                  f"Spearman ρ = {rs:.2f}\n"
                  f"n = 6 (3-seed means)")
    ax.text(0.03, 0.97, stat_label, transform=ax.transAxes, va="top", fontsize=7.5,
            linespacing=1.4)
    ax.set_xlabel("Local utility (probe CE drop)", fontsize=7)
    ax.set_ylabel("Global utility (CE rise)", fontsize=7)
    ax.tick_params(labelsize=6)
    ax.margins(x=0.18, y=0.18)
    save(fig, "fig5_scatter", panels=1)


# ---------------- 图6：困难/普通样本逐层收益（统一蓝，首行共享 x） ----------------
def fig6_hard_easy():
    if "hard_easy" not in M[SEEDS_OK[0]]:
        return
    fig, axes = plt.subplots(2, 2, figsize=(5.0, 3.8), constrained_layout=True, sharex=True)
    panels = [
        ("global_util_hard", "(a) Global utility, hard samples"),
        ("global_util_normal", "(b) Global utility, normal samples"),
        ("local_util_hard", "(c) Local utility, hard samples"),
        ("local_util_normal", "(d) Local utility, normal samples"),
    ]
    for ax, (key, title) in zip(axes.flat, panels):
        vals = np.array([[M[s]["hard_easy"][key][str(l)] for l in range(L)] for s in SEEDS_OK])
        xs = np.arange(L)
        ax.bar(xs, vals.mean(0), 0.62, yerr=vals.std(0), capsize=2,
               color=BLUE, error_kw=dict(lw=0.7))
        ax.axhline(0, color="k", lw=0.7)
        ax.set_title(title, loc="left", fontsize=8)
        if ax in (axes[0, 0], axes[0, 1]):
            ax.tick_params(labelbottom=False)
        else:
            ax.set_xticks(xs, [str(l) for l in range(L)])
    for ax in axes[1, :]:
        ax.set_xlabel("Block index")
    axes[0, 0].set_ylabel("Per-sample CE change")
    axes[1, 0].set_ylabel("Probe CE change")
    save(fig, "fig6_hard_easy", panels=4)


# ---------------- 图7：B4/B5 逐样本收益分布（箱线图，探索性） ----------------
def fig7_per_sample():
    data = [load_per_sample(s) for s in SEEDS_OK]
    data = [d for d in data if d is not None]
    if not data:
        print("[skip] fig7_per_sample: 无 per_sample.npz")
        return
    fig, axes = plt.subplots(1, 3, figsize=(5.4, 2.2), constrained_layout=True)
    specs = [
        ("skip4_ce", "(a) Skip Block 4"),
        ("skip5_ce", "(b) Skip Block 5"),
        ("local", "(c) Local utility (Blocks 4$\\to$5)"),
    ]
    for ax, (key, title) in zip(axes, specs):
        if key == "local":
            dh = np.concatenate([d["probe4_ce"][d["hard_mask"]] - d["probe5_ce"][d["hard_mask"]]
                                 for d in data])
            dn = np.concatenate([d["probe4_ce"][~d["hard_mask"]] - d["probe5_ce"][~d["hard_mask"]]
                                 for d in data])
        else:
            dh = np.concatenate([d[key][d["hard_mask"]] - d["base_ce"][d["hard_mask"]]
                                 for d in data])
            dn = np.concatenate([d[key][~d["hard_mask"]] - d["base_ce"][~d["hard_mask"]]
                                 for d in data])
        bp = ax.boxplot([dh, dn], tick_labels=["Hard", "Normal"], widths=0.5,
                        patch_artist=True, showfliers=False,
                        medianprops=dict(color="k", lw=1),
                        boxprops=dict(facecolor="#aec7e8", edgecolor="k", lw=0.7),
                        whiskerprops=dict(lw=0.7), capprops=dict(lw=0.7))
        ax.axhline(0, color="k", lw=0.7)
        ax.set_title(title, loc="left", fontsize=8)
    axes[0].set_ylabel("Per-sample CE change")
    save(fig, "fig7_per_sample_boxes", panels=3)


ALL_FIGS = [fig1_training, fig2_magnitudes, fig3_probe_local, fig4_global,
            fig5_scatter, fig6_hard_easy, fig7_per_sample]

if __name__ == "__main__":
    only = sys.argv[1].split(",") if len(sys.argv) > 1 else None
    fmap = {f.__name__: f for f in ALL_FIGS}
    for name in (only if only else [f.__name__ for f in ALL_FIGS]):
        try:
            fmap[name]()
        except Exception as e:
            print(f"[skip] {name}: {type(e).__name__}: {e}")
