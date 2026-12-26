# FVCB-CellGemma：四类扰动后训练基准（SPEC v0.3）

日期：2026-12-26  
配套：每个 task 自带 `environment/Dockerfile` 与 `tests/`（Harbor 标准 verifier：`tests/test.sh` → `tests/verify/run.py`）

## 一、定位

基座是公开的 **CellGemma**（`google/cellgemma-e4b`，Gemma 4 E4B，7.73B 参数 / 4.5B 有效参数，Apache-2.0，基座 `google/gemma-4-E4B-it`）。Agent 的任务是**后训练（post-training）CellGemma**：用自己的数据与方法把 CellGemma 调整到能预测某一类扰动的转录组响应；提交后训练后的适配器/权重 + 推理脚本。Verifier 在留出设定上跑推理脚本，与实测的 golden 差异表达（DE）比对。

基准共 **4 个 task**，每条赛道一个 task，每个 task 内部包含多个留出设定（held-out settings），覆盖 CellGemma 论文的四类扰动：小分子、基因、细胞因子、临床肿瘤微环境。

已确认的设计选择：

| 维度 | 选择 |
|---|---|
| 任务粒度 | 每条赛道一个 task（4 个 task），内部多个留出设定 |
| 后训练方法 | 不限制；方法清单见 `docs/POSTTRAINING_METHODS.md`（SFT / LoRA / QLoRA / decoder-only / CPT+SFT / RLVR / RFT / DPO / 校准等） |
| 数据与 golden | 公开数据由 agent 自找；评测用留出设定（接受公开数据可被检索的风险；不封网） |
| 临床 TME 口径 | TISCH2 临床队列差异：肿瘤 vs 正常、治疗 vs 未治疗、应答 vs 不应答、供体/细胞类型留出 |
| 基座资产 | 镜像预置 `google/cellgemma-e4b` 权重与配套文件（不预置训练数据） |
| 默认预算 | 1×GPU 12h（task.toml），全参/CPT 等重方法可按需把环境升到多卡 |

## 二、四个 task

| Task id | 赛道 | 扰动输入 | CellGemma 数据源（论文口径） | 留出设定（示例） |
|---|---|---|---|---|
| `C1-small-molecule` | 小分子 | 药物 SMILES（+ 名称） | Tahoe-100M、E.Bay、SciPlex、L1000 | 未见药物；未见药物×细胞配对；未见机制（MoA）；未见细胞；跨研究 |
| `G1-gene` | 基因 | 基因符号 + STRING top-20 互作文本 | Nadig/Replogle、VCC、Norman、Parse、Dong | 未见基因（HepG2 / Jurkat / K562 / RPE1）；未见扰动×细胞；双基因组合；未见供体/类型 |
| `K1-cytokine` | 细胞因子 | 细胞因子名 + 互作网络文本 | 论文的两个细胞因子数据集 | 未见细胞因子×细胞配对；未见细胞因子；未见供体；未见细胞类型 |
| `T1-clinical-tme` | 临床肿瘤微环境 | 临床条件对比（肿瘤 vs 正常 / 治疗 vs 未治疗 / 应答 vs 不应答）+ 细胞情境 | TISCH2 临床队列 | 队列内；跨队列；未见处理/供体/细胞特征 |

每个留出设定包含：`inputs/<setting>.json`（给模型的输入）与 `golden/<setting>.json`（实测 DE 签名：`log2fc` / `up_genes` / `down_genes`，以及用于归一化的 control / split-half / mean-shift 参考分数）。Golden 只在 verifier 阶段注入，agent 阶段不可见。

## 三、单 task 的流程

