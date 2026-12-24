# Fantastic Bugs and Where to Find Them in AI Benchmarks

从“平均分足以概括模型能力”这一常见假设推出 Rasch 模型，再用题间与题总相关等测量学信号筛出可疑题目，结合 LLM 初审和专家复核系统修订 9 个 AI 基准。

- 作者：Sang T. Truong, Yuheng Tu, Michael Hardy, Anka Reuel, Zeyu Tang, Jirayu Burapacheep, Jonathan Perera, Chibuike Uwakwe, Benjamin W. Domingue, Nick Haber, Sanmi Koyejo
- 年份：2025 · 类型：method
- 主题：AI4S Agent 评测
- [原文](https://arxiv.org/abs/2511.16842) · 收录：2026-12-24 · 更新：2026-12-24

- 子类：评测方法与有效性

归类依据（知识库分析）：研究 AI 基准题目有效性诊断与系统性修订，属于通用评测方法与有效性背景，归入 AI4S Agent 评测下的评测方法与有效性；文中对象为静态问答与安全基准而非多轮智能体任务，因此不归入过程评价或科学领域基准。

## 研究问题

AI 基准用题目分数驱动模型比较，但题目本身可能含歧义、答案键错误或评分器缺陷，进而扭曲排名。作者举 GSM8K 为例：约 5% 的题目无效，修订前 DeepSeek-R1 排名倒数第三，修订后升至第二。逐题人工排查成本极高，例如 MMLU 有 14,000 道题、覆盖 57 个领域，而评分问题还必须检查模型输出而非只看题干与答案，因此绝大多数基准发布后很少再修订。

证据：e1, e2

## 原有做法与缺口

既有的标签纠错与对抗过滤多依靠人工、集成模型分歧或高置信误判来挑错，缺少把“题目作答模式”与测量理论连接起来的系统框架。心理测量学早有内部一致性、项目反应理论等工具，却很少用于 AI 基准。作者还指出，先前 GSM8K-Platinum 的标注只覆盖歧义与错误答案键，遗漏了自动评分器把等价答案判错这一类问题，因此不能当作无效题目的完整真值。

证据：e13, e2

## 核心方法

作者从评测实践中常用的“平均分足以概括模型能力”出发：把 M 个模型在 N 道题上的对错记为二元响应矩阵，先证明均值分数充分性蕴含潜在能力单维（引理 1），再由 Lehmann–Scheffé 充分性刻画推出数据生成模型必为 Rasch 模型 p(Xij=1|θi)=σ(θi−zj)（定理 1）。在 Rasch 模型下，任意两题的四分相关（tetrachoric correlation）非负（推论 1），项目可扩展性系数 Zj≥0，题总相关也为正（推论 2）。于是作者用三种统计量给每题打异常分：该题与其他题的平均四分相关、Mokken 项目可扩展性系数、题总相关；数值落在理论期望范围之外（尤其为负）就越可能无效。集成方式包括高斯秩变换后的均值，以及把各信号在 −0.5 处二值化后做 OR、AND、多数投票。为减轻专家负担，还加入 LLM 初审：给定题目、官方答案键与若干模型作答，让 ChatGPT O1 判定有效/无效并归入歧义、错键或评分问题三类，附简短理由，由专家复核。

证据：e3, e4, e5

## 一个具体例子

以 GSM8K 的题目 “Peter purchased 20 popsicles at $0.25 each… How much did he pay in total in dollars?” 为例：参考答案算出 7 美元，但自动评分器从模型输出里抽最后一个数字做精确匹配，把写作 $7.00 的等价回答判错，而 $7 判对。这类题目在题间相关等作答模式信号上会出现异常，进入人工复核后被归入 Grading Issue。另一个例子是 2007 年以 20000 美元买车、每年按 21% 恒定比率贬值的题，参考答案把指数折旧当成线性每年减 4200 美元，属于 Incorrect Answer Key。

证据：e3, e9

## 输入与产出

输入是基准的题目、标准答案与一组 LLM（实验中来自 HELM 榜单）在这些题目上的二元作答矩阵；输出是每道题的异常分数排序、二值可疑标记、三类无效原因标签，以及经领域专家复核后的修订题目清单。作者公开了代码与修订数据（github.com/sangttruong/fantastic-bugs 与 HuggingFace 数据集 stair-lab/fantastic-bugs，MIT 许可）。评测指标为 Sensitivity(k)=TP(k)/R 与 Precision@k=TP(k)/k，分别衡量在有限核查预算 k 下找出全部无效题的比例与核查命中率；单个约 1000 题的基准运行约一分钟。

证据：e6, e1

## 关键结果与实验条件

在 GSM8K 的 997 道题（其中 88 道被 GSM8K-Platinum 标为无效）上，三种测量学信号在浅层核查深度的敏感度显著高于预测方差和 Fleiss' Kappa 两个基线，但没有任何单一信号能找出全部无效题，OR 投票召回更高而 AND 投票初期增益更陡，说明不同信号命中的是不同子集。模型池多样性直接影响检出：随着 LLM 数量、所属机构数（共 18 家）、模型规模与发布日期覆盖范围扩大，Precision@50 持续上升，作者据此建议至少覆盖 10 家机构、60–80 个模型并每季度更新。跨 9 个基准（含 GSM8K、MMLU 五个子集、AIR-Bench、ThaiExam、MedQA、OpenbookQA，题目数 252–5693、模型数 40–91），用四分相关各取前 50 题交给相应领域专家（含泰语母语者、两名持证医生、数学评估心理学家及 AIR-Bench 原作者）复核，最高 84% 的标记题确有实质缺陷；在 GSM8K 上还比先前修订多找出 16 道无效题。LLM 初审方面，ChatGPT O1 复查 GSM8K 前 100 题，人工确认约 30% 无效，其中 93.3% 是评分问题，而 LLM 判定无效题的精确率达 98%。

证据：e8, e7, e9, e10, e1

## 主要贡献

作者主张三项贡献：把测量理论充分统计量与 Rasch 模型引入 AI 基准题目审计，给出三种可计算的异常信号及其理论非负性依据；用这些信号引导领域专家对 9 个广泛使用的基准做系统修订，并新增定义与检查自动评分器导致的 Grading Issue；加入 LLM 初审流程以压缩人工核验成本，并公开代码与修订数据。

证据：e4, e5, e10

## 局限与适用边界

统计异常与人类对无效的判断不会完全重合，例如文化语境带来的歧义可能逃过纯数值信号；选择何种有效性判据也决定哪些题被标出，内容效度与后果效度尚未覆盖。理论上，一旦放宽单维假设，多维因子载荷符号混杂时题间相关可能为负，信号的非负性依据不再成立。实际数据方面，NLP 基准常评测不足 100 个模型且训练集与解码策略相似，有效样本量缩水会掩盖细微效度问题；四分相关还受零格问题与强分布假设影响。Vendrow 等人的标注仅含歧义与错键，因此作为评估参照本身是有偏的窄子集。作者未报告 LLM 初审在所有 9 个基准上的精确率，98% 是 GSM8K 前 100 题的结果。

证据：e11, e12, e13

## 成本与复现条件

统计信号计算很轻：单个约 1000 题基准约 1 分钟；主要成本在收集足够多且足够多样的 LLM 作答，以及领域专家复核（每基准 50 题、共 9 个基准，含泰语与医学专家）。作者建议 60–80 个模型、至少 10 家机构并季度更新，这在闭源模型API预算上是一笔持续开销；LLM 初审用于降低这部分人工成本，但论文未给出具体的推理费用或人时统计。

证据：e6, e7

## 与研究主题的关系

与 ReRead 的 AI4S Agent 评测主题中“评测方法与有效性”直接相关：它提供了从作答矩阵出发、无需人工逐题标注即可定位基准无效题目的统计工具，可与基于组件拆解的智能体基准审计互补。知识库分析：本文以静态问答与安全基准为对象，信号依赖单维能力假设，迁移到多轮、状态化智能体任务时需要重新检验；文中并未验证智能体基准。

研究关联分析；未作为论文结论。

## 原文证据

### e1 · § Abstract · 来源页 1

> Across nine widely used benchmarks, our method guides expert review to identify problematic questions with up to 84% precision.

### e2 · §1 Introduction · 来源页 1

> For example, MMLU contains 14,000 questions spreading across 57 domains ranging from chemistry to philosophy

### e3 · §1 Introduction · 来源页 2

> If the empirically estimated statistics for an item fall outside the expected range, the item is flagged as potentially invalid and requires human expert review.

### e4 · §3 Corollary 1 · 来源页 4

> If the Rasch model holds, then for every item pair, the tetrachoric correlation is positive.

### e5 · §3 Corollary 2 · 来源页 4

> If the Rasch model holds, then the item-total correlation is positive.

### e6 · §4 Experiments · 来源页 5

> Our experiment takes one minute to run for a single benchmark with around 1,000 questions.

### e7 · §4.1 LLM diversity · 来源页 7

> We recommend including LLMs from at least ten organizations to ensure a robust assessment of question validity.

### e8 · §4.2 Expert review · 来源页 8

> We employ tetrachoric correlation to flag fifty potentially invalid questions for expert review

### e9 · §4.2 GSM8K · 来源页 8

> Notably, guided by our method, the expert uncovered 16 additional invalid questions that prior revisions [Vendrow et al., 2025] had not detected.

### e10 · §4.3 LLM-judge first pass · 来源页 10

> When prompted using our framework, LLMs accurately identified invalid questions with 98% precision

### e11 · §5 Limitations · 来源页 10

> First, statistical anomalies may not align perfectly with human judgments of invalid questions—for instance, cultural ambiguity may elude purely numerical signals.

### e12 · §3 Relaxing Unidimensionality · 来源页 5

> Thus, under a multidimensional model, the inter-item correlation might be negative if the loading factors differ significantly across items.

### e13 · §4.1 Annotation scope · 来源页 6

> which define invalid questions solely as ambiguous questions or incorrect answer keys, representing a narrow criterion.

## 相关论文

暂无明确关联的已收录论文。
