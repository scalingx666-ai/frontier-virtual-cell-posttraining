# 小红书宣传文案（FVCB-CellGemma，2026-12-26 开源后最新版）

> 说明：红狐爆款数据 API 未配置（`REDFOX_API_KEY` 缺失），无法拉取实时热门笔记与互动数据；以下按通用小红书爆款结构撰写，不编造参考笔记数据。

### 推荐标题
1. AI能自己后训练虚拟细胞模型吗？
2. 开源：Agent后训练细胞模型benchmark
3. 四类扰动一次测完的虚拟细胞benchmark
4. GitHub已开源｜虚拟细胞后训练基准
5. 让Agent自己调CellGemma，能行吗？
6. DeepMind开源CellGemma，我们拿它出题了

### 正文内容
DeepMind 12 月刚开源的 CellGemma 都看了吗👀
Gemma 4 E4B 基座 · 4.5B 有效参数 · 5.64 亿单细胞、5000 亿 token 训练。论文里它把扰动响应重新表述成「相对群体均值响应的残差」，统一覆盖小分子、基因、细胞因子和临床肿瘤微环境四类扰动。

我们把它做成了一个 benchmark 并已开源到 GitHub🎉
想回答一个问题：**给前沿 coding agent 一个 CellGemma 基座，让它自己找公开数据、自己做后训练——它能把虚拟细胞模型调到超过 mean-shift 基线吗？**

四个 task（标准 Harbor 格式）：
🧪 C1-small-molecule：小分子扰动（药物 SMILES）
🧬 G1-gene：基因扰动（敲除 / 敲低 / 组合 + STRING 互作网络）
🛡️ K1-cytokine：细胞因子刺激
🏥 T1-clinical-tme：临床肿瘤微环境（TISCH2 队列：肿瘤 vs 正常 / 治疗 vs 未治疗等）

几个挺有意思的设计👇
1️⃣ 没有 Oracle：每个 task 只有 instruction.md、task.toml、environment/Dockerfile 和 tests/；environment 里不放任何数据，金标只在 tests/（verifier 阶段注入）
2️⃣ Verifier 完全确定性，无 LLM judge：跑你提交的 infer.py → prediction.json（log2fc / up_down / residual_sequence 三种都认）→ 和隐藏的实测差异表达 golden 比对
3️⃣ 指标就是 CellGemma 口径：PearsonΔ 主指标 + DEG R² / DE Spearman / AUROC / top-k overlap；0 = mean-shift 基线，1 = split-half 重复实验上限
4️⃣ 后训练方法不限：LoRA、QLoRA、decoder 重训、CPT+SFT、RFT，甚至 RLVR（离散 +GENE/-GENE 序列天然可验证 reward）
5️⃣ 已本地跑通 verifier 冒烟测试；四个 task 现在带 placeholder 合成设定，接下来换真实的 CellGemma 留出设定和实测 golden，跑 pilot

GitHub（链接放评论区）：
scalingx666-ai/frontier-virtual-cell-posttraining
论文目标 NeurIPS D&B，正在推进📄

想蹲后续、对虚拟细胞后训练或 agent benchmark 感兴趣的，评论区「蹲」一下～
你觉得 agent 能超过 mean-shift 基线吗？来押一票👀

### 推荐标签
#虚拟细胞 #CellGemma #AI4Science #AI科研 #Agent #大模型 #benchmark #生物信息学 #单细胞测序 #顶会论文

### 爆款公式来源
**参考的爆款规律**：热点发布开场 + 反常识疑问标题（≤20 字）+ 数字分点干货（5 点）+ 进度透明 + 评论区「蹲」/ 投票互动 + 领域标签矩阵。

**参考的爆款笔记**：暂无（红狐热门笔记 API Key 未配置，无法拉取真实热门笔记与互动数据；不编造链接和数据）。

### 备用短版（约 120 字）
DeepMind 刚开源的 CellGemma 被我们拿来出题了：不告诉 Agent 训练数据，让它自己找公开数据后训练，再做四类扰动预测（小分子、基因、细胞因子、临床 TME）。标准 Harbor 任务 + 确定性 verifier，没有 Oracle、environment 不放数据，0 分 = mean-shift 基线，1 分 = split-half 上限。GitHub 已开源：scalingx666-ai/frontier-virtual-cell-posttraining，蹲一个～
