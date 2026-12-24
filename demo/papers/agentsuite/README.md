# AgentSuite: Toward More Reliable Agent Evaluation with a Component-Based Benchmark Auditing Pipeline

把智能体任务拆成用户、环境、真值与评测四组件，用规则过滤加分类法引导的 LLM 判定自动诊断并清洗基准缺陷，再量化缺陷对模型排名的影响。

- 作者：Hyewon Suh, Binfei Ji, Seojune Lee, Rishi Khare, Basit Khan, Hyunjun Kim, Tianyi Zhang, Venkat Krishna Srinivasan, Peter Belcak, Shizhe Diao, Pavlo Molchanov, Yingyan (Celine) Lin, Zhen Dong
- 年份：2026 · 类型：framework
- 主题：AI4S Agent 评测
- [原文](paper.pdf) · 收录：2026-12-24 · 更新：2026-12-24

- 子类：评测方法与有效性

归类依据（知识库分析）：针对多组件智能体基准的有效性审计与清洗，提出组件级问题分类、自动检测流水线及统一运行平台，属于 AI4S Agent 评测下的评测方法与有效性；其对象是基准自身效度而非单一模型的过程轨迹评分。

## 研究问题

智能体基准把用户指令、环境、工具、真值轨迹和评测协议耦合在一起，隐藏的效度缺陷会把模型错误与基准瑕疵混为一谈，使排行榜比较失真。作者分析 BFCL V3、ACEBench、DrafterBench、τ-Bench、τ²-Bench 与 CFB 六个常用基准，共 5,086 个任务，发现每类组件都会产生问题；以 τ-Bench 为例，用户 21.0%、环境 30.6%、评测 22.6%、真值 25.8%，并不集中在单一环节。

证据：e4, e5, e6, e7

## 原有做法与缺口

传统基准的静态核查、人工审查或领域特定启发式难以迁移到多轮、有状态的智能体任务：人工检查无法规模化，已有自动方法又不是为捕捉跨组件的语义和上下文错误设计的。设计层面的核查清单（如 ABC checklist）仍依赖专家人工审计；而 τ-bench 的人工修订虽有效，却需要大量专家投入。

证据：e5, e6

## 核心方法

作者先用自下而上的标注建立组件级问题分类法：5 名研究者对抽样任务与轨迹逐批标注、合并重叠与拆分歧义，直到类别稳定。再把每个基准映射为标准化任务 T=⟨U,E,G,V⟩（用户、环境、真值、评测系统），这一步是唯一依赖具体基准格式的环节。COBA 分两段运行：第一段用规则检测器 H(T) 剔除模式违规和角色混淆等确定性错误；第二段用分类法引导的 LLM 判定器 J，在完整任务上下文和固定问题本体下推理语义与上下文缺陷，输出是否有错、类别与定位理由 ϕ(T)→(y,c,r)。可选的对抗反驳阶段让第二个智能体 A 按三条裁决原则（允许的变通方案、语义等价、参数可推导性）复核被标记任务，以降误报。默认判定器为 Gemini-2.5-Pro-Thinking，提示词模板也公开在附录。

证据：e8, e9, e11

## 一个具体例子

以 τ-Bench 的一个具体缺陷为例：用户模拟器的回复出现角色混淆，说出“No worries! I can look up your reservation using your user ID.”这类本该由助手发出的确认，破坏对话流程；同类问题在 τ²-Bench 表现为“Your reservation has been canceled.”。在 CFB 中，环境把 “Melbourne” 解析到佛罗里达而非澳大利亚，导致即使查询正确也拿不到有用结果；真值里还出现用户在纽约叫车、真值却检索洛杉矶的跨组件矛盾。COBA 把样本映到四组件后，按对应类别的规则或 LLM 检查定位根因并给出理由，再据此过滤或指导修复。

证据：e9, e7

## 输入与产出