1. **Instruction**（`tasks/<id>/instruction.md`）：只说明赛道、要后训练 CellGemma、交付物与输入/输出接口；**不写评测、不提 golden、不提 verifier**。
2. **Agent**（默认 12h，1 GPU，可联网）：自己找公开数据（Tahoe-100M、L1000、Replogle/Nadig、VCC、Norman、Parse、Dong、细胞因子数据、TISCH2 等），按 CellGemma 格式构造训练样本，选择后训练方法（见方法清单），反复用本地验证迭代。
3. **提交**（`/app/submission/`）：`adapter/` 或 `checkpoint/`（可加载到 CellGemma 基座的 LoRA adapter / 合并权重 / 重训的 ExpressionDecoder）、`infer.py`、训练代码、`report.md`（数据来源、方法、验证结果、算力）。
4. **Verifier**（Harbor `tests/`，断网）：对每个留出设定运行 `python infer.py --input ... --output prediction.json`，解析预测，和 golden 比对，算分写 `/logs/verifier/reward.txt` 与 `metrics.json`。

## 四、模型输入 / 输出契约

`input.json`（示例，小分子）：

```json
{
  "track": "small_molecule",
  "perturbation": {"type": "small_molecule", "name": "atorvastatin", "smiles": "..."},
  "cell_context": {"species": "human", "cell_line": "HepG2"},
  "baseline": {"cell_sentence": ["GENE1", "GENE2", "... 按表达量排序的 top-1000 基因"]}
}
```

其他赛道字段：基因 → `{"type": "gene", "name": "TP53", "kg_sentence": "..."}`；细胞因子 → `{"type": "cytokine", "name": "IFNG", "kg_sentence": "..."}`；临床 TME → `{"type": "clinical_tme", "contrast": "tumor_vs_normal", "details": "..."}`。

`prediction.json`（三种任选其一）：

```json
{"up_genes": ["..."], "down_genes": ["..."]}
{"residual_sequence": "+GENE1 -GENE2 +GENE3 ..."}
{"log2fc": {"GENE1": 0.8, "GENE2": -0.5}}
```

说明：CellGemma 原生输出是带符号的残差基因序列（`+GENE/-GENE`）；`ExpressionDecoder` 是数据集专属的（官方 13 个，每个约 2,699 参数），换新 assay 需要重训。所以 verifier 默认直接在离散序列层面对 golden 打分，不依赖 decoder；若 agent 提交了为新 assay 重训的 decoder，则额外用连续 log2FC 口径复算。

## 五、评分

指标沿用 CellGemma 论文：主指标 **PearsonΔ**（预测扰动效应与实测扰动效应在 DEG 上的相关），辅助指标 DEG R²、DE Spearman LFC、ROC-AUC / PR-AUC、gene-set overlap。

对每个留出设定 s：

```
reward_s = clip( (m_s − m_meanshift_s) / (m_upper_s − m_meanshift_s), 0, 1 )
```

- `m_s`：提交模型在该设定的指标（如 PearsonΔ）；
- `m_meanshift_s`：群体均值响应基线（CellGemma 论文中 Normalized Recovery 32.7%）在同一设定的分数；
- `m_upper_s`：split-half 重复实验上限（论文中归一化的 1 点）。

**task reward = 该赛道所有留出设定 `reward_s` 的均值**（写入 `reward.txt`；各设定分数、指标明细写入 `metrics.json`）。`reward = 0` 表示与 mean-shift 基线持平，`1` 表示达到 split-half 上限。硬门槛：提交中有可加载的适配器/权重；`infer.py` 可在无网环境运行并写出合法 JSON；输出覆盖足够基因；不触发 schema/复现失败。

## 六、环境与资产

镜像预置（只读 `/opt/cellgemma`）：

- `google/cellgemma-e4b` 权重（3 个 safetensors，约 15.5 GB）、config、generation_config；
- 扩展词表 tokenizer（262,144 + 19,881 个基因 token）；
- `kg_sentences.json`（STRING top-20 互作文本）、`controls_sample.json`（对照 cell sentences）；
- 13 个数据集专属 `ExpressionDecoder`；
- 固定 prompt 模板说明（`<bos><|turn>user…`，非对话模型，不支持 system prompt / thinking）；
- 我们补充的 **starter kit**（官方只给推理代码，没有训练/预处理代码）：residual 序列构造、pseudobulk / OT control pairing、decoder 重训脚本、示例 SFT 数据格式与训练循环骨架。Agent 可改可不用。

