# RMU：ViT 中残差连接的更新幅度与任务收益 —— 课程论文复现仓库

本仓库对应课程论文《ViT 中残差连接的更新幅度与任务收益：RMU 分析框架的提出与验证》。

核心内容：在 CIFAR-10 上训练一个 **6 层 Pre-LN ViT**（patch 4×4、dim 128、4 头、MLP 512、约 1.21M 参数，3 个随机种子，测试准确率 **80.63% ± 0.09%**），并提出 **RMU（Residual Marginal Utility）逐层诊断框架**，从三个互补维度并置分析各 Block：

1. **残差更新幅度** R：比较 Block 输入与输出的 CLS 特征变化规模；
2. **局部线性可读出能力增益**（独立线性 Probe）：Probe 分别独立训练，比较相邻表示的验证 CE；
3. **全局推理依赖性**：推理时跳过该 Block，比较完整模型与跳层模型的验证 CE。

主要发现：Block0 相对更新幅度远高于其余各层（6.07 vs 0.52–0.87），但幅度相近的 Block4/Block5 局部增益相差约 3.1 倍（0.100 vs 0.032）；推理时跳过任一 Block 均降低性能（Block0 影响最大）；局部与全局指标排序一致（Spearman ρ = 1.000）但测量含义不同。

> **结果边界**：RMU 是逐层诊断框架，三项指标不能直接等同于各 Block 的独立因果贡献；结论限于当前 6 层 Pre-LN ViT、CIFAR-10 与该训练设置，不能直接判定剪枝价值，也不能推广至其他架构。

---

## 一、仓库结构总览

```
.
├── README.md                # 本文档
├── requirements.txt         # Python 依赖（实测版本）
├── experiments.json         # 实验清单（launch.py 读取；由 tools/gen_manifest.py 生成）
├── configs/
│   └── rmu_s{0,1,2}.json    # 三个随机种子的完整训练配置（模型结构 / 优化器 / 数据路径）
├── src/
│   ├── train.py             # 训练入口：AdamW + 预热余弦退火、40 epoch、最优检查点与测试集评估
│   ├── vit.py               # Pre-LN ViT 模型定义（patch 4×4、dim 128、6 Block、CLS 分类）
│   └── data.py              # CIFAR-10 读取与 45,000/5,000/10,000 固定划分（划分种子 1234）、数据增强
├── checkpoints/
│   └── rmu_s{0,1,2}.pt      # 三个种子训练完成的最终权重（各约 4.9 MB）
├── results/
│   ├── rmu_s{0,1,2}/        # 每种子全部产物（见下表）
│   ├── rmu_summary.csv / .md # 三种子 RMU 指标汇总 —— 论文表 3 的数据源
│   └── model_summary.csv    # 训练配置与最终性能 —— 论文表 2 的数据源
├── logs/
│   └── rmu_s{0,1,2}.log     # 训练日志
├── figures/
│   ├── fig1–fig7_*.png      # 论文图 2–图 7 及补充图（见第四节对照表）
│   └── qa/                  # 图表 QA 记录（对齐审计）与矢量 PDF 版本
└── tools/                   # 全部复现与分析脚本（见下表）
```

**论文终稿与架构图源文件不在本仓库中**（终稿含姓名与学号等个人信息，仅随课程作业单独提交，不放入公开仓库）：图 1（方法架构图）已嵌入论文正文。

`results/rmu_s{K}/` 内每种子产物：

| 文件 | 内容 | 产生脚本 |
|---|---|---|
| `config.json` / `status.txt` | 实验配置副本与运行状态 | `src/train.py` |
| `log.jsonl` | 逐 epoch 训练动态（损失 / 准确率 / 梯度范数等） | `src/train.py` |
| `final_metrics.json` | 测试集最终评估（Acc / Macro-F1 / 逐类 / 混淆矩阵） | `src/train.py` |
| `ckpt_best.pt` / `ckpt_last.pt` | 最佳验证 / 最终检查点 | `src/train.py` |
| `rmu_metrics.json` / `.csv` | RMU 三项指标逐 Block 结果 | `tools/rmu_analysis.py` |
| `abs_norms.json` / `feature_norms.json` | 逐 Block 绝对更新范数、逐位置 CLS 特征范数 | `tools/rmu_analysis.py` / `extra_analysis.py` |
| `per_sample.npz` | 逐样本 CE 与困难样本掩码（图 7、困难样本分析的数据） | `tools/extra_analysis.py` |

`tools/` 脚本作用：

