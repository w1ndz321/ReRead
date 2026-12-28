# Benchmarking on Tasks That Matter: Dataset Selection for Preserving Model Rankings

把「用小数据集子集代替全基准」写成保排名问题：用 200 次 bootstrap 抽样比较随机、K-Means、FAFI 与 A/D-最优性，发现在 TSC 和 NLP 上表示质量决定非随机选择是否显著优于随机（TSC 仅 5 个数据集即达 Spearman 0.95），而在 RecSys 上先验特征几乎无法带来稳健收益。

- 作者：Rostislav Gusev, Alexey Zaytsev
- 年份：2026 · 类型：method
- 主题：AI4S Agent 评测
- [原文](https://arxiv.org/pdf/2606.27997v1) · 收录：2026-12-28 · 更新：2026-12-28

- 子类：评测方法与有效性 / 过程评价与失败诊断

归类依据（知识库分析）：把多数据集基准的「选哪些任务来评测」形式化为保持模型全局排名的子集选择问题，给出带置信区间的统一评估协议、farthest-first 的理论界与三领域实证；核心是基准评测效度与评测流程方法，不提出新任务基准，也非 Agent 架构工作。

## 研究问题

多数据集基准已经是评测机器学习进展的默认方式，但数据集越堆越多、模型越来越重，完整跑一遍的成本高到难以承受。于是从业者常在较小的数据集子集上看结果，有时是手动挑、有时是图方便——问题是，**子集怎么挑，很少被当作一个会影响模型排名可靠性的研究对象**。

作者点出两个具体风险。第一，在少数数据集上比较方法，统计上不稳定，很难支撑「整体更优」的结论；第二，子集构成灵活时会引入选择偏差，看似领先的赢家可能只是任务选得巧，而不是真有改进，这正是 benchmark lottery 效应的表现。文章把问题收窄成一个可度量的目标：在不看完整模型评测结果的前提下，只凭数据集的事先表示（元特征、时间序列特征、landmarking 特征）选一个大小为 $k \ll n$ 的子集，让它在全基准诱导的模型全局排名上尽可能保真。

证据：e1, e2, e6, e7, e8, e9, e13, e46, e69

## 原有做法与缺口

已有基准生态给了两类缓解，但都没正面回答这个问题。OpenML、OpenML-CC18 等开放平台与精选套件通过固定数据集和划分来提高可比性，却是**静态**的：当数据集池、模型池或评测目标变化时，无法自适应地构造一个紧凑基准。另一边，TSC 与 RecSys 的 bake-off 研究、benchmark lottery 分析反复说明任务集合一变排名就可能变，但多半停留在诊断「会变」，没有把「如何选才保排名」做成可比较的算法问题。

候选策略其实都有现成来源：k-means 与 farthest-first 最初面向聚类覆盖（k-center / maximin），A-/D-最优性来自最优实验设计，目标是减少参数估计方差；直接搬来当基准子集选择启发式时，评估口径往往还是覆盖度或参数估计精度，而不是全局模型比较是否保真。更关键的前提也没被系统检验：特征空间里的距离，到底能不能反映模型行为上的差异？作者因此把「保排名」单独拎出来作为一阶目标，并配一个带置信区间的统一协议。

证据：e12, e15, e16, e17, e21, e29, e30, e32, e42, e51, e52

## 核心方法

**问题形式化。** 设 $n$ 个数据集、$M$ 个算法，算法 $m$ 在数据集 $d$ 第 $f$ 折上的得分为 $s_{m,d}^{(f)}$。先在每个数据集内按每折得分排出 $r_d^{(f)}(m)$，对 $F$ 折取均值得到 $\bar r_d(m)$；再对全部数据集取均值得到全局排名 $R_D(m)$。选子集 $S$（$|S|=k$）后同样算出 $R_S$，目标不是让 $S$ 上的分数最高，而是让 $R_S$ 成为 $R_D$ 的忠实代理，最小化 $\Delta(R_S,R_D)$。实证指标包括排名 MAE（模型平均名次偏移，越低越好），以及 Spearman $\rho$、Kendall $\tau$、NDCG@5、MRR（越高越好）。

**四类选择策略。** 随机无放回抽 $k$ 个作基线；K-Means 聚类后每簇取离质心最近的数据集；greedy farthest-first（FAFI）每步加入到已选集合最远的数据集，分别测余弦与欧氏距离；A-/D-最优性用带正则的 Fisher 信息矩阵 $I(S)=X_S^\top X_S+\lambda I$，前者最小化 $\mathrm{tr}(I(S)^{-1})$、后者最大化 $\log\det I(S)$，因精确搜索不可行而用贪心加 swap 检查。所有方法的特征矩阵在选择前标准化。

**FAFI 的理论动机。** 把数据集性能视为表示空间上的高斯过程 $f\sim\mathrm{GP}(0,k+\sigma^2\delta)$，定义核不相似度 $d_k(x,x^{\prime})=2(1-k(x,x^{\prime}))$。定理 4.1 给出归一化均方误差的上界 $E_t\le\beta_t C\left(2\Delta/((t-1)^{1/p}-1)+\sigma^2\right)$，随选中点数 $t$ 单调收缩且与具体 $f$ 无关；定理 4.2 用高斯尾界把后验不确定性转成两模型成对排序错误的期望上界 $\exp(-|\hat g^{\min}_{\mathrm{abs}}|^2/(4S_t))$。直觉是：表示空间里覆盖半径压得越小，性能估计越准、成对排反的概率越低；随机采样在最坏情况下不控制覆盖半径，因而不具备同类保证。

**三阶段评估协议。** 阶段 1 生成 $T$ 次随机扰动试验，分「数据集池抽样」（每次抽 $\alpha$ 比例的数据集）、「模型池抽样」（固定全部数据集、抽 $\alpha$ 比例的模型）两种场景；阶段 2 在每个试验里用同一策略选 $k$ 个数据集并算 $R_{S_t}$，参照排名始终用全基准 $R_D$（模型池场景则把 $R_D$ 限制到抽中的模型并重新归一）；阶段 3 算 $\mathrm{Metric}(R_{S_t},R_D)$，报均值与非参数经验分位数 95% 置信区间，再对 $k=2,\dots,20$ 用梯形法求 AUC。主实验取 $T=200$、$\alpha=0.8$。

证据：e3, e10, e18, e19, e20, e22, e23, e24, e25, e26, e27, e28, e31, e33, e34, e35, e36, e37, e38, e39, e40, e44, e45, e48, e49, e59

## 一个具体例子

**数据集表示只用先验信息，不沾评测结果。** TSC 用了六族：简单元特征（规模、类别不平衡 Gini/熵、二分类/多分类指示）；TSFRESH、Catch22、Summary、MiniRocket 逐序列特征求均值汇聚成数据集向量；landmarking 用四个轻量探针（decision stump、1-NN、线性分类器、浅决策树）在同样交叉验证协议下的平均 CV 误差、线性探针训练—测试泛化差、以及误差和诱导排名的稳定性指标。RecSys 只从用户—物品交互矩阵取规模/形状、密度/活跃度、Gini 与长尾/流行度偏差，得到 18 维表示；NLP 则用固定模板写出任务族、输入格式、目标、语言、领域等结构化描述，用 `bert-base-uncased` 取最后一层非 padding token 均值并做 $\ell_2$ 归一得 768 维向量，另有 MTEB 元数据特征。

**三个领域的完整分数矩阵。** TSC 取 timeseriesclassification.com 汇总的近期 bake-off 结果，112 个数据集 × 35 种分类方法、标准化交叉验证；RecSys 用 Shevchenko 等人的基准，30 个公开数据集 × 9 种协同过滤模型，主指标 NDCG@10；NLP 从 MTEB 表 11 对齐出 57 个任务 × 31 个文本嵌入模型。原始分数只用来构造模型排序，不进入选择阶段。

**从曲线到统计判决。** 每个 $(k,\text{策略},\text{表示})$ 组合都画出 MAE 与 Spearman 随 $k$ 变化的均值和 95% CI，聚合成 AUC（表 1）；再按 $k^\star$ 记录达到 MAE $\le1.5$ 或 $\rho\ge0.90$ 的最小子集（表 2）；最后对每个 trial 的 AUC 做单侧配对 Wilcoxon 符号秩检验并用 Holm 校正（表 3）。表 4 另在 TSC 规模（112×35×30 折）合成 100 个随机种子的 Oracle / Broken 表示消融，表 5 则将 TSC 降采样成 30×9 迷你基准以拆解「领域」与「规模」的混淆。

证据：e14, e37, e38, e39, e40, e41, e42, e43, e44, e50, e53, e54, e55, e56, e57, e58, e60, e61, e62, e63, e64, e65, e66, e67, e68

## 输入与产出

输入是三类东西：每个数据集独立于基准模型的先验表示 $x_d\in\mathbb R^p$（元特征、时间序列特征、landmarking、交互矩阵统计或任务描述 BERT 向量）；一份在固定协议下算好的完整「模型 × 数据集」分数矩阵，用来生成参考排名 $R_D$；以及协议超参（子集规模 $k=2,\dots,20$、抽样比例 $\alpha=0.8$、试验数 $T=200$）。输出是每条排名保真曲线的均值与 95% CI、五个指标的 AUC 汇总、达到预设阈值的实用子集规模 $k^\star$（分均值与保守置信下界两列）、以及配对 Wilcoxon + Holm 校正后的显著性结论。代码公开在 `github.com/hangover137/efficient_benchmarking`。

证据：e4, e5, e11, e43, e47, e76, e77, e78

## 关键结果与实验条件

**主结果（表 1、表 3，$k=2..20$ 的 AUC）。** TSC 上收益最明显且统计极强：AUC(MAE) 从随机的 31.06 降到 Euclidean FAFI + MiniRocket 的 25.68，AUC($\rho$) 从 16.61 升到 Cosine FAFI + Catch22 的 17.18；表 3 中最优策略相对随机分别 gains 5.38（MAE，$p<10^{-26}$）和 0.57（Spearman，$p<10^{-29}$）。摘要中的标志性数字是：TSC 只用 **5 个选定数据集**即可达到与全基准模型排名 **Spearman 0.95** 的相关性。收益主要集中在小 $k$（通常 $k\le10$），接近 20 时边际递减。

NLP 更像 TSC：用描述派生的 BERT 表示时，Cosine/Euclidean FAFI 与 K-Means 的 AUC(MAE) 分别到 22.41 / 21.49 / 21.05（随机 26.50），AUC($\rho$) 到 17.20（随机 16.75）；K-Means 在 MAE 上 gain 5.71（$p<10^{-32}$），C-FAFI 在 Spearman 上 gain 0.50（$p<10^{-29}$），E-FAFI 与最优无显著差异。结构化元数据信号较弱但仍有用。相反，RecSys 上各策略相对随机只有微弱且不一致的改进：K-Means 把 AUC(MAE) 从 9.52 压到 8.67（gain 0.85，$p<10^{-19}$），但 Spearman 上**随机反而是最好的**（14.88），没有哪种方法在排名指标上稳定胜出。

**实用规模（表 2）。** 以 MAE $\le1.5$ 为目标，均值口径下 RecSys 只需中位 $k^\star=2$，TSC 为 11、NLP 为 7.5；但换成置信下界的保守口径，TSC / NLP 中位升到 18 / 17，RecSys 为 4。以 $\rho\ge0.90$ 为目标，均值口径中位 $k^\star$ 为 TSC 5、RecSys 15、NLP 5.5；保守口径下 TSC / NLP 升到 11 / 12，而 **RecSys 在 $k\le20$ 内没有任何配置达标**。

**表示质量消融（表 4）与规模分析（表 5）。** 合成 Oracle 表示下 C-FAFI 把 AUC(MAE) 从 37.95 降到 20.23、AUC($\rho$) 从 16.25 升到 17.38；换成被噪声淹没的 Broken 表示后，差距几乎消失（36.94 vs 39.40，$\rho$ 16.04 vs 15.83）。把 TSC 降到 RecSys 同款 30×9 后，K-Means 仍稳健改善全部指标，E-FAFI 保住排名却略微恶化 MAE，C-FAFI 变得不稳定；而 RecSys 即使同规模也不改善排名指标，说明规模只是部分因素，表示质量与领域特有的排名几何仍是关键。

证据：e4, e5, e47, e49, e50, e53, e54, e56, e57, e58, e60, e61, e62, e63, e64, e67, e68, e70, e71, e72, e74, e81, e82, e83

## 主要贡献

三项贡献：(1) 把基准数据集子集选择正式写成「保持全局模型排名」的问题，并提出带 bootstrap 聚合与经验分位数置信区间的统一协议，使不同策略在子集大小和数据集/模型池扰动下可统计比较；(2) 对 greedy farthest-first 给出理论界，把表示空间的几何覆盖半径与 GP 后验不确定性衰减、以及成对排名错误概率直接连起来；(3) 跨 TSC、RecSys 与 MTEB 派生 NLP 三个领域系统比较随机、K-Means、FAFI 与 A/D-最优性，辅以显著性检验、实用 $k^\star$ 指南、合成表示消融和规模对照，指明非随机选择的收益边界取决于先验表示是否对齐模型排名差异。

证据：e3, e10, e11, e25, e27, e29, e30, e31, e33, e73

## 局限与适用边界

边界主要在四层。第一，方法依赖**事先可得且与排名差异相关**的数据集表示；RecSys 的 18 维交互矩阵统计无法捕捉驱动模型分化的因素，几何选择便退化为接近随机，NLP 用描述模板配 BERT 才重新奏效。第二，理论保证建立在 GP 平滑先验、核不相似度与欧氏距离的双 Lipschitz 条件（有限集上可取有限常数，但要求 $C_1>0$，即数据集中无重复点）以及覆盖半径估计之上，属于充分条件而非现实数据的逐条验证。第三，协议把基准视为「已算好的完整分数矩阵」，子集化节省的是后续评测成本，但未建模重新收集表示或多次重复训练的真实开销；$k$ 上界取 20 也是为了基准效率。第四，作者明确把「在数据分布 $p(d)$ 上的推广」留作范围之外，只处理给定经验数据集池；规模消融也表明领域差异不能单靠样本量解释。

证据：e21, e24, e30, e32, e45, e52, e68, e72, e76, e77, e78, e79, e80, e82

## 成本与复现条件

这套协议不需要重跑任何被评测模型，只用公开的完整分数矩阵重算排名：TSC 112×35、RecSys 30×9、NLP 57×31；每个 $k\in2..20$ 取 $T=200$ 个 $\alpha=0.8$ 的训练划分，每种策略与表示都重复评估。附加成本只在表示侧：TSFRESH / Catch22 / Summary / MiniRocket 特征提取、四个轻量 landmarking 探针的交叉验证，以及 NLP 描述的 `bert-base-uncased` 编码；合成消融跑 100 个随机种子，规模对照重复 $R=100$ 次 30×9 抽样、每次 $T=50$ 个划分。论文未报告实际计算时长或特征提取总耗时，复现代码已开源。

证据：e22, e26, e38, e40, e41, e42, e43, e44, e45, e65, e66

## 与研究主题的关系

与「基准任务、成功条件与指标是否可靠」直接相关，而且是从另一端切入评测效度：The Goodhart Mirage 追问评分信号本身是否误判，本文则追问**该评哪些任务**才能既省钱又不改写模型排名。两者都把 benchmark lottery 式的排名失真当成可测量对象，而不是靠启发式拍板（知识库关联分析）。与库内 `fantastic-bugs`（审计与修订已有基准的题目/信号缺陷）、`agentsuite`（从任务到评测的组件级审计）构成互补：这三篇合起来覆盖了「任务怎么选—任务/信号哪里坏—判定器是否可信」三个环节。

证据：e75

## 原文证据

### e1 · Abstract · 来源页 1

> Benchmarks of machine learning models often include many datasets, making evaluation expensive.

### e2 · Abstract · 来源页 1

> The selection of such subsets typically relies on heuristics and is rarely analyzed for the robustness of the resulting model rankings.

### e3 · Abstract · 来源页 1

> Our framework includes bootstrap aggregation, which provides valid confidence intervals, allowing a principled comparison of selection strategies.

### e4 · Abstract · 来源页 1

> For TSC, our best-performing strategy achieves a Spearman correlation of 0.95 with the full benchmark model rankings using only five selected datasets.

### e5 · Abstract · 来源页 1

> Additional experiments indicate that the effectiveness of selection approaches depends on both the quality of dataset representations and the scale of the benchmarking regime.

### e6 · 1 Introduction · 来源页 1

> First, conclusions drawn from a small subset can be statistically unstable: comparing methods on only a few datasets rarely supports reliable claims about overall superiority and requires careful multiple-dataset statistical procedures [14].

### e7 · 1 Introduction · 来源页 1

> Second, subset choice can introduce selection bias: when the benchmark composition is flexible, the apparent leader may be an artifact of the selected tasks rather than a genuine improvement.

### e8 · 1 Introduction · 来源页 1

> This issue is closely related to the benchmark lottery effect, where rankings can change substantially under different task selections, especially when many models/configurations are compared [11].

### e9 · 1 Introduction · 来源页 1

> We focus on preserving the global ranking of models induced by the full benchmark and consider selection strategies that rely only on a priori dataset representations (meta-features, time-series feature extractors, landmarking features) rather than on full model evaluation results.

### e10 · 1 Introduction · 来源页 1

> A unified evaluation protocol for efficient dataset selection methods. We propose a unified evaluation protocol for dataset selection methods, based on repeated subsampling of the available pool and bootstrap-style uncertainty estimation over performance-vs.-subset-size curves.

### e11 · 1 Introduction · 来源页 2

> Theoretical examination for the farthest-first selection method. For the farthest-first selection algorithm, we derive theoretical convergence guarantees linking geometric coverage in representation space to statistical accuracy

### e12 · 2 Related Work · 来源页 2

> These lines of work collectively motivate studying rank-preserving reductions of benchmark size rather than optimizing for a fixed, small set.

### e13 · Figure 1 · 来源页 2

> We study how to select a small subset of datasets that best preserves the global model ranking of a large benchmark.

### e14 · Figure 1 · 来源页 2

> Datasets are embedded via task features, subsets are chosen by multiple strategies (geometric, clustering, design-based), and an evaluation protocol with bootstrap aggregation yields rank-preservation metrics, enabling comparisons across subset sizes and domains (time series classification, recommender systems, natural language processing).

### e15 · 2 Related Work · 来源页 2

> However, curated suites are typically static: they do not address how to adaptively construct a compact benchmark when the available dataset pool, model zoo, or evaluation objectives change.

### e16 · 2 Related Work · 来源页 3

> For time series, feature-based dataset characterizations are particularly mature: compact hand-engineered descriptors such as Catch22 [21], automated extractors such as TSFRESH [9], and transform-based representations such as MiniRocket [13] provide multiple ways to embed datasets into informative spaces.

### e17 · 2 Related Work · 来源页 3

> We adopt these principles as dataset-selection strategies, but evaluate them through a benchmarking-specific lens: the ability to preserve global model comparisons rather than to optimize coverage or parameter estimation per se.

### e18 · 3 Problem Definition · 来源页 3

> The objective of the dataset subset selection for benchmarking is not to maximize performance on S, but to ensure that

### e19 · 3 Problem Definition · 来源页 3

> Given a distance measure Δ between rankings, we want to select a subset of datasets S ⊆ D, |S| = k, such that the discrepancy between the ranking obtained from the subset and the ranking obtained from the full sample

### e20 · 3 Problem Definition · 来源页 3

> This metric quantifies the average positional shift of models when moving from the full benchmark to the selected subset. Lower values indicate better preservation of the global ranking.

### e21 · 3 Problem Definition · 来源页 3

> Formally, we can go further by inducing a distribution on datasets p (d) and saying that we consider an empirical substitute induced by D. However, we leave this further generalization out of scope for the current paper.

### e22 · 4 Dataset selection strategies · 来源页 4

> Random sampling. We use uniform sampling of k datasets without replacement as our baseline algorithm.

### e23 · 4 Dataset selection strategies · 来源页 4

> K-Means clustering. This strategy selects datasets that represent typical regions of the feature space. We cluster the datasets using k-means in the feature space, then select one representative per cluster, the one closest to the centroid.

### e24 · 4 Dataset selection strategies · 来源页 4

> Greedy farthest-first selection. To explicitly incentivize diversity and coverage, we use a greedy farthest-first [17] procedure: at each step, we add a dataset that maximizes the distance to the already selected set S in terms of the distance to the closest selected element. We consider two metrics: cosine and Euclidean.

### e25 · 4 Dataset selection strategies · 来源页 4

> A-/D-optimality. We also consider strategies inspired by optimal experimental design.

### e26 · 4 Dataset selection strategies · 来源页 4

> Since exact optimization over all subsets is intractable for large |D|, we use a greedy search that adds the dataset that improves a specific quality metric the most, augmented with a swap check

### e27 · 4.1 Theoretical motivation · 来源页 4

> We provide a theoretical justification for cosine farthest-first (Alg. 2) by linking coverage in the representation space to (i) the decay of the integrated uncertainty of performance estimates and (ii) the decay of ranking errors.

### e28 · 4.1 Theoretical motivation · 来源页 4

> We use the GP as a standard smooth surrogate prior over the representation space, as in Bayesian optimization for expensive ML performance functions [29] and GP-based NAS [20].

### e29 · Theorem 4.1 · 来源页 5

> Combining a concentration inequality with geometric bounds on the covering radius obtained by furthest-first selection to obtain an upper bound for

### e30 · Theorem 4.1 · 来源页 5

> The theorem provides a bound for the procedure that is independent of

### e31 · Theorem 4.2 · 来源页 5

> Theoretical results summary. These statements formalize the intuition that farthest-first is beneficial when the chosen representation induces a geometry in which model performance varies smoothly

### e32 · Theorem 4.2 · 来源页 5

> In contrast, uniform random sampling does not control the covering radius in the worst case and therefore does not admit an analogous coverage-driven guarantee without additional assumptions on the distribution of datasets.

### e33 · 5.1 Evaluation methodology · 来源页 5

> We adopt a unified and reusable benchmarking protocol designed to evaluate datasets subset selection strategies with respect to their ability to preserve the model ranking induced by the full benchmark.

### e34 · 5.1 Evaluation methodology · 来源页 5

> Stage 1: Generation of evaluation trials. To assess robustness, we generate a set of

### e35 · 5.1 Evaluation methodology · 来源页 6

> Repeating this procedure for all considered subset sizes k and all (selection strategy, dataset representation) pairs yields a comprehensive and robust evaluation of ranking preservation performance.

### e36 · 5.2 Dataset Representations · 来源页 6

> Our subset selection strategies operate on a dataset-level embedding

### e37 · 5.2 Dataset Representations · 来源页 6

> We focus on prior representations that do not require access to the benchmark evaluation outcomes. Concretely, we consider two families: (i) a priori meta-features computed directly from the dataset content, and (ii) landmarking/probe-based descriptors computed by evaluating a small, fixed set of lightweight probe learners that are not part of the benchmark model pool.

### e38 · 5.2 Dataset Representations · 来源页 6

> Concretely, we run a fixed set of probes (decision stump, 1-NN, a linear classifier, and a shallow decision tree) using the same evaluation protocol as for the benchmark (cross-validation).

### e39 · 5.2 Dataset Representations · 来源页 6

> This yields an 18-dimensional prior representation for each dataset.

### e40 · 5.2 Dataset Representations · 来源页 6

> These descriptions are encoded with bert-base-uncased: we tokenize each description with maximum length 256, mean-pool final-layer token embeddings over nonpadding tokens, and

### e41 · 6 Results · 来源页 6

> In particular, we use results from recent bake-off benchmarks, covering 112 datasets and 35 classification methods, evaluated under standardized cross-validation protocols.

### e42 · 6 Results · 来源页 6

> We consider 9 representative models and construct a complete 30 × 9 score matrix using the reported results. Following the original benchmark, NDCG@10 is used as the primary evaluation and comparison metric.

### e43 · 6 Results · 来源页 6

> After aligning it with available dataset-level representations, we obtain 57 NLP datasets/tasks and 31 text embedding models.

### e44 · 6 Results · 来源页 7

> We report mean curves and 95% confidence intervals across splits for MAE and correlation for the rankings described below in detail.

### e45 · 6 Results · 来源页 7

> We constrain

### e46 · Table 1 · 来源页 7

> AUC aggregates over subset sizes k = 2, . . . , 20 for three domains. We report mean ± standard deviation of AUC(MAE)

### e47 · 6.1 Main results · 来源页 7

> Across methods, we observe the largest gains at small k (typically k ≤ 10), followed by diminishing returns as k approaches 20.

### e48 · 6.1 Main results · 来源页 7

> Diversity-oriented methods (Farthest-First with cosine or Euclidean distance) and K-Means generally outperform Random when the dataset representation captures ranking-relevant structure.

### e49 · 6.1 Main results · 来源页 7

> Oracle-style representations derived from a posteriori information (e.g., rank features) provide an upper bound on achievable performance for geometry-based selection.

### e50 · 6.1 Main results · 来源页 7

> Overall, the improvements over Random are weak and inconsistent.

### e51 · 6.1 Main results · 来源页 7

> The k-means and diversity-based farthest-first methods achieve slightly lower average MAEs than Random, but the gains remain modest.

### e52 · 6.1 Main results · 来源页 8

> So, in RecSys, the available dataset priors provide limited information about the models’ ranking structure, making geometry-based subset selection significantly less robust.

### e53 · 6.1 Main results · 来源页 8

> So, in RecSys, the available dataset priors provide limited information about the models’ ranking structure, making geometry-based subset selection significantly less robust.

### e54 · 6.1 Main results · 来源页 8

> when description-based BERT representations are used, the geometry-based selection methods preserve the full-benchmark ranking substantially better than random sampling, especially for small subset sizes.

### e55 · 6.1 Main results · 来源页 8

> Structured metadata features provide a weaker but still informative signal. This confirms that the protocol itself is domain-agnostic, while the practical gains depend on whether the available dataset representation captures ranking-relevant task differences.

### e56 · Figure 2 · 来源页 8

> Rank preservation under dataset subset selection in TSC, RecSys, and NLP. We compare selection strategies as a function of subset size k using rank MAE (↓) and Spearman correlation (↑) with respect to the full-benchmark ranking.

### e57 · 6.2 Practical subset-size guidance · 来源页 8

> Table 2 uses reasonable MAE ≤ 1.5 and Spearman correlation ρ ≥ 0.90 as targets.

### e58 · 6.2 Practical subset-size guidance · 来源页 8

> For MAE ≤ 1.5, the required subset sizes are small in RecSys, with conservative k ★ being 5, while TSC and NLP require larger subsets, with conservative median values of 18 and 17, respectively.

### e59 · 6.2 Practical subset-size guidance · 来源页 8

> but the conservative criterion is substantially stricter: the corresponding medians increase to 11 and 12 for TSC and NLP, and no RecSys configuration reaches the target for k ≤ 20.

### e60 · 6.3 Statistical significance · 来源页 8

> For each domain and metric, we compute trial-wise AUC values over subset sizes k = 2, . . . , 20, select the best-performing method–representation pair, and compare it against the remaining methods using a one-sided paired Wilcoxon signed-rank test.

### e61 · 6.3 Statistical significance · 来源页 8

> The significance results support the main conclusion that representation quality determines the value of non-random subset selection, with most gains statistically significant (p-values < 0.01).

### e62 · 6.3 Statistical significance · 来源页 8

> In TSC, representation-based selectors strongly outperform Random for both MAE and Spearman, with gains of 5.38 and 0.57 and highly significant Holm-corrected tests.

### e63 · 6.3 Statistical significance · 来源页 8

> NLP shows the same pattern, although the best methods are less sharply separated: K-Means is best for MAE (5.71), C-FAFI is best for Spearman (0.50), and EFAFI is statistically indistinguishable from the top method in both metrics.

### e64 · 6.3 Statistical significance · 来源页 8

> RecSys is more metric-dependent: K-Means significantly improves MAE by 0.85, but Random remains best for Spearman,

### e65 · 6.3 Statistical significance · 来源页 9

> with C-FAFI forming the closest non-significantly different competitor. Thus, non-random selection is reliable with high-fidelity rank occurring when the representation is sufficiently informative.

### e66 · 6.4 Synthetic Oracle-vs-Broken Representation · 来源页 9

> To isolate the role of representation quality, we construct a controlled synthetic benchmark at the TSC scale. We used N = 112 datasets, M = 35 models, and F = 30 folds.

### e67 · 6.4 Synthetic Oracle-vs-Broken Representation · 来源页 9

> For each of 100 random seeds, we regenerate the full synthetic benchmark and apply the same subset-selection protocol as in Section 6, aggregating AUC values over k = 2, . . . , 20.

### e68 · 6.4 Synthetic Oracle-vs-Broken Representation · 来源页 9

> In the Oracle regime, Cosine Farthest-First substantially improves over Random, reducing AUC(MAE) and increasing AUC(ρ). In the Broken regime, the gap nearly disappears: Cosine Farthest-First reaches 36.94 AUC(MAE) compared with 39.40 for Random, and only marginally improves AUC(ρ).

### e69 · 6.4 Synthetic Oracle-vs-Broken Representation · 来源页 9

> Thus, geometric selection helps when representation distances align with model-ranking differences, but provides little advantage when the representation is weakly aligned with the rank-generating structure.

### e70 · 7 Conclusions and discussion · 来源页 9

> Benchmarks across multiple domains span tens to hundreds of datasets, yet selecting a subset of tasks for faster evaluation remains largely heuristic and rarely justified by how well it preserves global model rankings.

### e71 · 7 Conclusions and discussion · 来源页 9

> In time-series classification, when the dataset descriptors induce a meaningful geometry, greedy farthest-first selection consistently preserves rankings better than random subsets.

### e72 · 7 Conclusions and discussion · 来源页 9

> The supplementary NLP experiment shows a similar pattern when structured task descriptions are embedded with BERT, suggesting that inexpensive semantic descriptions can already provide a useful geometry for benchmark construction.

### e73 · 7 Conclusions and discussion · 来源页 9

> For recommender systems, in contrast, the advantage of sophisticated selection procedures is small, indicating that commonly available dataset features fail to capture the factors that drive model differentiation.

### e74 · 7 Conclusions and discussion · 来源页 9

> We also provide theoretical bounds for farthest-first selection, showing that improved geometric coverage is accompanied by lower approximation and pairwise ranking errors as the subset grows.

### e75 · 7 Conclusions and discussion · 来源页 9

> The subset-size and significance analyses turn these observations into practical guidance: small subsets can often preserve correlationbased rankings in TSC and NLP, whereas stricter MAE targets or conservative confidence criteria require larger subsets.

### e76 · 7 Conclusions and discussion · 来源页 9

> The resulting protocol can be reused in a multi-dataset benchmark with more than 50 tasks where evaluation costs are substantial and meaningful dataset-level representations can be constructed, with our experiments confirming the evidence from time series classification and NLP domains.

### e77 · A.2 Preliminary Lemmas · 来源页 11

> For a finite set D, this condition is satisfied by choosing

### e78 · A.2 Preliminary Lemmas · 来源页 11

> C 1 > 0 provided that

### e79 · A.2 Preliminary Lemmas · 来源页 11

> i.e., D contains no duplicate points

### e80 · B Benchmark Scale Analysis · 来源页 12

> The main TSC–RecSys comparison may confound domain effects with benchmark scale: TSC has 112 datasets and 35 models, whereas RecSys has only 30 datasets and 9 models.

### e81 · B Benchmark Scale Analysis · 来源页 12

> To isolate this factor, we construct RecSys-sized TSC mini-benchmarks.

### e82 · B Benchmark Scale Analysis · 来源页 12

> At full TSC scale, all non-random methods improve over Random on both MAE and rank-based metrics. After downscaling TSC to 30×9, selection becomes more method-dependent: K-Means remains robust and improves all metrics, Euclidean farthest-first preserves rankings but slightly worsens MAE, while cosine farthestfirst becomes unstable.

### e83 · B Benchmark Scale Analysis · 来源页 12

> Thus, benchmark scale partly affects stability, but scale alone does not explain the RecSys behavior; representation quality and domain-specific rank geometry remain crucial.

## 相关论文

- [goodhart-mirage](../goodhart-mirage/README.md)：都把模型排名的失真当作可量化对象，而非凭直觉判断基准好不好：The Goodhart Mirage 从评分器误判出发审计 20 个 Agent 基准，本文则从任务子集选择出发研究如何在压缩评测成本时保持全局排名，一者审「怎么判」，一者审「评哪些」。
- [fantastic-bugs](../fantastic-bugs/README.md)：互补的基准测量学证据：Fantastic Bugs 事后审计并修订已有基准中的任务与信号缺陷，本文以 bootstrap 置信区间与显著性检验为「选哪些数据集子集」建立可复用的统计比较框架，两者都反对靠启发式拍板基准构成。
- [agentsuite](../agentsuite/README.md)：都强调基准构造与评测流程需要组件级、可定位的验证：AgentSuite 按用户/环境/真值/评测四组件审计基准生成，本文将数据集表示质量与几何覆盖显式接入子集选择，并证明表示与排名结构不对齐时非随机策略的收益会消失。
