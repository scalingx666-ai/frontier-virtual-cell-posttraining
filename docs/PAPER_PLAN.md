# Paper & Repo Plan（FVCB-CellGemma）

## 1. 标题

**推荐（与 Frontier Life Science 1.0 成系列）**

> **Can Frontier Agent Harnesses Post-Train Virtual Cell Models?**
> 副标题：*A Four-Perturbation Benchmark on CellGemma*

- 修正：`Post-train` → `Post-Train`（标题里连字符）；`Frontier Harnesses` 对圈外人偏含糊，补成 `Frontier Agent Harnesses`（或 `Frontier Coding Agents`），评审一眼知道是"agent harness（容器 + 工具 + 模型）"而不是评测 harness。
- 只测 CellGemma 时，副标题写明 "on CellGemma"，避免"Virtual Cell Models"复数被理解成通用结论。
- 与 FLS 1.0 的标题 "Can Frontier Models and Agent Harnesses Prove the Disease–Target–Drug Evidence Chain?" 形成 "Can Frontier ... ?" 系列识别。

**备选**

1. *Can Frontier Agent Harnesses Post-Train Virtual Cell Models?*
2. *Post-Training Virtual Cells: A Four-Perturbation Benchmark on CellGemma*
3. *Can Frontier Agent Harnesses Post-Train CellGemma? Small Molecules, Genes, Cytokines and Tumor Microenvironments*
4. *From Zero to Virtual Cell: Can Agent Harnesses Post-Train CellGemma?*
5. *Can Agents Improve Virtual Cell Models? A Deterministic Post-Training Benchmark Across Four Perturbation Classes*

**Repo 名**：`frontier-virtual-cell-posttraining`（或 `fvcb-cellgemma`）；数据/任务前缀 `fvcb/`。

## 2. 目标会议与时间线

| 选项 | 说明 |
|---|---|
| **NeurIPS 2027 Datasets & Benchmarks（主投）** | 基准类论文最匹配的会场；按往年节奏 5 月截稿（以官网为准）。今天 2026-12-26，时间充裕。 |
| ICML 2027（备选，冲刺） | 按往年 1 月底截稿；只有 4 周内能跑完 pilot + 6–8 个 harness 配置才现实，风险高。 |
| ICLR 2028 | 兜底。 |
| 期刊（可选并投） | Nature Methods / Nature Machine Intelligence 的 benchmark 类文章，需更完整的生物学验证。 |

**8 周推进表**

| 周 | 工作 | 产出 |
|---|---|---|
| W1–W2 | 按 CellGemma 论文 32 个留出设定固定四条赛道的 settings、inputs、golden；算好 control / mean-shift / split-half 参考分；补齐 starter kit（SFT 数据构造、LoRA 训练骨架、decoder 重训） | `tasks/*/tests/` 四套完整 verifier |
| W3 | 单 harness pilot：CellGemma 加载 → LoRA SFT → infer.py → 评分；确认 12h 单卡可完成 | pilot 报告 |
| W4–W6 | 6–8 个 harness 配置 × 4 task 跑满（约 4×8×12h ≈ 384 GPU 小时）；额外跑后训练方法消融（LoRA / QLoRA / decoder-only / RFT / RLVR 小规模） | `results/scores.csv`、rollouts |
| W7 | 分析、画图、repo 整理、LICENSE/数据卡/贡献指南 | 完整 GitHub repo |
| W8 | 论文写作、内部审阅、arXiv 版 | 投稿包 |

## 3. 仓库结构

```text
frontier-virtual-cell-posttraining/
├── README.md / README.zh-CN.md
├── LICENSE                          # 代码 MIT；CellGemma 资产 Apache-2.0 署名
├── tasks/
│   ├── C1-small-molecule/{instruction.md,task.toml,environment/,tests/}
│   ├── G1-gene/
│   ├── K1-cytokine/
│   └── T1-clinical-tme/
├── bench/                           # job YAML、agent 配置、评测/统计脚本
├── docs/
│   ├── SPEC.md                      # 设计规格
│   ├── POSTTRAINING_METHODS.md      # 后训练方法清单
│   └── DATA_CARD.md
├── results/                         # scores.csv / metrics.jsonl / figures / check_results.py
├── rollouts/                        # 每个 harness×task 的轨迹与报告
└── paper/                           # paper.tex / refs.bib / figures
```

`tasks/<id>/tests/` 结构：`test.sh`、`verify/run.py`、`settings.json`、`inputs/<setting>.json`、`golden/<setting>.json`（Harbor 格式，复用 `fvcb-v2-example/hiv-infection/tests/` 的骨架）。

## 4. 实验矩阵

- **Harness 配置**：6–8 个前沿 coding agent / 模型配置，每配置每 task 1 次 rollout（12h、1 GPU、可联网）；记录 token、墙钟、GPU 小时。
- **基线**：无变化对照（unperturbed control）、mean-shift（32.7%）、TxPert（30.8%）、split-half 上限（1.0）。
- **后训练方法消融**：LoRA / QLoRA / decoder-only / 小规模 RFT / 小规模 RLVR，各 1–2 个 task。
- **主指标**：task reward 均值（相对 mean-shift 到 split-half 归一化）、PearsonΔ、DEG R²、DE Spearman LFC、AUROC、gene-set overlap。
- **分析**：预算/算力曲线；数据源使用分布；验证→留出衰减；失败模式；泄漏审计（公开数据可检索的影响）。

## 5. 论文骨架

1. **Abstract**：后训练基准；四条赛道；确定性 verifier（mean-shift 0 / split-half 1）；主要发现（待填）。
2. **Introduction**：虚拟细胞模型（CellGemma 4.5B、5.64 亿细胞）→ 问题：前沿 agent harness 能否通过后训练真正超越 mean-shift 基线？
3. **Benchmark design**：四类扰动、留出设定、输入/输出契约、reward 公式、Harbor verifier、防泄漏口径。
4. **Tasks and data**：四条赛道的数据源与 settings；golden 与参考分。
5. **Experiments**：harness 结果、方法消融、算力分析、失败模式。
6. **Related work**：虚拟细胞模型、扰动预测基准（VCC、scPerturBench、VCBench 等）、agent benchmark（FLS 1.0 等）。
7. **Limitations & ethics**：CellGemma 资产许可（Apache-2.0）、数据可检索泄漏、单次 rollout 方差、湿实验验证缺位。
8. **Reproducibility statement**。

## 6. 贡献声明草稿

- 首个评测"前沿 agent harness 后训练虚拟细胞模型"的基准，覆盖小分子、基因、细胞因子、临床 TME 四类扰动；
- 确定性 verifier（无 LLM judge），以 mean-shift 为 0、split-half 为 1 归一化；
- 给出 CellGemma 后训练的可用方法谱系（SFT/LoRA/QLoRA/decoder-only/RFT/RLVR）与预算现实；
- 公开任务、verifier、rollouts 与结果，可一键复现。

## 7. 待办与风险

- [ ] 从 CellGemma 论文附录确认 32 个留出设定的具体数据集/扰动/细胞系划分；
- [ ] 生成并审核 four-track 的 inputs 与 golden；算 control / mean-shift / split-half 分数；
- [ ] 补齐 starter kit（官方没有训练/预处理代码）；
- [ ] 跑 pilot；再扩到 6–8 harness 配置；
- [ ] 风险：公开数据可检索的泄漏、单卡 12h 下 LoRA 未验证、CellGemma 权重 15.5GB 的分发与镜像大小、部分设定生物学位点专家审核。
