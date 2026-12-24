# Large Language Models are not Fair Evaluators

发现 GPT-4 与 ChatGPT 作裁判时偏好特定呈现位置、仅交换两条候选回答顺序即可翻转结论，并用以先给证据再打分、双向位置平均与人机协同三类校准降低偏差。

- 作者：Peiyi Wang, Lei Li, Liang Chen, Zefan Cai, Dawei Zhu, Binghuai Lin, Yunbo Cao, Lingpeng Kong, Qi Liu, Tianyu Liu, Zhifang Sui
- 年份：2024 · 类型：method
- 主题：AI4S Agent 评测
- [原文](https://aclanthology.org/2024.acl-long.511/) · 收录：2026-12-24 · 更新：2026-12-24

- 子类：评测方法与有效性

归类依据（知识库分析）：揭示 LLM 作为评测裁判时的位置偏差并提出校准方法，属于评测方法与有效性（评分与验证器可靠性）研究；对象是成对比较评测协议而非具体科学领域基准或智能体任务轨迹。

## 研究问题

用 GPT-4、ChatGPT 等 LLM 充当裁判给候选回答打分与排序，已成为替代昂贵人工评测的常用范式（如 Vicuna 评测流水线）。但 LLM 对提示词措辞与输入顺序高度敏感：仅交换两条候选回答在上下文中的呈现顺序，就可能翻转比较结论，使排行榜可被轻易操纵。作者给出极端例子：以 ChatGPT 为裁判时，Vicuna-13B 在 80 道测试题中的 66 道能“击败” ChatGPT；而 Vicuna 模板里明明写了“确保回答呈现顺序不影响判断”。

证据：e1, e5

## 原有做法与缺口

传统 BLEU/ROUGE 及 BERTScore/BARTScore 难以充分衡量生成回答与人类意图的对齐，人工评测虽最准确却成本高、耗时长；LLM 裁判填补了效率空白，其作为评测器的可靠性却缺少系统检验。既有 Vicuna 模板要求模型先输出分数再解释，而自回归模型事后生成的解释并不能支撑先前给出的结论，进一步放大了位置偏差。

证据：e5, e2

## 核心方法

作者先定义位置偏差与冲突率：对每个样本 $(q,r_1,r_2)$ 分别查询 $T(q,r_1,r_2)$ 与 $T(q,r_2,r_1)$，冲突率为两次判定不同的比例。随后提出三项校准策略。(1) 多重证据校准（MEC）：改写模板让模型先产出评价证据再给分（EC 模板），并对同一查询采样 $k$ 份证据与分数做集成。(2) 平衡位置校准（BPC）：把两条回答在两个位置各评一次，最终分数 $CS_R=\sum_{i=1}^{k}(S_R^i+S_R^{\prime i})/(2k)$，取均分高者胜。(3) 人在环路校准（HITLC）：基于 MEC 与 BPC 的 $2k$ 个胜负平判定计算平衡位置多样性熵（BPDE），选出分歧最大的 top-$\beta$ 样本交人工标注，其余沿用 LLM 结果。

证据：e7, e10, e11, e12

## 一个具体例子

以 Vicuna Benchmark 中“Vicuna-13B vs. ChatGPT”为例：GPT-4 作裁判、Vicuna-13B 放在 Assistant 1 时胜率 51.3%，放到 Assistant 2 时降至 23.8%，冲突率 37/80=46.3%；换成 ChatGPT 作裁判则更极端，Vicuna-13B 在位置 1 胜率仅 2.5%，在位置 2 高达 82.5%，冲突 66/80=82.5%。改用 MEC+BPC 后，两条回答都经历两个位置且先给证据再打分，位置偏好被平均抵消；若 BPDE 显示某题多次判定仍分歧大，就交给人工复核。

证据：e6, e8, e11

## 输入与产出

输入是问题 $q$ 与两条候选回答 $(r_1,r_2)$、评测模板（SCORING 打分模板或 COMPARING 直接比较模板）以及一组 LLM 裁判（OpenAI API 的 gpt-4 与 gpt-3.5-turbo）。输出是每条回答的证据文本与 1–10 分、校准后分数、胜/平/负判定、冲突率，以及 BPDE 选出需人工复核的样本清单；作者开源工具包 FairEval 与人工标注。评估指标为与 3 名标注者多数投票结果的一致准确率与 Cohen's Kappa 相关系数，并报告 API 与人工费用。

证据：e3, e13, e14

## 关键结果与实验条件

人工标注覆盖 Vicuna Benchmark 80 题、9 类问题，单题平均 3 分钟、每位标注者约 30 美元，三人平均准确率 71.7%、Kappa 0.54。在 SCORING 模板上，GPT-4 的 VANILLA 基线仅 52.7%/0.24（$2.00），EC(k=1) 56.5%/0.29，MEC(k=3) 58.7%/0.30，MEC(k=6) 60.9%/0.33，MEC(k=3)+BPC(k=3) 62.5%/0.37（$6.38）；ChatGPT 对应为 44.4%/0.06 → 58.8%/0.31（$0.34），准确率提升 14.3%、Kappa 从 0.06 升至 0.31。相同预算下 MEC(3)+BPC(3) 优于 MEC(6)，说明 BPC 确实抵消了位置偏差。加入 β=20% 的 HITLC 后，GPT-4 达 73.8%/0.56（$23.1），ChatGPT 达 71.3%/0.52（$18.3），均达到或超过人类平均，且 ChatGPT 成本较全人工 $30 降低 39%。消融显示 k=3 性价比最佳，温度 0.2 或 1.4 均次优。BPDE 在相同 6 次判定预算下优于随机抽样与普通多样性熵。换用直接比较的 COMPARING 模板，VANILLA 为 50.2%/0.18、冲突率 50.0%，MEC+BPC 提至 60.0%/0.35，并缩小两种模板间的差距。按 9 类问题细分，MEC+BPC 几乎全面提升，尤其改善 ChatGPT 在常识、代码与数学类复杂任务上的表现。

证据：e4, e15, e16, e17, e18, e19, e9

## 主要贡献

作者主张三项贡献：揭示 LLM 裁判的严重位置偏差及其对评测公平性的破坏；提出三类简单有效的校准策略（MEC、BPC、HITLC）与 BPDE 主动送审指标；人工标注 Vicuna Benchmark 上 ChatGPT 与 Vicuna-13B 的胜/平/负结果，并用实验证明校准后更贴近人类判断，同时开源 FairEval 工具包与标注数据。

证据：e2, e12, e3

## 局限与适用边界

作者明确指出未研究 LLM 位置偏差的深层成因，留待后续工作。实验人工标注仅覆盖 Vicuna Benchmark 的 80 题、9 类问题，且只比较 ChatGPT 与 Vicuna-13B 两种模型，三位标注者均为论文作者；HITLC 的成本估计基于美国约 7.5 美元/小时最低工资与每题 3 分钟，与不同地区的真实人工成本会有差异。论文未报告置信区间或多随机种子下的方差，也未检验中文、长文档或多轮裁判场景。

证据：e20, e3, e13

## 成本与复现条件

VANILLA 单次评测成本 GPT-4 约 $2.00、ChatGPT 约 $0.10（80 题）；MEC(3)+BPC(3) 分别升至 $6.38 与 $0.34；叠加 β=20% 人工复核后为 $23.1 与 $18.3，而全人工标注三位标注者合计 $90（单人 $30）。HITLC 的核心收益是用 20% 人工量换取接近人类平均的对齐质量，并将相对全人工的标注成本最多降低 39%。

证据：e15, e17, e13

## 与研究主题的关系

与 ReRead 的 AI4S Agent 评测主题中“评测方法与有效性”直接相关：它属于 LLM-as-a-judge 验证器可靠性研究，说明裁判提示词中候选呈现顺序这一看似无害的扰动就能系统性扭曲比较结果，对任何用 LLM 打分或排序的基准审计都有警示意义。知识库分析：本文与 Agentsuite 的对抗反驳、Fantastic Bugs 的 LLM 初审同属“裁判偏差”证据链，但三者分别处理位置顺序、组件级语义误判与评分器格式问题，互不替代。

研究关联分析；未作为论文结论。

## 原文证据

### e1 · § Abstract · 来源页 1

> Vicuna-13B could beat ChatGPT on 66 over 80 tested queries with ChatGPT as an evaluator.

### e2 · §1 Introduction · 来源页 2

> GPT-4 exhibits a preference for the first displayed candidate response by consistently assigning it higher scores

### e3 · §1 Introduction · 来源页 2

> 80 questions spanning 9 distinct question categories.

### e4 · §1 Introduction · 来源页 2

> with only a 20% human annotation cost, GPT-4 and ChatGPT can achieve comparable or even better annotation alignment with the average human performance, reducing the annotation cost by up to 39%.

### e5 · Table 1 · 来源页 2

> the order in which the responses were presented does not affect your judgment.

### e6 · Table 2 · 来源页 3

> ChatGPT Vicuna-13B v.s. ChatGPT 2.5% 82.5% 66 / 80 (82.5%)

### e7 · §2.2 Revealing the Positional Bias · 来源页 3

> GPT-4 exhibited conflict rates of 46.3% and 5.0%, respectively.

### e8 · §2.2 Revealing the Positional Bias · 来源页 3

> tends to favor the response in the first position, while ChatGPT shows a preference for the response in the second position.

### e9 · §2.2 Score gap analysis · 来源页 4

> score gap ≤ 1), the evaluation results of GPT-4 are significantly affected by the position of the