输入是基准的原生任务文件，经轻量数据加载映射为统一的用户指令、工具模式与初始状态、参考动作观察轨迹、成功判据四元组，以及组件级问题分类法与判定提示词。输出是逐任务的二元缺陷标签、问题类别、自然语言定位理由，以及过滤后的洁净基准和可供人工修复的推理轨迹；作者同时发布统一运行平台 AgentSuite（含 COBA 与审计后基准变体）。评测以专家标注为参照，报告精确率、召回率、F1 与事后复核准确率。

证据：e8, e12

## 关键结果与实验条件

在均衡子集（每基准 10%、至少 30 题，正负例各半）上，5 名有 LLM/智能体研究经验的标注者独立判定的两两 Cohen's κ 为 0.824；LLM 判定阶段与专家的 F1 在 ACEBench 0.874、BFCL V3 0.831、CFB 0.791、τ-Bench 0.796、τ²-Bench 0.828 之间，六个基准平均 27% 的任务受影响，事后全量复核准确率 72.1%–92.0%（DrafterBench 的问题由重复任务与系统提示词错误构成，仅靠确定性规则过滤，不参与 LLM 对齐评估）。与 τ²-Bench 人工核查对比，COBA 在 Airline 与 Retail 找回 15 个客观问题中的 11 个，另发现 14 个未被报告且经确认的客观问题，还识别出 Telecom 的角色混淆与 Airline/Retail 的“什么都不做”评测漏洞。迁移到未见过的 BFCL V4 与 NexusBench 时无需改动检测逻辑，F1 分别为 0.842 与 0.811，分别确认 11/255 与 141/1118 个问题。消融显示分类法提示词在 114 例（ACEBench）与 202 例（CFB）分歧中胜率 72.8% 与 73.3%，通用批评提示词标记数量是它的 1.7 倍；对抗反驳将精确率从 0.865 提到 0.918、0.878 提到 0.910，但召回略降；换用 Claude-4-Opus-Thinking 或 DeepSeek-V3.1-Thinking 时对齐趋势一致。在 ACEBench 上，不同缺陷对分数的作用方向相反：虚高类任务平均分 1.000、无解类 0.035、压低类 0.555、噪声类 0.666，而清洗后基准为 0.780；过滤后 30 个模型中有 18 个排名变化，Kendall's τ=0.871（随机删等量任务为 0.960，95% CI [0.935, 0.981]），两两逆序率 5.75% 对 1.50%。

证据：e1, e2, e10, e12, e13, e14, e15, e16, e17

## 主要贡献

作者主张三项贡献：提出面向智能体基准的组件级问题分类法；构建结合确定性规则、分类法引导 LLM 判定与可选对抗反驳的 COBA 自动审计流水线，在六个基准上与专家高度一致并可迁移到新基准；给出缺陷普遍性与下游影响的实证分析，并发布包含审计模块、清洗与修复后基准的 AgentSuite 平台。

证据：e1, e2, e14

## 局限与适用边界

分类法来自当前基准的抽样标注，并不穷尽，未来基准可能出现新失效模式。语义与上下文缺陷依赖 LLM 判定器，可能继承其偏差：误报主要来自部分可观测下的过严推理，漏报以格式错误的工具调用等低层规范违规为主（占漏报 46.8%）。清洗与修复产物只代表 COBA 检出并经人工核验或修正的部分，不保证剩余任务全部无误。ACEBench 排名对比因算力限制每个模型只跑一次，作者用 100 次随机删除基线对照以排除随机波动。论文未给出 COBA 全流程的推理费用与人工核验人时。

证据：e18, e17

## 成本与复现条件

规则过滤成本低；主要开销在 LLM 判定、可选反驳阶段，以及全量标记任务的事后人工复核与基于理由轨迹的手动修复。分类法构建阶段投入 5 名标注者、抽样覆盖六个基准 21%–29% 的任务；均衡子集验证每基准取 10%（至少 30 题）。论文报告了单基准约 1–2 千题量级的运行实例，但未披露统一的 token 成本、API 价格或修复所需人时。

证据：e5, e6, e12

