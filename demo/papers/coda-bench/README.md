# CODA-BENCH: Can Code Agents Handle Data-Intensive Tasks?

用 Kaggle 数据集共现社区构造平均 980 个文件的 Linux 沙箱，并从真实 notebook 的数值答案反推可验证任务，以发现准确率 DA 与执行准确率 EA 联合测量代码 Agent 的数据发现与代码执行能力。

- 作者：Yuxin Zhang, Ju Fan, Meihao Fan, Shaolei Zhang, Xiaoyong Du
- 年份：2026 · 类型：benchmark
- 主题：AI4S Agent 评测
- [原文](https://arxiv.org/pdf/2606.15300v1) · 收录：2026-12-25 · 更新：2026-12-25

- 子类：评测方法与有效性 / 过程评价与失败诊断

归类依据（知识库分析）：提出并评测面向数据密集型环境的代码 Agent 基准，核心是任务效度与能力分解（数据发现与代码执行），并含失败归因与交互效率分析，因此归入评测方法与有效性及过程评价与失败诊断；任务来自 Kaggle 通用数据分析而非具体科学领域，不归科学领域基准。

## 研究问题

代码 Agent 在实际工作中要先在一大堆文件里找到真正相关的数据，再写代码分析；但现有基准把这两件事拆开测。以 SWE-Bench、Terminal-Bench 为代表的 code-centric 基准默认任务所需数据已经在环境里备好，只考代码正确性或仓库维护；DS-1000、DA-Code、DABstep 等 data-centric 基准虽然考数据处理，却只把一两个明确文件直接交给 Agent，既没有大规模文件系统的干扰，也不要求在终端里自己找数据。作者据此提出核心问题：当前最强的代码 Agent 能否同时具备 Code Intelligence（写出语法正确、逻辑可靠的代码）和 Data Intelligence（在复杂数据环境里定位并利用正确的数据源），完成数据密集型任务？

证据：e1, e2, e3, e4, e6

## 原有做法与缺口

旧评测路径的缺口在于「数据从不缺席」。被显式给出的目标文件让模型不必面对同主题、同格式的近义干扰文件，因此排行榜分数无法反映真实部署里最费劲的一步。要补上这一步也不能靠随便塞随机文件：随机生成的文件凭表面特征就能与目标数据区分开，测不出真正的检索难度；而人工为每道题整理几百个语义相关文件又不可扩展。同时，早期数据科学基准多数只需生成一小段代码，很少要求 Agent 在真实 shell 环境里自主探索、跨多个文件整合信息。

证据：e4, e6, e7, e9

## 核心方法

作者以 Kaggle 生态（646,615 个公开数据集及人类编写的 notebook）为素材，用三步构建 CODA-BENCH。

1. **数据密集型环境**：从 notebook 共同引用的数据集建立加权共现图，按共现次数计边权，再用 Leiden 算法（分辨率 γ=1.0）分成语义连贯的社区。每道题的目标数据 $D^*\subset C_k$ 来自某社区，同社区其余数据集 $C_k\setminus D^*$ 作为「分布内干扰项」，与目标数据主题和结构相近却与题目无关。每个环境平均含 980 个数据实例，格式覆盖 CSV、JSON、Parquet、PDF 和图片，总大小 20.3 MB 至 45.4 GB。

2. **基于解答反推任务（solution-based back-construction）**：把 notebook 输出的精确数值（统计量、排名、相关性、聚合结果）当作 solution anchor，用静态数据流分析回溯计算该锚点所需的最小输入文件集和变换序列，再重跑该路径，确认结果与锚点在 ε=10⁻⁶ 容差内一致；随后让 LLM 根据输出和求解路径生成不泄露解法的问题，并由人工筛掉歧义题。

3. **对抗演化与验证**：把任务难度控制建模成生成器与判别器的博弈，生成器负责加难或修复，判别器是由四个 LLM（GPT-5.2、Claude-Sonnet-4.5、Gemini-3.0-Flash-Preview、Kimi-K2）中随机抽 3 个组成的求解集成，每轮算求解率。求解率高于阈值 τ=0.667 就删掉显式线索加难；求解率为 0 则诊断是题目缺陷（信息缺失、歧义、数据集不唯一）还是真难；落在中间区间则交人工确认可解性后收录，最多 5 轮。最终人工审阅还因过度泛化拒绝 12% 的演化题。

证据：e8, e10, e11, e12, e13, e14, e15, e40, e41, e47

## 一个具体例子

附录 D 给出一个完整任务：在 community_0 的 154 个数据集、共 441 个文件中，问题是「有多少行表示取消订单，占全部行的百分比是多少？」。目标文件是 `onlineretail/source/OnlineRetail.csv`（45.6 MB、541,909 行、8 列，信噪比 0.002），Agent 需要从 154 个数据集中定位它，用 `latin-1` 编码读取，按 `Quantity < 0` 识别取消记录，计数并保留两位小数，最终答案 `10624; 1.96%`。附录 F 的失败案例则更说明问题：一道询问 2021 年 5 月至 2023 年 6 月含生成式 AI 关键词的竞赛数的题（正确答案 10），GPT-5.5 被「competitions」字面误导，选了只覆盖到 2022 年 9 月的 `kaggles-all-completed-competition-dataset`，代码逻辑正确却只数出 2，因为它没选覆盖完整的 `meta_kaggle`。

证据：e42, e43, e36

## 输入与产出

输入是每题一份自然语言分析问题和一个隔离的 Linux 文件系统（$F=F_{target}\cup F_{distractor}$），Agent 从根目录出发，只知道题目，不知道文件路径、文件名或数据 schema，需要在沙箱里自行探索、写代码并把答案写入 `result.txt`。评测输出两个指标：**Discovery Accuracy（DA）** 衡量数据智能，只有当 Agent 实际访问的文件集合与目标文件集合完全相等时才计正确；**Execution Accuracy（EA）** 衡量端到端的代码智能，对输出做四舍五入、去空白和大小写统一后与标准答案比对。沙箱基于 Docker，固定 Python 3.11、pandas/numpy/matplotlib/scikit-learn、4GB 内存、2 核 CPU、每题 600 秒超时，数据目录只读以防改数据作弊；商业 CLI 用默认配置，开源框架 OpenHands v1.7 与 mini-swe-agent v2.0.0 用 temperature=0。

证据：e18, e19, e20, e21, e23, e44, e45, e46

## 关键结果与实验条件

全流程从 323 个社区筛出 31 个、829 个数据集、30,624 个 notebook，提取 1,395 个候选锚点并生成同量问题，经对抗演化后 1,153 题进入人工核验，最终收录 **1,009 题**（生成到收录通过率 72.3%），另设 **CODA-HARD** 119 题（需跨至少 2 个目标文件且参考解答超过 30 行有效代码；平均文件数 1421.7 vs 全量 980.8，平均关键文件 2.4 vs 1.3）。DA 与 EA 越高越好，单位是百分点。表 4 关键结果如下（花费为每题平均美元，Claude Code 用内置计费，其余按 OpenRouter 估算）：

| 系统 | 底座 | DA (%) | EA (%) | CODA-HARD EA (%) | 平均轮次 | $/题 |
|---|---|---|---|---|---|---|
| Mini-SWE-agent | GPT-5.5 | 83.0 | **61.1** | **49.6** | 32.5 | ~0.39 |
| OpenHands | GPT-5.5 | 82.1 | 59.7 | 44.5 | 18.1 | ~0.65 |
| Codex CLI | GPT-5.5 (xhigh) | 75.0 | 60.5 | 42.9 | 6.8 | ~1.42 |
| Codex CLI | GPT-5.5 | 74.9 | 60.3 | 47.9 | 6.8 | ~1.39 |
| Claude Code | Sonnet-4.6 | 77.9 | 53.8 | 42.9 | 14.7 | 0.11 |
| Claude Code | Opus-4.7 | 77.3 | 51.9 | 45.4 | 16.1 | 0.22 |
| OpenHands | DeepSeek-V4-Pro | 75.9 | 49.0 | 36.1 | 35.8 | ~0.15 |
| OpenHands | Kimi-K2.6 | 71.5 | 43.8 | 37.0 | 39.4 | ~0.41 |

**怎么读这些数字**：最强的 Mini-SWE-agent（GPT-5.5）EA 也只有 61.1%，说明近四成任务端到端失败；DA 最高 83.0% 意味着即使最强 Agent 仍有约 17% 的任务连正确文件都没找到。在 CODA-HARD 上所有系统明显下滑，最高仅 49.6%。给 Oracle（直接告知正确文件路径）的消融最能说明瓶颈所在：Claude Code（Sonnet-4.6）在 CODA-HARD 上从 45.4% 升到 73.1%（+27.7 个百分点），OpenHands（GPT-5.5）从 44.5% 升到 68.9%（+24.4 个百分点），但即便知道路径，平均准确率也只有 71.0%，剩下 29% 失败来自跨异构 schema 整合、领域语义歧义与多步推理。环境特征与 GPT-5.5 表现的相关性显示：信噪比越高越好（ρ=0.466, p<0.01），数据量越大越差（ρ=−0.461, p<0.01，超过 8GB 的社区准确率接近 0），文件数量本身的相关性不显著（ρ=−0.271, p=0.148）——真正难的是语义相近的干扰，而非纯粹文件多。成本上 Claude Code（Sonnet-4.6）以 0.11 美元/题、81,714 token 拿到 53.8% EA，明显比 Codex CLI（1.39 美元/题、380,558 token、60.3% EA）更省。

证据：e5, e16, e17, e22, e24, e25, e26, e27, e28, e29, e30, e31, e32, e34, e35

## 主要贡献

作者主张三项贡献：(1) 第一个在数据密集型环境中联合评测代码智能与数据智能的基准，以社区级（平均 980 个文件）分布内干扰模拟真实数据规模与噪声；(2) 一套可复现、可扩展的构建流程——共现图社区划分、基于 notebook 数值锚点的反推构造、以及用多模型求解率控制难度的对抗演化与人工核验；(3) 发布 DA/EA 双指标、CODA-HARD 子集与 200 例失败归因，量化数据发现与代码生成各自对失败的贡献。

证据：e5, e8, e12, e15, e37

## 局限与适用边界

结果有几个明确边界。第一，错误归因随模型能力位移：人工分析 200 个失败案例发现，GPT-5.5 的最大失败源是代码生成（44.0%）而非数据发现（33.0%），较弱的 Kimi-K2.6 则以数据发现为主（40.7%，代码生成 34.7%），并伴随更高执行错误（12.6% vs 6.5%）；数据选错后下游再怎么调代码也救不回来，但强模型的主要瓶颈已经转向分析与编程。第二，交互轮次不能直接补能力：同一 OpenHands 框架下 DeepSeek-V4-Pro 需要 35.8 轮才拿到 49.0% EA，Opus-4.7 只需 24.4 轮就得 49.3%；Kimi-K2.6 用 39.4 轮反而只有 43.8%。第三，基准本身存在领域偏差与污染风险：Kaggle 偏重探索性数据分析和预测建模，数据集整理得比真实企业仓库更干净，且都是单用户 notebook 工作流，不代表 ETL 管道或实时分析；Kaggle 数据公开，模型可能见过 schema 或常见模式，作者计划定期发布晚于模型训练截止日的新版本并引入私有领域数据。第四，论文未报告多次运行的方差或置信区间，成本数据也混用内置计费与 OpenRouter 估算。

证据：e36, e38, e39, e35, e48, e49

## 成本与复现条件

构建侧需要解析 30,624 个 Kaggle notebook、运行共现图与 Leiden 社区划分，并对 1,395 个锚点做静态数据流追踪和重跑验证；对抗演化每轮随机抽 3 个 LLM 做判别器（最多 5 轮），再加人工核验（1,153 题进入，1,009 题通过，且 12% 的演化题因过度泛化被人工拒绝）。评测侧每题消耗约 8 万至 39 万 token、单题 0.11–1.42 美元，且每题有 600 秒超时与 4GB 内存限制。论文未披露人工标注总工时，也未报告构建完整基准的 API 总费用。

证据：e16, e17, e26, e27, e41, e44

## 与研究主题的关系

与「Agent 基准的任务、环境、成功条件与评分指标是否可靠」和「过程评价与失败诊断」两个研究问题直接相关：CODA-BENCH 把「工具与代码能力」之外长期被省略的数据发现环节显式量化为 DA，并用 Oracle 消融与 200 例失败归因拆出数据发现、代码生成、任务理解与执行错误各自的占比。与库内基准审计、数据科学 Agent 评测工作构成互补证据（知识库分析）：前者多在数据已给定的前提下审计题目或比较模型，本文则把大量同主题干扰文件本身作为评测变量。

研究关联分析；未作为论文结论。

## 原文证据

### e1 · 1. Introduction · 来源页 2

> Evaluation of state-of-the-art agents (Codex CLI, Claude Code, and Openhands) reveals clear limitations: even top-performing models achieve only 61.1% execution accuracy on CODA-BENCHand 49.6% on CODA-HARD, a more challenging subset.

### e2 · 1. Introduction · 来源页 1

> identify relevant files from hundreds of candidates, and perform appropriate operations without requiring users to specify targets

### e3 · 1. Introduction · 来源页 1

> A critical question thus arises:Do current state-of-the-art code agents integrate both code and data intelligence to handle data-intensive tasks ?

### e4 · 1. Introduction · 来源页 2

> Conversely, data-centric benchmarks assess whether agents can process given data through code, but rely on standalone Python scripts and overlook the need to discover and ac

### e5 · 1. Introduction · 来源页 2

> CODA-BENCHcomprises 1,009 tasks spanning 31 data communities, with evaluation environments averaging 980 files each.

### e6 · 1. Introduction · 来源页 2

> An agent unable to navigate complex data environments renders even advanced coding capabilities ineffective.

### e7 · 1. Introduction · 来源页 2

> Constructing such a realistic benchmark is non-trivial, as randomly generated files are trivially distinguishable from target data, whereas manually curating hundreds of related files is unscalable.

### e8 · 1. Introduction · 来源页 2

> We construct semantically coherent environments using dataset co-occurrence graphs, extract tasks with closed-form answers from real Kaggle notebooks, and verify quality through adversarial evaluation.

### e9 · 3.1 Data-Intensive Environment Construction · 来源页 3

> A naive strategy of filling environments with randomly generated files fails to reflect real-world difficulty, as such files are easily distinguished from target data based on superficial features.

### e10 · 3.1 Data-Intensive Environment Construction · 来源页 4

> The data in Ck \ D∗ serve as in-distribution distractors sharing topical similarity with the target data.

### e11 · 3.1 Data-Intensive Environment Construction · 来源页 4

> Finally, each environment contains 980 data instances in multiple formats, including CSV , JSON, Parquet, images, and PDFs, with total sizes ranging from 20.3 MB to 45.4 GB.

### e12 · 3.2 Solution-Based Task Construction · 来源页 4

> We refer to the precise numerical results produced in Kaggle notebook solutions as solution anchors, which include statis

### e13 · 3.2 Solution-Based Task Construction · 来源页 4

> Such anchors are deterministically reproducible and verifiable given the same data and computational procedures, and they reflect authentic questions that practitioners genuinely care about.

### e14 · 3.2 Solution-Based Task Construction · 来源页 4

> For an anchor a produced in cell ct, we identify the minimal set of input files Da ⊆ Dn and the sequence of transformations Ta =⟨τ 1, τ2, .

### e15 · 3.3 Adversarial Task Evolution · 来源页 4

> We aim to evolve tasks toward maximal difficulty while preserving solvability.

### e16 · 3.4 Pipeline Statistics · 来源页 5

> Starting from 323 dataset communities in the Kaggle co-occurrence graph, the pipeline progres

### e17 · 3.4 Pipeline Statistics · 来源页 5

> The overall pass rate of 72.3% (from question generation to final benchmark) demonstrates effective quality control while maintaining reasonable data efficiency.

### e18 · 4.1 Task Definition · 来源页 5

> The agent starts at the root directory and receives only a natural

### e19 · 4.1 Task Definition · 来源页 5

> It must complete the task without prior information about file locations, filenames, or data schemas, requiring autonomous exploration and discovery of relevant data.

### e20 · 4.2 Evaluation Metrics · 来源页 5

> Discovery Accuracy (DA)measures data intelligence, i.e., the ability to locate relevant data sources within com

### e21 · 4.2 Evaluation Metrics · 来源页 5

> Execution Accuracy (EA)measures code intelligence, i.e., the ability to write correct programs that derive accurate answers.

### e22 · 4.3 Benchmark Statistics · 来源页 6

> Second,Code Complexity requires that the reference solution exceeds 30 effective lines of code.

### e23 · 5.1 Experimental Setup · 来源页 6

> All experiments are conducted in isolated sandbox environments with identical computational resources.

### e24 · 5.2 Main Results · 来源页 7

> Among the evaluated systems, Mini-SWE-Agent with GPT-5.5 achieves the highest execution accuracy at 61.1%, followed closely by OpenHands with GPT-5.5 at 59.7%.

### e25 · 5.2 Main Results · 来源页 7

> GPT-family models benefits from the Mini- SWE-agent with a 0.8% point improvement in EA over its native CLI, while Claude-family performs better within its native environment (51.9% vs 49.3% in EA).

### e26 · 5.4 Cost-Performance Analysis · 来源页 7

> For Native CLI Tools, Claude Code demonstrates the most favorable cost-performance ratio, achieving 53.8% EA at $0.11 per task with Sonnet-4.6, representing a significant cost reduction compared to other alternatives.

### e27 · 5.4 Cost-Performance Analysis · 来源页 7

> Codex CLI with GPT-5.5 achieves strong performance (60.3% EA) but at significantly higher cost ($1.39 per task).

### e28 · 6.1 Challenges Arising from Intensive Data · 来源页 8

> Claude Code (Sonnet-4.6) im- proves from 45.4% to 73.1% with oracle data, a gain of 27.7 points, while OpenHands (GPT-5.5) improves from 44.5% to 68.9%, a gain of 24.4 points.

### e29 · 6.1 Challenges Arising from Intensive Data · 来源页 8

> Critically, even with oracle context, agents achieve only 71.0% average accuracy.

### e30 · Figure 4 · 来源页 8

> (b) Signal-to-noise ratio: ρ= 0.466 , p <0.01 , demonstrating community-based construction creates semantically challenging distractors.

### e31 · Figure 4 · 来源页 8

> (c) Data volume:ρ=−0.461,p <0.01, indicating I/O bottlenecks at scale.

### e32 · 6.2 Impact of Data-Intensive Environments · 来源页 8

> More notably, signal-to-noise ratio emerges as a strong predictor of difficulty.

### e34 · 6.2 Impact of Data-Intensive Environments · 来源页 8

> Several communities with volumes above 8GB drop to near-zero accuracy.

### e35 · 6.3 Analysis of Interaction Behavior · 来源页 9

> For GPT-5.5, Codex CLI achieves 60.3% EA in 6.8 rounds on average, compared with 61.1% EA in 32.5 rounds for Mini-SWE-agent and 59.7% EA in 18.1 rounds for OpenHands.

### e36 · 6.3 Analysis of Interaction Behavior · 来源页 9

> Once an agent discovers incorrect data files during exploration,

### e37 · 6.4 Error Attribution · 来源页 9

> Error Attribution To understand where agents fail, we manually analyzed 200 randomly sampled failure cases and categorized them into four error types based on the stage at which failure occurred: data discovery errors, task understanding errors, code generation errors, and execution errors.

### e38 · 6.4 Error Attribution · 来源页 9

> For GPT- 5.5, code generation is the largest source of failure (44.0%), followed by data discovery (33.0%).

### e39 · 6.4 Error Attribution · 来源页 9

> For Kimi-K2.6, data discovery becomes the dominant failure type (40.7%),

### e40 · C. Example of Benchmark Construction · 来源页 21

> At each iteration, we randomly sample 3 models as discriminators to solve the task, while the remaining model serves as the generator to propose evolution strategies.

### e41 · C. Quality Control through Human Verification · 来源页 25

> Additionally, human reviewers rejected 12% of evolved tasks due to over-generalization, ensuring that increased difficulty stems from analytical complexity rather than specification flaws.

### e42 · D. Tasks Illustration · 来源页 26

> Environment Question How many rows represent cancellations and what percentage of all rows does this represent?

### e43 · D. Tasks Illustration · 来源页 26

> Ground Truth Answer 10624; 1.96%

### e44 · E.1 Evaluation Environment · 来源页 27

> Resource Constraints.We impose practical resource limits, 4GB memory, 2 CPU cores, and a 600-second timeout per task, to simulate real-world computational constraints and prevent runaway executions.

### e45 · E.1 Evaluation Environment · 来源页 27

> Crucially, data directories are mounted as read-only to enforce non-destructive analysis and prevent agents from circumventing task requirements through data modification.

### e46 · E.2 Agent Configurations · 来源页 27

> Native CLI Tools.We benchmark two state-of-the-art commercial CLI tools under their default configurations: Claude Code (v2.1.150), and Codex CLI (v2.3.1).

### e47 · G. Prompts · 来源页 31

> Prompt 1: Solution Anchor Identification Identify Solution Anchors from Notebooks Role:Expert data analyst identifying solution anchors with precise numerical values.

### e48 · H. Limitations and Future Directions · 来源页 37

> First, Kaggle tasks emphasize exploratory data analysis and predictive modeling, which may not fully represent other data-intensive domains such as ETL pipelines or real-time analytics.

### e49 · H. Limitations and Future Directions · 来源页 37

> Contamination Risk.Kaggle datasets are publicly available and may appear in model training corpora.

## 相关论文

- [agentsuite](../agentsuite/README.md)：都关心 Agent 评测的效度与可定位诊断：AgentSuite 在任务生成后按用户/环境/真值/评测四组件审计既有基准，CODA-BENCH 则在构造阶段用共现社区、锚点重跑和对抗演化预防无效任务，并同样给出失败归因。
- [dsgym](../dsgym/README.md)：同属数据科学 Agent 评测：DSGym 以统一容器执行环境评测并过滤不读数据也能答对的任务，CODA-BENCH 进一步把「从约 980 个同主题干扰文件中自主发现目标数据」单列为 DA 指标，并通过 Oracle 消融量化其难度。
- [fantastic-bugs](../fantastic-bugs/README.md)：互补的基准质量控制证据：Fantastic Bugs 从测量学信号出发事后审计并修订已有基准缺陷，CODA-BENCH 用多模型求解率与人工核验在构造期控制任务歧义与唯一性，两者都强调基准需要持续验证而非一次性发布。
