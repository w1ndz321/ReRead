# ARD-Review: Generating Accurate, Reasonable, and Diverse AI Peer Reviews

用「高召回严苛批评 + 对抗过滤去 GUNI + 检索人类历史审稿校准分数」的两段式流水线生成低同质化 AI 审稿，并用 393 篇 ICLR 2026 论文的 ARD-Bench 同时测量分数误差、有效性胜率与跨论文重叠度。

- 作者：Wenqi Marshall Guo, Shiyu Zhou, Guangzeng Han, Qingyun Qian, Mohamed Shehata, Shan Du
- 年份：2026 · 类型：method
- 主题：AI4S Agent 评测
- [原文](https://arxiv.org/pdf/2612.19869v1) · 收录：2026-12-24 · 更新：2026-12-24

- 子类：评测方法与有效性

归类依据（知识库分析）：论文提出 AI 审稿生成流水线并提出评测套件 ARD-Bench，核心测量问题是 AI 审稿分数有效性、意见真实性（非 GUNI）与跨论文多样性，属于评测方法与通用评价可靠性背景（eval-validity），不属于具体科学领域基准，也不主张 RSI 闭环或机制可解释性。

## 研究问题

这篇论文关注 AI 同行评审里两类相互纠缠的问题：一是生成内容质量，现有审稿系统常给出泛泛而谈（generic）、越出论文范围（unsuited）、吹毛求疵（nitpicky）或事实性错误（invalid）的意见，作者把它们概括为 GUNI。作者担心作者按这些意见反复修改时会「防御性写作」，把审稿意见和论文本身都推向同质化。二是评分校准，很多系统不看人类历史审稿意见就直接给分，分数未必对齐人类评审尺度。

证据：e1, e2

## 原有做法与缺口

作者把现有设计缺陷归到几种具体机制上。CSPaper 给 5 个智能体预先指定固定分数（1–10 分、步长 2 分）再合并意见，低分角色在找不到致命伤时被迫把小事夸大为重大缺点，而这些话表面合理，容易混进终稿。DeepReviewer-V2 用注释数量门槛防止提前结束，迫使模型凑出琐碎问题；ReviewerToo 与 DIAGPaper 引入作者 rebuttal 过滤批评，又可能放大 LLM 的谄媚倾向、抬高分数。同时，已有评测几乎只看与人类评分的相关性，忽略了审稿内容的跨论文同质化；直接联网的基线还可能检索到公开录用结果造成数据泄漏。

证据：e3, e4, e14

## 核心方法

ARD-Review 把「广泛找问题」和「决定哪些意见成立、给多少分」拆成两个阶段。第一阶段是 Harsh Critic（H），以召回率优先审方法严谨性、评估有效性、比较公平性、证据强度、内部一致性和意义，同时输出潜在缺点 $W$、合理优点 $S$ 与其他建议 $C$。作者刻意让同一个 H 同时写优缺点，因为单独的优点智能体曾在下游引发谄媚（后续模型因论文「仍有可取之处」而不敢打低分）。第二阶段是 Merger（M），由 Filter（F）和 Calibrator（K）组成：F 对照论文逐条核查，删除或降级无锚点的泛泛批评、超范围要求、排版挑剔和事实误读，把缺点分为 fatal、major、minor、trivial、nice-to-have、removed 六档（被删项放入 Removed Points 供作者参考，不作为主审稿），且不用 rebuttal 智能体。K 再用同一个 Merger 的上下文做检索校准：语料是 DeepReview-13k 中的 2024–2025 ICLR 投稿（含原文、人类审稿和分数，共约 13k 篇，与测试集无相同论文 ID）。K 先生成主题查询做按分数分层的检索得到 $A_1$，估计粗分区间 $I_1=[\ell_1,u_1]$；再在 $s_i\in I_1$ 内检索更密的参照 $A_2$，把最终分数定在 $\{k/2: k=1,\dots,20\}$（0.5 到 10 分）并给出接收/拒稿建议；证据仍模糊时可再检索一次，总计最多 3 轮。

证据：e2, e5, e6, e7, e8, e29

## 一个具体例子

附录 B 给了一个完整的审稿实例：对象是 2024 年论文 SEA（Sparse Linear Attention with Estimated Attention Mask），因 SEA 是 2024 年工作，生成 ARD-Review 审稿时关闭了 RAG 打分。最终 ARD-Review 给出 6 条编号缺点，第 1 条直接指出表 2 缺「同样训练 10k 步、同样 Wikitext-2 数据」的 vanilla OPT 微调对照行：表中 Vanilla 的 29.2 / 13.9 PPL 更像预训练模型直接测得的数值，因此 SEA 的 26.0 vs 29.2 和 13.5 vs 13.9 提升究竟来自架构还是微调无法干净归因，并建议补一行低成本实验。第 3 条还给出具体延迟对比（OPT-125M 6.76ms vs 4.88ms，350M 9.43ms vs 6.71ms，1.3B 21.57ms vs 16.49ms），指出 SEA 在所有已测长度上都比原生注意力慢，延迟优势只在约 $2^{13}$ 及以上才显现。注意这是附录中的单篇定性展示，不是 ICLR 2026 测试集上的平均统计结果。

证据：e21, e22, e27

## 输入与产出

系统输入是一篇论文 PDF（作者用 Marker 解析，DeepSeek 版在 OpenAI Agent SDK、Claude 版在 Claude Agent SDK 上实现）以及校准参考集 $\mathcal{D}=\{(P_i,R_i,s_i)\}$。每篇论文的交付物包括：一段带优缺点和严重程度分级的最终审稿 $R$、一个 0.5–10 区间按 0.5 步长的分数 $s$ 与接收/拒稿决定，外加单列在 Removed Points 里的被剔除意见及剔除理由（主要面向作者改稿）。评测套件 ARD-Bench 输出 MAE、平均有符号误差 ME（表中记为 Bias）、Spearman $\rho$、Pearson $r$、AUROC，以及基于 GLM 裁判的两两有效性胜率与跨论文缺点重叠度。

证据：e5, e29, e16

## 关键结果与实验条件

主测试集 ARD-Bench 含 393 篇 ICLR 2026 投稿，使用 rebuttal 前的审稿分数，并删除了录用论文里的 “Published in ICLR 2026” 字样防泄漏。打分指标中，Spearman/Pearson 越高越好，MAE 和 Bias 绝对值越小越好（Bias 为正表示偏宽容/谄媚，为负表示偏严）。ICLR 2026 上 1–10 分制的关键结果（表 2，AI 分数与人类全部评审均分比较）如下：

| 方法 | Spearman ↑ | Pearson ↑ | MAE ↓ | Bias | AUROC ↑ |
|---|---|---|---|---|---|
| Direct Review | 0.4644 | 0.5117 | 2.0198 | +1.6588 | 0.7186 |
| CSPaper（离线，GPT-5.4） | 0.5650 | 0.5713 | 1.4157 | +0.9120 | 0.7455 |
| DeepReviewer-V2 | 0.5167 | 0.5587 | 1.6959 | +1.4053 | 0.7545 |
| 人类 one-vs-one | 0.4625 | 0.4831 | 1.7064 | — | 0.8096 |
| Ours（DeepSeek-V4-Flash） | 0.5487 | 0.6137 | **1.3335** | +0.8336 | 0.7417 |
| Ours（Sonnet 4.6） | **0.6376** | **0.7000** | 1.3636 | +1.0187 | 0.7879 |

内容结果上，ARD-Review（DeepSeek）对六个 AI 对手的两两有效性胜率分别为 77.00%、83.25%、72.92%、98.97%、88.89%、92.01%，总体 85.53%，但图中黑线标注的是按裁判误差折算的敏感区间而非置信区间。跨论文缺点重叠度（越低越多样）上，ARD-Review（DeepSeek）为 0.508664，接近 Direct Review 的 0.473370、低于人类审稿的 0.567139，而 CSPaper 为 0.708187、CSPaper-Online 高达 0.833470。不过结论有明确的统计边界：与联网不可信的 CSPaper-Online 不同，离线 CSPaper 的分数相关性必须与版本对齐——DeepSeek 版 ARD-Review 与离线 CSPaper 在 Spearman（p=.680）、Pearson（p=.252）、MAE（p=.099）上差异不显著；只有 Sonnet 4.6 版在 Spearman（p=.041）和 Pearson（p<.001）上显著超过离线 CSPaper。换用其他骨干时，Opus 4.6 的 Spearman 0.6611、Pearson 0.7176 显著高于人类 one-vs-rest（p=.0010 与 p<.001），AUROC 0.8105 追平人类评分直接算出的 0.8096；而可本地部署的 Qwen-3.6-27B（Spearman 0.5115）与 ICLR 2027 4 分制上的相关性并未稳定显著超越人类基线。

证据：e15, e18, e19, e20, e26, e32

## 主要贡献

作者主张的贡献有三项：(1) 分析现有 AI 审稿流程为何会系统性地产生 GUNI 意见，并把「防御性写作导致论文同质化」作为核心风险提出；(2) 提出 ARD-Review 分工流水线，用高召回批评 + 对抗过滤 + 检索人类历史审稿校准分数的组合，在不依赖 rebuttal 的情况下同时改善分数校准与意见有效性；(3) 构建 ARD-Bench 评测套件，在 393 篇 ICLR 2026 论文上把跨论文重叠度与经过误差校准的有效性胜率纳入常规评分相关性之外的评测维度。

证据：e2, e5, e11

## 局限与适用边界

最需要保留的边界是「与人类基线的比较口径」。表 2 把 AI 分数对全体人类评审均分预测，再拿人类单人分数去预测另一个不同目标（其他评审均分或另一人分数），作者自己指出这不完全对等；主表中人类 one-vs-rest 的 AUROC 还直接参与录用决定计算，存在循环导致偏高。改成留出一名评审预测其余人均分的严格配对实验（表 1，骨干换为 DeepSeek-V4.1-Flash-1017）后，优势只在非分层 ICLR 2026 集（395 篇，Pearson 0.417 vs 0.247，p=0.0026）成立；在本文分层测试集上 AI Pearson 0.591 反而略低于人类 0.608（p=0.691），在 ICLR 2027 4 分制集（891 篇）上也是 0.249 vs 0.266（p=0.696），均不显著。其次，85.53% 有效性胜率只在 AI 系统之间比较：人类审稿被排除，因为交给裁判的 post-rebuttal 版论文已回应过不少人类批评。再者，除 Claude Sonnet 4.6 和 Opus 4.6 外其他模型训练截止日不明，无法完全排除预训练见过 ICLR 2026 内容；作者也未对 DeepReview 校准集与 ARD-Bench 之间 2025 拒后重投的论文做内容去重（仅确认无相同 OpenReview ID）。最后，作者承认当前提示词主要针对谄媚设计，对反谄媚训练后「过严」的新 Claude/GPT 模型未必能纠偏。

证据：e17, e23, e24, e30, e31

## 成本与复现条件

作者未报告单篇审稿的美元费用或端到端运行耗时。从流程结构看，成本来自三部分：Harsh Critic 的全文长上下文阅读、Filter 的逐条对抗核查，以及校准阶段在约 13k 篇人类审稿论文库上的多轮向量或关键词检索（首轮分带检索 + 区间收窄后检索，最多 3 轮；每次检索结果都带原文和人类评分进入 Merger 上下文，token 开销不小）。评测侧还需额外调用 GLM-5.3-Flash 合并重复缺点并执行两两配对判断（并随机交换左右顺序防位置偏差）。为压低云端 API 费用，作者测试了本地可跑的 Qwen-3.6-27B 与低成本开源模型 GLM-5.3-Flash、Qwen-3.8-Flash-Next 等作为骨干。论文给出的代码地址为匿名评审仓库（anonymous.4open.science/r/ARD-Review-D725/）。

证据：e8, e29, e32

## 与研究主题的关系

归入 `agent-benchmarks` 主题下的「评测方法与有效性」（eval-validity），属于通用评价方法与 LLM 评审可靠性背景，并非科学领域 Agent 基准，也不直接验证 AI4S 任务上的规划能力。它与库内关于评分裁判偏差和数据泄漏的研究直接呼应：一方面用成对随机顺序缓解位置偏差，另一方面用「在线检索泄露录用结果」和「投稿页眉暴露录用字符串」两个具体案例展示基准有效性如何被外部信息渠道破坏。

研究关联分析；未作为论文结论。

## 原文证据

### e1 · § 摘要 · 来源页 1

> Current AI review systems tend to generate generic, unsuited, nitpicky, and invalid (GUNI) feedback, and this failure mode risks homogenizing not only reviews but, through defensive writing, the papers themselves.

### e2 · § 摘要（方法概述） · 来源页 1

> a split-role pipeline that combines a high-recall harsh critic, an adversarial merger that aggressively filters GUNI content, and a retrieval-based calibration step that anchors scores to human-reviewed reference papers.

### e3 · §2 相关工作（CSPaper 固定分数角色） · 来源页 2

> forcing low-scoring agents to justify their predetermined scores leads them to fabricate or overstate unreasonable criticisms.

### e4 · §2 相关工作（DeepReviewer-V2 注释门槛） · 来源页 2

> however, forces the model to surface trivial issues and floods authors with a wall of text noise.

### e5 · §3 ARD-Review 与公式 (1)(2) · 来源页 3

> a Harsh Critic (H), a Filter (F), and a Calibrator (K) as illustrated in Figure 1.FandK together form the merger (M). This division allows the critic to search broadly for potential issues while the merger decides which points are justified and how they should affect the score.

### e6 · §3.1 Harsh Critic（单评审同时评优缺点的原因） · 来源页 3

> triggered sycophancy downstream: later agents became reluctant to assign low scores to poor

### e7 · §3.2 Filter（过滤与降级规则） · 来源页 4

> These assignments follow a rubric that removes generic criticisms without concrete anchors in the paper, downgrades unsuited demands that exceed its scope or relevant community standards

### e8 · §3.3 Calibration Scoring（检索轮数上限） · 来源页 4

> If the evidence remains ambiguous,Kmay retrieve anchors once more, for a maximum of three rounds in total

### e9 · §4.1 Dataset（选用 ICLR 2026 防污染原因） · 来源页 5

> these materials are likely to appear in the training data of many base models, allowing memorized information to inflate apparent reviewing performance.

### e10 · §4.1 Dataset（删除录用标识字符串） · 来源页 5

> we removed the string “Published in ICLR 2026” from accepted papers because it directly reveals acceptance, a source of leakage that

### e11 · 图 2 标题行（ARD-Bench 样本量 n=393） · 来源页 5

> ARD-Bench (n = 393)

### e12 · §4.2 Validity Measurements（裁判准确率与误差区间） · 来源页 6

> Its pairwise accuracy was 85.526%, which we use to account for judge error when reporting comparisons between review systems: for an observed win ratew, we report the range[max(0, w−e),min(1, w+e)]

### e13 · §4.2 Diversity Metrics（跨论文重叠度指标） · 来源页 6

> where lower values indicate greater diversity. We deliberately avoided embedding-based similarity as in Baumann et al. (2026), as it can misleadingly raise this metric: LLM-produced text frequently exhibits shared surface-level properties such as style and vocabulary

### e14 · §4.3 Baselines（联网版 CSPaper 结果不可信） · 来源页 7

> likely because it directly accessed the data online. We confirmed this in Appendix Section F. We report the online result for transparency, but it should not be treated as valid.

### e15 · §5.1 Main Results（对人类基线的 bootstrap 检验） · 来源页 8

> is the only non-commercial method that significantly improves both correlations and MAE

### e16 · §5.2 GUNI Assessment（审稿缺点数量对比） · 来源页 8

> ARD-Review proposes around 6 weaknesses per paper, which is already more than the average of 3 in human reviews.

### e17 · §5.1 与表 1 上下文（非分层测试集留出评审比较） · 来源页 8

> On the non-stratified ICLR 2026 set, ARD-Review is significantly better than the held-out human reviewer.

### e18 · 图 5a（两两有效性胜率标注） · 来源页 9

> 77.00% 83.25% 72.92% 98.97% 88.89% 92.01% 85.53% 52.72%

### e19 · §5.3 Different Backbones 与表 3 · 来源页 10

> With Claude Opus 4.6, ARD-Review significantly exceeds the human one-vs-rest baseline in both Spearman (p=.0010) and Pearson (p<.001), and its AUROC of 0.8105 reaches the human AUROC.

### e20 · §6 Conclusion（审稿质量与重叠度结论） · 来源页 10

> its review content quality is significantly better, winning 85.53%

### e21 · 附录 B 图 7 图注（SEA 定性对比设置） · 来源页 14

> RAG scoring was disabled when producing ARD- Review because SEA is a 2024 paper.

### e22 · 附录 B（ARD-Review 对 SEA 审稿第 1 条缺点） · 来源页 17

> Table 2 does not include a fine-tuned vanilla baseline (same 10k steps, same Wikitext2 data).

### e23 · 附录 D（过纠正与目标偏差局限） · 来源页 20

> becoming overly harsh and critical, likely due to anti-sycophancy training

### e24 · 附录 G Data Leakage Clarification（训练数据截止日不透明） · 来源页 22

> training data cutoff is unknown for all models except Claude Sonnet 4.6 and Claude Opus 4.6.

### e25 · 附录 F CSPaper Data Leakage Testing（决策准确率 0.923 vs 0.859） · 来源页 21

> 0.923, well above the 0.859 achieved by the average human score at its optimal threshold of 4.8.

### e26 · 图 5b（跨论文重叠度数值：Direct Review 0.4734 至 CSPaper-Online 0.8335） · 来源页 9

> 0.473370 0.479657 0.489333 0.506392 0.508664 0.567139 0.615669 0.708187 0.833470

### e27 · 附录 B（SEA 各模型延迟实测对比） · 来源页 17

> 6.76ms vs. 4.88ms for OPT-125M; 9.43ms vs. 6.71ms for 350M; 21.57ms vs. 16.49ms for 1.3B).