## 与研究主题的关系

与 ReRead 的 AI4S Agent 评测主题中“评测方法与有效性”直接相关：它把基准效度拆成可定位的组件级问题，并提供可复用的自动审计与清洗流程，对构建可信的智能体评测很有参考价值。知识库分析：本文与响应模式统计类方法（如 fantastic-bugs）互补——前者检视任务组件间的一致性，后者从模型作答矩阵反推异常题目；两者都强调发布后的持续修订，而非一次性上线。

研究关联分析；未作为论文结论。

## 原文证据

### e1 · §1 Introduction · 来源页 2

> achieving F1 scores between 0.791 and 0.874.

### e2 · §1 Introduction · 来源页 2

> Applying the COBA pipeline reveals that benchmark issues are widespread, affecting on average 27% of tasks.

### e3 · §1 Introduction · 来源页 2

> altering 60% of the model rankings in ACEBench

### e4 · §2.1 Overview of Agent Benchmarks · 来源页 2

> We analyze six widely used LLM-agent benchmarks that span diverse settings and evaluation styles:BFCL V3

### e5 · §2.2 Component-Aligned Issue Taxonomy · 来源页 2

> The taxonomy is derived through a bottom-up annotation process.

### e6 · §2.2 Component-Aligned Issue Taxonomy · 来源页 2

> covering 21–29% of tasks across the six benchmarks, which together contain 5,086 tasks.

### e7 · §2.2 Discussion · 来源页 3

> in τ-Bench (see Table 1), the shares are: User - 21.0%, Environment - 30.6%, Evaluation - 22.6%, and Ground Truth - 25.8%.

### e8 · §3.1 Standardized Task Representation · 来源页 4

> For each benchmark, we implement a lightweight mapping: a simple data-loading step that extracts native benchmark fields, such as instructions, tool schemas, ground truths, and evaluation rules, into T .

### e9 · §3.4 Adversarial Rebuttal · 来源页 5

> A secondary agent A reviews tasks flagged as flawed and evaluates whether the judgment should be overturned under a small set of adjudication principles

### e10 · §4.1 Human Annotation · 来源页 5

> We observe strong inter-annotator agreement before adjudication, with an average pairwise Cohen’s κ of 0.824.

### e11 · §4.1 Implementation details · 来源页 5

> suggesting that the pipeline’s effectiveness is not specific to a single LLM judge.

### e12 · Table 3 · 来源页 6

> ACEBench 0.865 0.882 0.874 84.0% 11.8% (121/1023)

### e13 · §4.2.2 Comparison with τ 2-Bench · 来源页 6

> On the Airline and Retail domains ofτ 2-Bench, our pipeline recovers 11 out of the 15 objective issues identified through manual verification.

### e14 · §4.3 Generalization · 来源页 7

> The pipeline achieves F1 scores of 0.842 on BFCL V4 and 0.811 on NexusBench

### e15 · §4.4 Ablation · 来源页 7

> achieves win rates of 72.8% on ACEBench and 73.3% on CFB.

### e16 · §4.6 Impact on model performance · 来源页 8

> Inflation-prone tasks yield the highest apparent performance (1.000)

### e17 · §4.6 Impact on leaderboard rankings · 来源页 8

> the cleaned benchmark has Kendall’s τ= 0.871 versus 0.960 under random removal (95% CI: [0.935, 0.981]), and a pairwise flip rate of 5.75% versus 1.50%

### e18 · §5 Limitations · 来源页 9

> Second, COBA relies on LLM judges for semantic and contextual flaws and can inherit judge-specific biases

### e19 · References · 来源页 10

> Fantastic bugs and where to

## 相关论文

- [fantastic-bugs](../fantastic-bugs/README.md)：AgentSuite 在参考文献中引用该文，两者同为基准效度审计与修订框架；差异在于本文用四组件拆解与规则/LLM 混合检测智能体任务，而 Fantastic Bugs 用作答模式与测量学信号筛查静态题目。