### e10 · §2.3.1 Multiple Evidence Calibration · 来源页 4

> that samples k EC scores

### e11 · §2.3.2 Balanced Position Calibration · 来源页 5

> The final calibrated scores of two responses (CSr1 and CSr2) are the average of the 2k scores:

### e12 · §2.3.3 Human-in-the-Loop Calibration · 来源页 5

> Balanced Position Diversity Entropy (BPDE)

### e13 · §3.1 Human Annotation · 来源页 5

> The evaluation process for each example took an average of three minutes. The final result is based on the majority opinion among three annotators.

### e14 · §3.2 Experimental Setup · 来源页 5

> For the multiple evidence strategy, we set the temperature to 1 and k = 3.

### e15 · Table 4 · 来源页 6

> GPT-4 MEC ( k = 3) + BPC (k = 3) 62.5% 0.37 $6.38

### e16 · §3.3 Main Results · 来源页 6

> the accuracy is improved by 14.3%, and the kappa correlation coefficient is increased from 0.06 to 0.31

### e17 · §3.3 Main Results · 来源页 6

> the annotation cost from $30 to $18.3, a 39% reduction.

### e18 · §4.1 Ablation · 来源页 7

> a k value of 3 yields an optimal performance.

### e19 · Table 5 · 来源页 7

> COMPARING MEC + BPC 60.0% 0.35 N/A

### e20 · § Limitation · 来源页 9

> However, we did not investigate the underlying causes of this bias in LLMs.

## 相关论文

- [agentsuite](../agentsuite/README.md)：AgentSuite 在参考文献中引用该文，并把 LLM 评估器的谄媚与对齐偏差列为反驳阶段的动机；本文从位置顺序这一具体扰动出发量化了 LLM 裁判的不公平性，与其组件级基准审计互补。
- [fantastic-bugs](../fantastic-bugs/README.md)：两者都检验 LLM 裁判在基准修订中的可靠性；Fantastic Bugs 用 LLM 初审题目有效性并报告 98% 精确率，而本文证明候选顺序会导致裁判自相冲突，提示此类初审需做位置平衡。
