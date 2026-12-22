# CauSciBench: Can LLMs Automate Causal Inference in Real-World Scientific Research?

收集 367 个源自真实发表论文、教材习题和合成场景的因果推断研究问题，在不提示估计方法与变量的前提下，评测 LLM 从识别处理/结果/控制变量、选择因果方法、编写可执行代码到计算效应与统计解释的全流程能力。

- 作者：Sawal Acharya, Terry Jingchen Zhang, Andrew Kim, Rahul Babu Shrestha, Xianlin Sun, Pepijn Cobben, Maximilian Mordig, Jacob Tae Emmerson, Anahita Haghighat, Furkan Danisman, Yuen Chen, Clijo Jose, Andrei Ioan Muresanu, Justin Cui, Jiarui Liu, Yahang Qi, Punya Syon Pandey, Yinya Huang, Bernhard Schölkopf, Zhijing Jin
- 年份：2026 · 类型：benchmark
- 主题：AI4S Agent 评测
- [原文](https://raw.githubusercontent.com/mlresearch/v306/main/assets/acharya26a/acharya26a.pdf) · 收录：2026-11-16 · 更新：2026-12-21

- 子类：科学领域基准 / 过程评价与失败诊断 / 评测方法与有效性

归类依据（知识库分析）：属于 AI4S Agent 评测主题：任务直接来自经济学、医疗健康、政治行为与犯罪学等真实科学研究的公开发表数据（科学领域基准）；评测把方法选择 F1、变量重合度、代码可执行率与最终效应准确率拆开归因（过程评价与失败诊断）；并通过叙事与变量名扰动检验数据污染及 pass@3 随机性边界（评测方法与有效性）。

## 研究问题

给出真实科研数据集、字段收集说明和一条自然语言研究问题（例如“课后辅导能否提高学业成绩”），大模型能否像经验研究者那样自行完成全流程因果推断——判断哪个变量是处理（treatment）、哪个是结果（outcome）、需要控制哪些混杂因素，选择合适的计量因果识别方法，写出可运行代码算出效应量、标准误并给出统计解释？

证据：e1, e3

## 原有做法与缺口

已有评测只覆盖流程的局部环节，缺少真实科研语境下的全链路检验：因果发现类基准主要学习图结构而非估算效应；RealCause 和 QRData 等估计类基准预设了统计模型或变量，直接跳过了最依赖领域识别假设的方法选择与控制变量筛选；而 Jobs、IHDP 等经典表格或开放社会科学问答（如 DiscoveryBench、BLADE）缺少针对非实验观察数据的因果识别约束与混杂偏误诊断。

证据：e2, e3

## 核心方法

作者从三类来源构建了共 367 个因果推断测试题（覆盖 8 类方法：OLS 含对照组与均值差占 30.6%、双重差分 DiD 占 18.0%、工具变量 IV 占 16.9%、断点回归 RDD 占 12.0%、倾向得分匹配或逆概率加权 PS 占 11.9%、前门调整 FD 占 4.0% 及 GLM）：（1）来自 100 个公开发表论文数据集（涵盖选举行为 18.3%、医疗健康 18.3%、应用经济学 13.4% 等社会科学与医药卫生领域），题干剔除原论文标题、所选方法与原结论；（2）改写自 QRData 的教材与经典题（QRData-CI），删去题干中显式提示的估计量与方法名称；（3）已知真实因果效应 $\tau \in (1, 10)$ 的合成数据场景。

评测时将数据集路径、`df.describe()` 摘要、前若干行样本、列类型与去除了方法线索的问题文本喂给模型，对比 Direct Prompting、Chain-of-Thought（CoT）、Program of Thought（PoT）与 ReAct 四种策略；生成代码在 Docker 容器内运行，仅允许 `DoWhy`、`linearmodels`、`rdd`、`statsmodels`、`scikit-learn` 等标准库，报错后最多允许 2 次代码修复重试。评分从三层展开：**方法正确率（MC）** 按方法类别算宏平均 F1；**效应准确率（EA）** 统计预测效应落在参考值 ±5% 误差内的比例；**变量选择准确率（VSA）** 分别核算处理、结果与控制变量集合重合度（TVSA/OVSA/CVSA）。

证据：e3, e4, e5, e6

## 一个具体例子

以图 3 中取材自 Card (1993) 的真实经济学实例（`card_geographic.csv`）为例：输入包含 1976 年美国全国青年纵向调查（NLSYM）数据集及 8 个字段定义（`lwage` 对数工资、`educ` 受教育年限、`exper` 工作经验、`nearc4` 所在县是否有四年制大学等），自然语言问题仅为“教育对收入的效应是什么？”。题目只提供数据上下文，不透露原论文或方法。模型需自主识别 `educ` 为处理变量、`lwage` 为结果变量，判断仅控制可观测人口特征的 OLS 仍受能力等未观测混杂因素影响，转而选取 `nearc4` 作为工具变量建立 IV 估计模型，最终输出与原论文表 4 一致的效应值 `0.132`、标准误 `0.049` 及显著性判定 `1`。

证据：e4, e5

## 输入与产出

每道样本的**输入**包括：CSV 表格数据、包含数据收集机制/背景与所有变量定义但不泄露原研究方法的文字说明（以及 `df.describe()`、列类型和样本预览），加一条自然语言因果问题。测试端在 Docker 沙盒内运行；**输出**需同时打印并结构化返回所选因果方法名、识别出的处理/结果/控制/附加变量（如工具变量或断点运行变量）、可执行 Python 代码、效应估计值、标准误、是否显著及文字解释。

证据：e3, e4

## 关键结果与实验条件

7 个前沿模型在真实论文题上的表现显著滑坡：跨全部模型与提示词，**方法正确率（MC）**在真实数据上平均仅 **45.8%**，远低于合成数据（**69.9%**）和教材题 QRData-CI（**63.5%**）；**效应准确率（EA，±5% 容差）**在真实数据上跌至平均 **14.4%**（合成数据为 **53%**，QRData-CI 为 **30.5%**）。分项过程分解（表 4）揭示了三处核心瓶颈：

| 模型（Real 全策略均值） | MCF (%) | TVSA (%) | OVSA (%) | CVSA (%) | 选对方法 EA (%) | 选错方法 EA (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| OpenAI-o3 | 64.56 | 82.95 | 94.67 | 51.86 | 25.70 | 3.40 |
| GPT-5-mini | 53.95 | 78.65 | 94.78 | 55.31 | 26.63 | 4.70 |
| Grok-4-Fast | 51.76 | 79.46 | 96.37 | 39.62 | 25.30 | 6.56 |
| GPT-4o | 46.50 | 77.66 | 95.00 | 49.07 | 17.03 | 2.54 |
| GPT-4o-mini | 17.91 | 83.90 | 92.62 | 48.65 | 12.88 | 2.66 |

- **指标读法**：MCF 为方法宏平均 F1，TVSA/OVSA/CVSA 分别为处理、结果、控制变量选择准确率，EA 为估算效应落在参考答案 ±5% 内的比例（全部越高越好；各模型跨 4 种提示策略取均值）。选对方法与选错方法时的 EA 差距（`ΔEA`）高达 **10.22–22.30 个百分点**，说明方法误选会直接放大后续效应误差；即便在选对方法的情况下，真实数据 EA 也仅 12.88%–26.63%。
- **默认滑向 OLS 的简化偏误**：混淆矩阵（图 5）显示模型普遍将 DiD、IV、RDD 和倾向得分问题简化为朴素 OLS。例如 Direct 提示下，GPT-4o-mini 把 36 道 DiD 判成 OLS 29 次、42 道 IV 判成 OLS 41 次、24 道 RDD 判成 OLS 20 次。
- **控制变量难找准与策略分歧**：处理与结果变量识别率普遍在 73.9%–96.4%，但真实数据多变量环境下的控制变量重合度（CVSA）仅 39.62%–55.31%。CoT（如 GPT-5-mini 合成数据 MC 达 91.60%，GPT-4o QRData-CI 达 84.18%）在推理选择方法上较优，但 OpenAI-o3 在强制外部思考模板的 CoT 和 ReAct 下出现冲突，Real 数据代码一次/三试可执行率骤降至 **37.3%** 与 **22.2%**（其余 6 个模型平均 90.5%）。
- **随机性与污染核查**：GPT-4o 与 GPT-4o-mini 的 `Pass@3`（附录 G）使方法准确率平均只提高 **7.3 个百分点**，表明失败主要源于系统性因果推理缺陷而非采样波动；对 39 条真实与 39 条 QRData 题目改写背景和列名后（附录 H），模型源码回忆率降至 `0/39`（GPT-4o-mini 扰动真实题为 `1/39`），但 ReAct 解题正确率维持相近水平（如 GPT-4o 在 QRData 上为 50.00% vs 52.94%），排除了纯靠背题作答的可能。

证据：e2, e6, e7, e8, e9, e11

## 主要贡献

作者构建并开源了首个面向真实科研场景的全流程因果推断评测基准 CauSciBench（367 题、覆盖 8 类经典计量方法与 100 份真实科研数据集），在题干中去除了方法与变量提示，设计了方法—变量—代码—效应四层评估口径，并通过 7 个模型的横向评测、Pass@3 检验和防污染扰动实验，定量定位出“系统性退化为 OLS”和“观测数据控制变量筛选失准”两大核心短板。

证据：e1, e3, e8, e11

## 局限与适用边界

第一，主实验以 `Pass@1` 为主，受限于算力预算仅在两个 OpenAI 模型上补测了 `Pass@3`。第二，基准聚焦潜在结果框架（Neyman–Rubin）下的表格型数据与经典计量估计器，暂未纳入基于文本的因果推断或双重机器学习（DML）、合成控制等较新方法。第三，作者明确指出当前无法自动评判“不可检验识别假设”的论证合理性、安慰剂年份设定、敏感性分析以及 DiD 平行趋势图检视，只对最终选用方法名、变量集合与数值效应评分；此外基准构建期间作者曾借助 Notebook LLM 提取原论文数据说明，并由商用大模型辅助校对文字语法。

证据：e9, e10

## 成本与复现条件

论文未披露 7 个前沿模型在 367 道题目和四种提示策略上的 API 费用与总 Token 消耗，仅说明全部代码生成任务均运行在隔离的 Docker 容器中（单次最多允许 2 次执行错误修复重试），且因预算限制未对其余 5 个模型开展 `Pass@3` 试验。

证据：e5, e10

## 与研究主题的关系

知识库分析：这篇工作直接落在本库 **AI4S Agent 评测** 主题下，重点研究科研 Agent 能否在没有题干线索的情况下完成“实验设计判断 + 数据预处理 + 统计因果估计”。它与本库已收录的通用科学发现基准（如 `discoverybench`、`scienceagentbench`）在研究层面互补——前者把焦点推向严格的识别假设与混杂控制；同时与分析多重宇宙工作 `agentic-bootstrap` 从一正一反两面呼应：一边关注“默认简化偏误导致错选方法”，另一边关注“带先验立场的自主探索导致过度筛选”。

证据：e2, e8

## 原文证据

### e1 · Abstract · 来源页 1

> Results show that models consistently perform worse on real datasets

### e2 · §1 · Introduction · 来源页 2

> performance drops substantially on real-world datasets compared to synthetic and textbook settings

### e3 · Table 1 & §3.2 · Task · 来源页 3

> Identify the treatment/outcome/confounding variables

### e4 · Table 2 & §4.1 · Instance Creation · 来源页 4

> The benchmark instances describe only the dataset

### e5 · Figure 3 & §5 · Experimental Setup · 来源页 6

> We evaluate 4 different prompting strategies: Direct Prompting

### e6 · §5.1 · Metrics & §6 · Results · 来源页 7

> where performance drops to 14.4% on the real-world datasets, compared to 53% and 30.5%

### e7 · Table 3 & §6.1 · Error Analysis · 来源页 8

> Models systematically default to OLS estimation.

### e8 · Table 4 & §6.2 · Prompting Strategies · 来源页 9

> Its success rate falls sharply under CoT and ReAct prompting.

### e9 · § Limitations & Declaration · 来源页 10

> does not test several aspects of causality, including assumption validation, sensitivity analysis, and robustness tests

### e10 · § Limitations (Pass@3 Budget) · 来源页 10

> The results reported are primarily based on pass@1.

### e11 · Appendix H · Table 12 · 来源页 30

> conducted a perturbation study (Zhang et al., 2025; 2026) on 39 queries

## 相关论文

- [discoverybench](../discoverybench/README.md)：作者在相关工作与表 1 直接对比了 DiscoveryBench：两者都包含公开论文复现任务与社会科学数据，但 DiscoveryBench 用通用数据科学工具检验开放式自然语言假设（26 个数据集 + 合成共 239 题），而 CauSciBench 聚焦潜力结果框架下的严格因果识别、控制变量筛选与效应估计算法（100 份论文数据 + 教材与合成共 367 题）。
- [scienceagentbench](../scienceagentbench/README.md)：作者在第 2 节引用了 ScienceAgentBench；两篇工作均采用 Docker 容器内从代码生成到执行结果的端到端科学 Agent 评测流程，只是 ScienceAgentBench 面向物理、生物等领域的通用科学工作流，而 CauSciBench 专测因果识别方法判断与计量估计准确度。
- [agentic-bootstrap](../agentic-bootstrap/README.md)：知识库分析：两项工作均基于公开发表的社会与健康科学研究评测 AI 自主数据分析行为；`agentic-bootstrap` 考察带有先验信念的 Agent 在分析路径空间中的选择偏差与分支过度问题，而 `causcibench` 从基准评测角度揭示当前模型默认退化为朴素 OLS 与遗漏混杂控制变量的系统性局限。
