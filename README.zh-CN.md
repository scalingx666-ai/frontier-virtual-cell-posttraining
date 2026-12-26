# Frontier Virtual Cell Post-Training Bench（FVCB-CellGemma）

**前沿 agent harness 能不能后训练虚拟细胞模型？**

给 agent harness 一个公开的 CellGemma 基座（`google/cellgemma-e4b`，Apache-2.0），让它自己找公开数据、用任意方法后训练，提交后训练后的适配器/权重 + 推理脚本；verifier 在留出设定上跑推理脚本，与隐藏的实测差异表达签名比对，用确定性指标打分（无 LLM judge）。

> 状态：**v0.3 规格 + Harbor 标准格式任务脚手架**，尚未有榜单结果，pilot 进行中。

- 设计规格：[docs/SPEC.md](docs/SPEC.md)
- 后训练方法清单：[docs/POSTTRAINING_METHODS.md](docs/POSTTRAINING_METHODS.md)
- 论文/仓库计划：[docs/PAPER_PLAN.md](docs/PAPER_PLAN.md)
- 四个任务：`tasks/C1-small-molecule`（小分子）、`tasks/G1-gene`（基因）、`tasks/K1-cytokine`（细胞因子）、`tasks/T1-clinical-tme`（临床肿瘤微环境）

每个 task 为标准 Harbor 目录：`instruction.md`、`task.toml`、`environment/Dockerfile`（只装依赖，不含数据）、`tests/`（`test.sh`、`verify/run.py`、`settings.json`、`inputs/`、`golden/`，只在 verifier 阶段注入）；**没有 `solution/`（Oracle）**。CellGemma 基座资产由 harness 在运行时只读挂载到 `/opt/cellgemma`。

当前每个 task 的 `tests/` 带一个 `placeholder_synthetic` 合成占位设定（G001–G080）用于 verifier 冒烟测试。占位金标**不含实测数据与参考分数**，未标定时 verifier 返回 reward=0（calibration=missing_ref_scores）；正式前替换为 CellGemma 留出设定与实测 DE 签名。来源、我方实现与占位数据的区分见 `docs/PROVENANCE.md`。

评分：每个留出设定 s 的分数 `reward_s = clip((m_s − m_meanshift_s)/(m_upper_s − m_meanshift_s), 0, 1)`，`m_s` 主指标为 PearsonΔ，辅以 DEG R²、DE Spearman LFC、ROC-AUC、gene-set overlap；`m_meanshift` 是群体均值基线，`m_upper` 是 split-half 重复实验上限。task reward 为该赛道所有留出设定 reward 的均值。

数据口径：公开数据 + 留出设定（agent 自行找数据；接受公开数据可被检索的泄漏风险）。
