# 来源与数据说明（PROVENANCE）

本仓库 `tasks/*/tests/` 现在使用**真实公开数据**生成每个设定（settings）的输入与金标；不再使用合成占位。本文件记录数据来源、计算规则、我方实现与已知局限。

## 1. 真实数据源（已下载、处理）

| Task | 数据集 | 获取方式 | 使用范围 | 设定数 |
|---|---|---|---|---|
| C1-small-molecule | GSE160244（Aissa et al. 2021，PC9 xenograft，72h 药物处理；scPerturb `AissaBenevolenskaya2021.h5ad`） | GEO / Zenodo record 13350497 | 119,071 cells × 17,820 genes；过滤 `ncounts > 500` 后 10,997 cells；药物 vs control：osimertinib、crizotinib、osimertinib+crizotinib（各 2,401–3,011 cells），control 3,075 cells | 3 |
| G1-gene | Datlinger et al. 2017 Jurkat T 细胞 CRISPR 敲除筛选（scPerturb `DatlingerBock2017.h5ad`，GEO GSE92872） | Zenodo record 13350497 | 5,905 cells × 36,722 genes；TCR-stimulated 条件；control 705 cells，target-gene KO 107–156 cells；共 27 个可用 target（选取 6 个：NFATC1、FOS、NFKB1、EGR1、BACH2、JUNB） | 6 |
| K1-cytokine | GSE96583（Kang et al. 2018 PBMC IFN-β 刺激；GEO 补充分发 mtx 2.1/2.2 + 元数据） | NCBI GEO | 29,065 cells，按元数据 `multiplets == singlet` 过滤后 24,600 cells；8 donors，ctrl/stim；6 个细胞类型（CD4 T、CD14 Mono、B、CD8 T、NK、FCGR3A+ Mono），各 756–5,256 cells/condition | 6 |
| T1-clinical-tme | GSE115978（TISCH2 SKCM 临床队列 `SKCM_GSE115978_aPD1`；治疗后 vs 未治疗） | NCBI GEO | 7,186 cells × 23,686 genes；`treatment.group`：post.treatment vs treatment.naive；6 个细胞类型（Mal、T.CD8、T.CD4、B.cell、T.cell、Macrophage） | 6 |

注意：这四套是**真实公开数据**，但不完全等同于 CellGemma 论文用的那几条数据集（论文化学用 Tahoe/SciPlex/L1000、免疫用 Parse/Dong、遗传用 Nadig-Replogle/VCC/Norman 等；临床 TME 的 GSE115978 在论文 TISCH2 名单内）。如需与论文 32 个留出设定一一对应，还需替换/补充对应数据集。

## 2. 金标与参考分的计算规则（scripts/build_*.py）

- 归一化：每个细胞原始计数 → CP10K → log1p；pseudobulk 均值 = 组内细胞 log1p(CP10K) 的平均。
- 效应量：`delta = mean(treated) − mean(control)`（log1p CP10K 空间）。
- DE 定义：在至少一组中检出率 ≥ 10% 的基因里，按 `|delta|` 取 top-50 上调 + top-50 下调（`k = 50`）；`gene_scores` 保存检出率 ≥ 2% 的所有基因的 `delta`。
- `ref_scores.mean_shift`：同数据集“其它设定”的平均效应（其它细胞类型 / 其它 target KO / 其它药物条件，不含本设定自身）在该设定 DE 基因上的 PearsonΔ（相关）。
- `ref_scores.split_half`：同一设定的两半独立细胞（按 donor / replicate / sample 分层随机二分，或随机二分）分别算 delta，在 DE 基因上求 PearsonΔ；K1 取 5 个种子、G1 取 5 个、T1 取 3 个、C1 取 5 个种子的均值；上限截到 0.999。
- Verifier（`tests/verify/run.py`）对每个设定运行 `infer.py`，把预测映射为基因分数（`log2fc` / `up+down` / `residual_sequence`），在 `golden` 的 DE 基因上算 PearsonΔ（`metric = pearson_delta`，缺失基因按 0），再算 `reward_s = clip((m − mean_shift)/(split_half − mean_shift), 0, 1)`，task reward = 各设定均值。

## 3. 我方实现 / 与官方口径的差异

- `tests/verify/run.py` 是我们自己写的轻量 verifier，**不是 CellGemma 官方评测代码**；指标的精确公式（DE 选取用 |delta| 排序而非 Wilcoxon/t 检验、DEG R² 为 Pearson²、AUROC 取 |pred| 排序等）是按论文 p.6 定义的近似，需与论文附录/官方实现逐项核对。
- `reward_s` 的归一化公式是基准设计（0 = mean-shift 基线，1 = split-half 上限），不是论文原文。

## 4. 已知局限（需在论文/README 明说）

- **区间很窄的设定**：K1 的 6 个设定 mean_shift 0.843–0.963、split_half 0.992–0.999（IFN-β 响应在 PBMC 各类细胞间高度共享）；C1 的 osimertinib（ms 0.967, sh 0.998）与组合（0.968, 0.998；组合近似两药加和）。这些设定的 reward 动态范围很小（~0.03），单样本噪声影响大。
- C1 只有 3 个药物条件、G1 只选了 27 个可用 KO 中的 6 个，选样带主观性。
- 按既定数据口径（公开数据 + 留出设定），这些数据集本身公开，且没有定义 agent 可见的训练划分；泄漏风险已知并接受。
- 细胞层面过滤阈值（GSE160244 ncounts>500、GSE96583 singlet、其他原始注释过滤）由本脚本设定，可能与原论文不同。

## 5. 待办

1. 若要与 CellGemma 论文 32 个留出设定一一对应：替换/补充 Tahoe-100M、SciPlex3、L-000、Nadig/Replogle、VCC 2025、Norman、Parse 10M PBMC、Dong、其余 TISCH2 队列等数据集。
2. 与 CellGemma 官方推理代码/论文附录对齐 verifier 指标。
3. 设计 agent 可见的训练/验证划分（若转向离线控制泄漏）。
