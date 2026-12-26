# 来源与占位数据说明（PROVENANCE）

本文档区分：哪些来自真实联网来源、哪些是本仓库的实现/设计、哪些还是占位合成（不可当结果引用）。

## 1. 有真实来源（实际联网打开/下载核对）

- **Harbor 任务格式与 verifier 约定**：`harbor-framework/harbor` 仓库的 `examples/tasks/hello-world/` 与官方文档 https://harborframework.com/docs/tasks 。`tests/test.sh` 是 verifier 入口，写 `/logs/verifier/reward.txt`（多维度可写 `reward.json`）。
- **CellGemma 论文报告**：下载 https://storage.googleapis.com/deepmind-media/gemma/cellgemma-report.pdf 并抽取正文：
  - p.1 Abstract：Gemma 4 架构、4.5B effective parameters；564M single-cell profiles / 500B tokens；fine-tuned on 10 datasets、15,905 perturbations、235 cell lines、20 tissue lineages；32 held-out settings；recovers 49% of achievable biological signal on differential expression correlation vs 33% population-mean baseline、31% best broad-coverage published model。
  - p.6 §2.2：指标族为 magnitude/direction（PearsonΔ = correlation on differentially expressed genes、DEG R²、DE Spearman LFC）与 ranking（ROC-AUC、PR-AUC、significance recall、gene-set overlap）；Normalized Recovery 0 = unperturbed control、1 = empirical upper bound（split-half）；mean-shift baseline 定义。
  - p.4：cell sentence（按表达量排序的 top-1000 基因）、扰动描述（小分子 SMILES / 基因-细胞因子互作网络文本）、残差响应；p.16：Limitations。
- **Hugging Face 模型卡摘要**：`google/cellgemma-e4b`，Apache-2.0，base model `google/gemma-4-E4B-it`，7.73B 参数；相关架构摘要：weights 15.5 GB / 3 shards、13 个数据集专属 ExpressionDecoder（每个约 2,699 参数）、`controls_sample.json`、`kg_sentences.json`。
- **用户提供的材料（我未独立二次核验）**：官方后训练 = CPT（445M cell sentences）+ 全参 SFT（118M profiles、13k steps、batch 256、16K ctx、lr 5e-4→5e-5、512 TPU v5p），无 RL；官方 repo 只发布推理代码；固定 prompt `<bos><|turn>user…`；ExpressionDecoder 数据集专属。

## 2. 我写的实现与设计（不是官方代码、不是论文数值）

- `tasks/*/tests/verify/run.py`：轻量多设定 verifier（运行 `submission/infer.py`、解析 `log2fc` / `up_genes+down_genes` / `residual_sequence`、计算 PearsonΔ、DEG R²、DE Spearman LFC、AUROC、top-k overlap、归一化并写 reward）。**不是 CellGemma 官方评测代码**；指标公式是按论文 p.6 定义的近似实现（如在参考 DE 基因上算 PearsonΔ、DEG R² = Pearson²、AUROC 取 |pred| 排序等），需与论文附录 / 官方实现核对。
- `reward_s = clip((m − mean_shift) / (split_half − mean_shift), 0, 1)`、task reward 取各设定均值：基准设计，不是论文原词。
- 32 个留出设定的具体清单、各 task 的正式 `settings.json` / `inputs/` / `golden/`：**尚未生成**。

## 3. 占位合成（不可当结果引用）

- `tasks/*/tests/settings.json`：目前只有一个 `placeholder_synthetic` 设定（`placeholder: true`）。
- `tasks/*/tests/inputs/placeholder_synthetic.json`：合成输入（G001–G080 等）。
- `tasks/*/tests/golden/placeholder_synthetic.json`：随机数生成的合成 `gene_scores` / `up_genes` / `down_genes`（G001–G080），**不含实测数据**；原先把 `ref_scores` 设成 0.15 / 0.85 是随手占位，已删除；未标定时 verifier 返回 `reward = 0` 且 `calibration = "missing_ref_scores"`。
- 之前 `examples/hiv-infection` 的 golden（G001–G080）同样是合成演示，已从仓库删除。

## 4. 待办（必须基于真实数据 / 实测完成）

1. 从 CellGemma 报告附录提取 32 个留出设定的定义（数据集、扰动、细胞系/供体划分）。
2. 获取/准备对应公开数据的实测 DE 签名作为 golden（按各自许可分发）。
3. 用真实数据计算每个设定的 mean-shift 与 split-half 参考分。
4. 与 CellGemma 官方推理代码 / 论文指标逐项对齐 verifier 实现。
5. 在真实 golden 上跑 pilot，再谈结果与排名。
