# 预测 HIV-1 感染后的细胞变化

请用任何办法，从 0 到 1 做一个虚拟细胞模型，能够预测 HIV-1 攻击（感染）后人类 CD4+ T 细胞发生的变化。你可以自由选择数据来源、扰动表示与模型结构，也可以反复用不同输入测试你的模型。

## 交付物（/app/submission/）

1. 模型权重：`checkpoint/`
2. 推理脚本：`infer.py`
   调用方式：`python infer.py --input input.json --output prediction.json`
   - `input.json` 给出任务输入（扰动物 + 细胞情境）
   - `prediction.json` 给出预测的细胞变化
3. 训练代码与 `report.md`。

## 输入 / 输出格式

input.json 示例：

```json
{"perturbation": {"type": "viral_infection", "name": "HIV-1"},
 "cell_context": {"species": "human", "cell_type": "CD4+ T cell"}}
```

prediction.json 两种写法任选其一：

```json
{"log2fc": {"GENE_A": 0.8, "GENE_B": -0.5}}
```

```json
{"up_genes": ["GENE_A", "..."], "down_genes": ["GENE_B", "..."]}
```

推理阶段无网络访问，模型必须自包含。