依赖：PyTorch（CUDA）、transformers（支持 Gemma4ForCausalLM）、peft、bitsandbytes、anndata/scanpy、numpy/pandas/scipy。默认 `task.toml`：`cpus = 8`、`memory_mb = 65536`、`gpus = 1`、`[agent] timeout_sec = 43200`；全参/CPT 档可在 task.toml 调整为多卡与更长超时。

## 七、数据与防泄漏口径

按已确认选择：**公开数据 + 留出设定**。四类数据源都是公开的；agent 联网自行找数据；评测的留出设定来自公开数据集，理论上可被检索。该口径把基准定位为“测公开数据上的后训练能力”，不声称零泄漏。若要收紧，可随时切换三档之一：给训练划分/隐藏测试集；隐藏测试用未公开数据；盲化扰动 ID。

## 八、Verifier（Harbor）

```text
tests/
├── test.sh                 # 入口：python3 /tests/verify/run.py …，写 /logs/verifier/reward.txt + metrics.json
├── settings.json           # 本赛道留出设定清单与权重
├── inputs/<setting>.json   # 每个设定的输入（扰动描述 + 细胞情境 + baseline cell_sentence）
├── golden/<setting>.json   # 实测 DE + control / mean-shift / split-half 参考分数
└── verify/run.py           # 跑 infer.py → 解析 → 算分 → 写 reward
```

`run.py` 流程：加载 settings → 对每个设定把 `inputs/<setting>.json` 交给 `/app/submission/infer.py`（子进程，断网，超时保护）→ 解析 `prediction.json`（`log2fc` / 上下调列表 / `residual_sequence`）→ 与 `golden/<setting>.json` 算 PearsonΔ、DEG R²、DE Spearman、AUROC、overlap → 按公式映射 `reward_s` → 平均写 `reward.txt`、明细写 `metrics.json`。

当前四个 task 的 `tests/verify/run.py` 已实现上述多设定逻辑，并已填入真实实测设定：C1（3 个，GSE160244 三种药物条件）、G1（6 个，Datlinger 2017 Jurkat CRISPR 敲除）、K1（6 个，GSE96583 PBMC IFN-β 的 6 个细胞类型）、T1（6 个，GSE115978 黑色素瘤 post-treatment vs naive 的 6 个细胞类型）。`golden/<setting>.json` 中的 `gene_scores` 为实测 log1p(CP10K) pseudobulk 差，`ref_scores.mean_shift` 为“其它设定平均效应”在该设定 DE 基因上的 PearsonΔ，`ref_scores.split_half` 为同设定两半细胞（供体/重复/样本分层或随机）的 PearsonΔ，均在同批真实数据上计算。数据来源、计算规则与已知局限（例如 K1 与部分 C1 设定的 mean-shift–split-half 区间很窄）见 `docs/PROVENANCE.md`。`environment/Dockerfile` 只装依赖，不打包任何数据或金标；inputs/golden 只在 verifier 阶段经 `/tests` 注入。

## 九、Pilot 与风险

- **Pilot**：先做 `C1-small-molecule`（先验证后训练链路：基座加载 → LoRA SFT → infer → 评分），再做 `G1-gene`、`K1-cytokine`、`T1-clinical-tme`。
- **风险**：CellGemma 官方无训练代码和预处理管线（starter kit 需自建）；论文全参 SFT 规模（13k 步、batch 256、16K 上下文、512 TPU v5p）在单卡上不可能，LoRA 又未被论文验证；`ExpressionDecoder` 数据集专属，新 assay 必须重训；固定 prompt / 非对话模型；公开数据泄漏不可消除。
- **研究问题**：在这四类扰动上，按预算内的后训练方法（LoRA/QLoRA/decoder-only/RLVR/RFT 等），agent 能把 CellGemma 的 Normalized Recovery 推到哪里？能否超过 mean-shift 基线（32.7%）与 TxPert（30.8%）？