| 脚本 | 作用 |
|---|---|
| `gen_manifest.py` | 生成 `experiments.json` 与 `configs/`（3 个种子实验清单） |
| `launch.py` | 并发训练启动器（可断点续跑，自动跳过已完成实验） |
| `rmu_analysis.py` | **RMU 三项指标计算**（冻结参数，验证集上评估；核心脚本） |
| `extra_analysis.py` | 逐位置 CLS 范数与逐样本 CE（图 7、困难样本分析的数据） |
| `summarize_rmu.py` | 三种子汇总 → `rmu_summary.csv/.md`（论文表 3）、`model_summary.csv`（论文表 2） |
| `make_figures_rmu.py` | 生成论文图 2–图 7 与补充箱线图（`figures/`） |
| `make_docx.py` / `refresh_report.py` | 报告初稿生成与实验数据回填（终稿经人工修订，不在仓库内） |
| `make_rmu_flow_pptx_v3.py` / `create_rmu_research_flow_artifact.mjs` | 图 1 架构图内容的生成源（终稿已嵌入论文） |

## 二、环境依赖

Python ≥ 3.10（实测 3.14）。**CPU 即可完整复现**（论文实验即在 CPU 上完成，每种子约 4 小时）。

```bash
pip install -r requirements.txt
# 若安装 GPU/CPU 版 torch 需要指定源：
# pip install torch --index-url https://download.pytorch.org/whl/cpu
```

## 三、数据准备

1. 下载 CIFAR-10（python 版）：https://www.cs.toronto.edu/~kriz/cifar-10-python.tar.gz（约 163 MB）。
   该地址会 301 重定向至 cave.cs.toronto.edu；浏览器直接下载即可，命令行下载请加跳转参数
   `curl -L -O`，网络不稳定导致中断时可用 `curl -L -C - -O --retry 5` 断点续传（实测有效）
2. 放置到 `data/cifar-10-python.tar.gz`（`data/` 目录需自建；已在 `.gitignore` 中排除，不入库）
3. 无需手动解压，代码首次运行时自动解压；45,000/5,000/10,000 的划分由固定种子 1234 自动完成

> 注意：`configs/*.json` 中的 `data_root` 已统一为仓库内相对路径 `"data"`；如需把数据放在别处，同步修改该字段即可。

## 四、复现流程

以下命令均在仓库根目录（本 README 所在目录）执行。

### 快速路径（跳过训练，复现全部指标与图表）

仓库已自带 3 个种子的最佳检查点，装好环境与数据后可直接执行第 4–6 步。

### 完整复现（约 12 小时 CPU）

```bash
# 1) 生成实验清单与配置（experiments.json + configs/）
python tools/gen_manifest.py

# 2) 训练 3 个随机种子（并发 3 路；也可用 --filter rmu_s0 只跑单个）
python tools/launch.py --jobs 3
#    或逐个手动运行：
#    python -m src.train --config configs/rmu_s0.json --out results/rmu_s0

# 3) RMU 三项指标（每个种子各一次）
python tools/rmu_analysis.py --results results/rmu_s0
python tools/rmu_analysis.py --results results/rmu_s1
python tools/rmu_analysis.py --results results/rmu_s2

# 4) 补充分析（逐位置 CLS 范数、逐样本 CE 与困难样本掩码）
python tools/extra_analysis.py

# 5) 汇总三种子结果（生成论文表 2、表 3 数据）
python tools/summarize_rmu.py

# 6) 生成论文图 2–图 7 与补充图
python tools/make_figures_rmu.py
```

说明：

- `launch.py` 支持断点续跑：`results/<exp_id>/final_metrics.json` 中 `status=done` 的实验自动跳过；
- 训练轮数为 40 epoch（任务书建议 100，因 CPU 算力限制调整为 40，报告已如实记录）；
- 所有实验共享同一数据划分（种子 1234），仅模型初始化与增强顺序随种子变化。

## 五、论文图表 ↔ 仓库文件对照

| 论文编号 | 内容 | 仓库文件 |
|---|---|---|
| 图 1 | 方法架构图 | 已嵌入论文正文（PPT 源文件不在仓库中） |
| 图 2 | 训练动态 | `figures/fig1_training_curves.png` |
| 图 3 | 相对更新幅度 / 净更新范数 / CLS 特征范数 | `figures/fig2_update_magnitude.png` |
| 图 4 | Probe 验证 CE 与局部增益 | `figures/fig3_probe_local.png` |
| 图 5 | 单 Block 推理消融 | `figures/fig4_global_utility.png` |
| 图 6 | 局部增益–全局依赖散点 | `figures/fig5_scatter.png` |
| 图 7 | 困难样本与普通样本逐层比较 | `figures/fig6_hard_easy.png` |
| 表 2 | 模型配置与最终性能 | `results/model_summary.csv`（+ `configs/`） |
| 表 3 | RMU 指标汇总 | `results/rmu_summary.csv` / `.md` |
| （补充） | Block4/5 逐样本收益分布箱线图 | `figures/fig7_per_sample_boxes.png`（未入正文，探索性） |

## 六、结果边界说明（与论文一致）

RMU 是逐层诊断框架，三项指标不能直接等同于各 Block 的独立因果贡献；本仓库的结论限于当前 6 层 Pre-LN ViT、CIFAR-10 与该训练设置，不能直接判定剪枝价值，也不能推广到其他架构。引用本仓库时请注明对应论文与这一边界。
