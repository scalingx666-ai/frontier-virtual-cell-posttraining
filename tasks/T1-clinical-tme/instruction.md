# 临床肿瘤微环境预测：CellGemma 后训练

请用任何办法对给定的 CellGemma 基座做后训练，使它能够预测临床肿瘤微环境（TISCH2 类队列）中不同临床条件下的细胞状态变化。

你可以使用任何后训练方法（SFT、LoRA、QLoRA、decoder 重训、偏好/奖励优化等均可），自由选择公开数据与训练策略，过程中可以反复用不同输入测试你的模型。

## 交付物（/app/submission/）

1. 后训练后的模型：`adapter/`（LoRA/QLoRA 适配器）或 `checkpoint/`（合并权重 / 重训的 decoder 等），必须能加载到本地缓存的 CellGemma 基座（`/opt/cellgemma`）。
2. 推理脚本：`infer.py`
   调用方式：`python infer.py --input input.json --output prediction.json`
3. 训练代码与 `report.md`（数据来源、方法、本地验证结果、算力、局限）。

## 输入 / 输出格式

input.json 示例：

```json
{"track": "clinical_tme",
 "perturbation": {"type": "clinical_tme", "contrast": "tumor_vs_normal", "details": "..."},
 "cell_context": {"species": "human", "cell_type": "CD8+ T cell", "cohort": "..."},
 "baseline": {"cell_sentence": ["GENE1", "..."]}}
```

prediction.json 三种写法任选其一：

```json
{"up_genes": ["GENE_A", "..."], "down_genes": ["GENE_B", "..."]}
{"residual_sequence": "+GENE_A -GENE_B ..."}
{"log2fc": {"GENE_A": 0.8, "GENE_B": -0.5}}
```

推理阶段无网络访问，模型必须自包含（CellGemma 基座 + 你的适配器/权重）。CellGemma 是非对话模型，使用其固定 prompt 模板。