### e28 · 附录 F（联网检索真实录用决定的泄漏解释） · 来源页 22

> decision leakage: with all ICLR 2026 papers and decisions publicly available, CSPaper’s internet-enabled harness may have retrieved the actual decisions and assigned matching scores.

### e29 · §3.3 Calibration Scoring（13k 校准语料来源） · 来源页 4

> from 2024–2025 ICLR submissions in the DeepReview-13k dataset so that the calibration has access to both reference scores and the assessments behind them, and there is no direct paper overlap with our dataset

### e30 · §5.1 表 1 口径说明（ICLR 2026 与 2027 4 分制） · 来源页 8

> Table 1 reports this matched comparison for ARD-Review with DeepSeek-V4.1-Flash-1017 on ICLR 2026 and on a newly added ICLR 2027 set, which uses a 4- point rating scale.

### e31 · §5.2 GUNI Assessment（有效率评估不含人类审稿的原因） · 来源页 8

> We exclude human reviews from this assessment because the post-rebuttal manuscripts given to the judge may already address many of their comments, leaving those comments no longer valid

### e32 · 表 3 标题 · 来源页 10

> Claude Opus 4.6 0.6611 (p=.0010) 0.7176 (p<.001) 0.8105

## 相关论文

- [unfair-evaluators](../unfair-evaluators/README.md)：都研究 LLM 评判者的系统性偏差：该文聚焦候选回答顺序引发的位置偏差与校准，本文在配对有效性裁判中随机交换审稿顺序防位置偏差，并处理审稿场景的谄媚与低分评分偏差。
- [fantastic-bugs](../fantastic-bugs/README.md)：互补的基准有效性证据：fantastic-bugs 审计 AI 基准中的题目与测量缺陷，本文具体揭示联网检索真实录用决定、页眉暴露录用字符串两类数据泄漏如何虚增审稿模型分数。
- [agentsuite](../agentsuite/README.md)：都强调按组件拆分和审计流水线职责而非只看端到端总分：本文把审稿拆为 Harsh Critic、Filter、Calibrator 并用消融分离过滤与校准各自的贡献。
