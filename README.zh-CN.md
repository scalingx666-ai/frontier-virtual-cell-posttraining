# Frontier Virtual Cell Post-Training Bench（FVCB-CellGemma）

**前沿 agent harness 能不能后训练虚拟细胞模型？**

给 agent harness 一个公开的 CellGemma 基座（`google/cellgemma-e4b`，Apache-2.0），让它自己找公开数据、用任意方法后训练，提交后训练后的适配器/权重 + 推理脚本；verifier 在留出设定上跑推理脚本，与隐藏的实测差异表达签名比对，用确定性指标打分（无 LLM judge）。

> 状态：**v0.3 规格 + Harbor 标准格式任务脚手架**，尚未有榜单结果，pilot 进行中。

- 设计规格：[docs/SPEC.md](docs/SPEC.md)
- 后训练方法清单：[docs/POSTTRAINING_METHODS.md](docs/POSTTRAINING_METHODS.md)
- 论文/仓库计划：[docs/PAPER_PLAN.md](docs/PAPER_PLAN.md)
- 四个任务：`tasks/C1-small-molecule`（小分子）、`tasks/G1-gene`（基因）、`tasks/K1-cytokine`（细胞因子）、`tasks/T1-clinical-tme`（临床肿瘤微环境）

每个 task 为标准 Harbor 目录：`instruction.md`、`task.toml`、`environment/Dockerfile`（只装依赖，不含数据）、`tests/`（`test.sh`、`verify/run.py`、`settings.json`、`inputs/`、`golden/`，只在 verifier 阶段注入）；**没有 `solution/`（Oracle）**。CellGemma 基座资产由 harness 在运行时只读挂载到 `/opt/cellgemma`。

四个 task 的 `tests/` 现在都使用**真实实测数据**（无合成占位）：`C1-small-molecule` = GSE160244（Aissa 2021，PC9 xenograft 72h 奥希替尼 / 克唑替尼 / 联合，3 个设定）；`G1-gene` = Datlinger 2017 Jurkat CRISPR 敲除筛选（scPerturb `DatlingerBock2017.h5ad`，6 个基因设定）；`K1-cytokine` = GSE96583（Kang 2018 PBMC IFN-β，6 个细胞类型设定）；`T1-clinical-tme` = GSE115978（TISCH2 SKCM 队列，治疗后 vs 未治疗，6 个细胞类型设定）。每个 `golden/<setting>.json` 含实测差异表达签名（top-50 上下调 DE 基因 + `gene_scores`）以及与同一数据算出的真实 `mean_shift` / `split_half` 参考分；计算规则与局限见 `docs/PROVENANCE.md`。

评分：每个留出设定 s 的分数 `reward_s = clip((m_s − m_meanshift_s)/(m_upper_s − m_meanshift_s), 0, 1)`，`m_s` 主指标为 PearsonΔ，辅以 DEG R²、DE Spearman LFC、ROC-AUC、gene-set overlap；`m_meanshift` 是群体均值基线，`m_upper` 是 split-half 重复实验上限。task reward 为该赛道所有留出设定 reward 的均值。

数据口径：公开数据 + 留出设定（agent 自行找数据；接受公开数据可被检索的泄漏风险）。
