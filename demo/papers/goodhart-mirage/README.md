# The Goodhart mirage: how frontier benchmarks distort rankings and inflate optimization gains

用约 50,000 次 rollout 和约 94% 准确率的参考 Oracle 审计 20 个前沿 Agent 基准的官方 verifier：平均 69% Recall、80% Precision，模型相关的 Ri/Pi 变化扭曲排行榜，低 Precision 在 Best-of-n 下制造「官方分数飙升、真实能力几乎不动」的 Goodhart 幻象。

- 作者：Ahmad Beirami, Mert Cemri, Hubert Chen, I-Ju Lin, Ali Parandeh, Reza Pourabolghasem, Mike Watts
- 年份：2026 · 类型：analysis
- 主题：AI4S Agent 评测
- [原文](https://arxiv.org/pdf/2612.39507v1) · 收录：2026-12-25 · 更新：2026-12-25

- 子类：评测方法与有效性 / 过程评价与失败诊断

归类依据（知识库分析）：系统审计 20 个前沿 Agent 基准的官方 verifier 如何通过假阴性与假阳性扭曲排行榜、制造假饱和与 Goodhart 幻象，并给出七类失败模式、统计去偏与 verifier 层修复分析；核心是评测效度与过程诊断，不归科学领域基准，也非提出新基准。

## 研究问题

前沿 Agent 榜单和基于基准的优化流程都默认一件事：官方 verifier（单元测试、确定性检查器或 LLM-as-judge rubric）能准确判断任务是否成功。作者在 20 个前沿 Agent 基准、17 个前沿模型、约 50,000 次 rollout 上检验这个假设，结论是它在开放式 Agent 任务上系统性地失效。

核心发现是**静态排名与优化会被不同种类的 verifier 错误破坏**。静态评估看的是模型之间的相对次序：按 20 个基准等权平均，官方评分错拒了 31% 的有效解（Recall 69%），又放行了 20% 的坏解（Precision 80%）；只有 5 个基准同时达到 Precision ≥ 80%、Recall ≥ 80% 和成对排名保真度 τ ≥ +0.50。更反直觉的是，排行榜次序并不由平均错误率决定，而由每个模型的 Recall-to-Precision 乘子 $R_i/P_i$ 随模型如何变化决定：高精度基准照样可能把名次排反，噪声大的基准反而可能保住次序。例如 LiveCodeBench 的 Precision 高达 98.2%，却因 `sys.stdin.buffer` 模拟缺陷把 100% Oracle 准确率的 GPT-6.2 Astra 打到第 12 名（τ = −0.03）；MaxxBench Precision 只有 37.3%，却保住了 τ = +0.71。

优化侧则是另一套逻辑：只要 Precision 低于 100%，任何由 verifier 引导的优化器都会系统性地挑选并放大误报，哪怕没有对抗性 reward hacking；Recall 低则把每次有效入选的采样成本放大 $1/R$，并丢掉规则之外的有效解。在 DeepSWE 1.1 上把 Best-of-n 从 1 扩到 32，DeepSeek V4.1 Flash 的官方通过率从 68% 飙到 97%，Oracle 准确率却只从 12% 升到 15%——这就是标题中的 **Goodhart mirage**。

证据：e1, e2, e3, e4, e5, e6, e7, e8, e9, e10, e11, e12, e13, e14

## 原有做法与缺口

已有工作分别记录过测试集标签错误、评测构念效度缺口、prompt 扰动、预训练污染、沙箱泄漏与 reward hacking，也出现过 EvalPlus、SWE-bench Verified、UTBoost 等针对单个基准的修订；但缺少一个跨领域、rollout 级别的统一测量，把「验证阶段」本身的 Precision、Recall 与成本拆开，并解释为什么排行榜扭曲与优化失真来自不同的错误结构。

作者把 Agent 基准任务拆成三个耦合部件（图 3）：任务规格（prompt）、执行沙箱（environment）、benchmark verifier。固定 prompt 与沙箱、在同一批录制的 workspace 快照上重判，就能把评分信号本身单独隔离出来，排除措辞、harness 差异和运行时抖动。与容器崩溃或歧义 prompt 不同，verifier 错误在隐藏测试脚本和 rubric 里静默失败：它照样产出看起来合理的榜单和 +40 pp 的 test-time scaling 收益，不会触发任何报错。

证据：e15, e16, e17, e18, e19, e20, e21, e22, e23, e24, e25, e26, e27, e28

## 核心方法

**研究规模与协议。** 覆盖 20 个基准（软件工程、命令行、科学计算、表格、法律起草、科学问答、网络搜索、竞赛编程等），上游超 100 题的按分层抽样约 100 题，合计 1,818 个评测任务、12 个核心模型下 29,877 条可比的统一 Oracle rollout 记录，另有约 20,000 条 holdout 与 Best-of-n rollout；所有主评测使用各模型原生 agent harness 与 high reasoning effort，不做逐基准 prompt 调优，LLM-as-judge 统一用单个 Claude Sonnet 5.5。

**参考 Oracle 构造。** 对固定的一批已录制 rollout，直接在工作区容器里结合 agentic verification 流程与人工专家复核，查看工作区文件、执行轨迹及全部官方评分脚本与 rubric。在约 50,000 条 rollout 中，官方与 Oracle 一致 71%（44% 双通过、27% 双失败）；23% 为高置信分歧（人工复核约 90% 准确），6% 为低置信分歧（人工复核约 74% 准确），加权得到约 **94% 的总体 Oracle 准确率**。作者还用确定性人工测试补丁、上游 test diff、联邦/州法条与 SEC 文件作无裁判独立佐证。

**指标与七类失败模式。** 以 Oracle 为标签把官方 verifier 当作二分类器，得到 Precision = TP/(TP+FP)、Recall = TP/(TP+FN)，以及基于 12 个核心模型 66 对模型、经置信区间过滤的成对三值判定余弦相似度 τ。再把分歧拆成 7 种互斥模式：4 类假阴性（隐藏方法/解法要求、隐藏格式要求、错误参考答案/矛盾规格、损坏的评分 harness）与 3 类假阳性（未检查的规格、弱单元测试、缺集成测试）。隐藏方法/解法要求是 20 个基准中 15 个的最大假阴性来源；未检查规格与弱单元测试主导假阳性。此外，在断网、截断 git 历史且无官方测试脚本的容器里评估 198 个官方人工 gold patch，发现 21 个确凿生产 bug 通过了静态测试（19 个后被上游修复，含 CVE-2025-27112；被标记 gold patch 的后续修复率是未标记者的 7.0 倍，57.9% vs 8.3%，Fisher p=2.5×10⁻¹⁰）。

**排名恒等式。** 对任意模型 $i$，有精确恒等式 $p_\mathrm{official}(i)=p_\mathrm{oracle}(i)\cdot R_i/P_i$。因此 $R_i/P_i$ 是直接分数乘子；跨模型的 $R_i/P_i$ 变化（而非平均错误水平）才决定排名是否被排反，当且仅当乘子对弱模型的偏袒超过真实能力差时发生 hard flip。

证据：e29, e30, e31, e32, e33, e34, e35, e36, e37, e38, e39, e40, e41, e42, e43, e44

## 一个具体例子

三个对照案例分别对应三种失败区间。

1. **Terminal-Bench 4.1（低 Recall）**：官方 verifier 错拒超过四分之一有效解（12 核心模型 Recall 71%）。仅修补 27 题的 `tests/` 脚本就把 12 模型平均分从 44% 提到 54%，配对 Recall 从 71% 升到 80%、Precision 从 91% 降到 87%，GPT-6.2 Sol 从未修补的第 6 名（52%）升到第 2 名（73%，与其 Oracle 第 2 名一致）。

2. **DeepSWE 1.1（低 Precision）**：稀疏单元测试只给 54% Precision（85% Recall）。在 16 模型榜单上，弱测试把 Kimi K3.1 Pro 抬高 6 名（Oracle 第 7 → 官方第 1）、DeepSeek V4.1 Flash 抬高 8 名（Oracle 第 14 → 官方第 6），却把 GPT-6.2 Sol 压低 4 名；补 57 个针对性测试后，前代模型被拉低 7–11 pp、前沿模型抬高 5–6 pp，代际差距从 +28 pp 拉回 +41 pp。

3. **Harvey LAB（All-Pass rubric 失效、τ = −0.31）**：Precision 40%、Recall 30%，榜单顶部被彻底排反——Oracle 前四名（GPT-6.3 Astra 92%、GPT-6.2 Astra 82%、GPT-6.2 Sol 68.5%、GPT-6.1 Sol 61.4%）分别掉 7–10 名，而 Gemini 4 Neon、Muse Wonder、Grok 4.7 占据官方前三。对照联邦/州法条与 SEC 文件复核 101 个分歧任务，86% 假阳性与 76% 假阴性源自上游 rubric 或语料缺陷（仅 3%–5% 来自 harness 或 LLM 裁判）。

在 Best-of-n 侧，DeepSWE 1.1 上 DeepSeek V4.1 Flash 的官方自评分随 n=32 爬到 97%、Harvey LAB 爬到 52%，而 Oracle 准确率只从 12% 到 15%、1% 到 2%。

证据：e45, e46, e47, e51, e52

## 输入与产出

输入是被审计的 20 个官方基准、其原始任务与评分脚本/rubric，以及 17 个前沿模型在原生 harness 中产生的约 50,000 条 rollout（含工作区快照、执行轨迹、官方判定）。输出是每条 rollout 的官方判定与参考 Oracle 判定，以及三类汇总量：Precision、Recall、CI 过滤后的成对排名保真度 τ；在优化实验中还追踪三条曲线：(1) 代理 Best-of-n 选中尝试的代理奖励（官方通过率），(2) 同一尝试的真实奖励（Oracle 准确率），(3) Oracle Best-of-n 的离线上限 pass@n。曲线 (1) 与 (2) 之间的差距即 Goodhart 幻象，(3) 与 (2) 之间则是代理奖励未能选出的已找到有效解。

证据：e48, e49, e50

## 关键结果与实验条件

20 个基准中只有 5 个（Terminal-Bench Science v0.1、HLE-Diamond、SWE-bench Verified、LAB-Bench2、Terminal-Bench-fn）同时过 Precision ≥ 80%、Recall ≥ 80%、τ ≥ +0.50 三条线；只有 4 个达到 τ ≥ +0.80，11 个过 +0.50，3 个不优于随机（Multi-SWE-bench JS 0.00、LiveCodeBench −0.03、Harvey LAB −0.31）。跨 20 个基准共出现 **39 个统计显著的排名硬翻转**（Harvey LAB 独占 25 个）；SWE-bench Pro 上官方 verifier 抹掉了 43 对 Oracle 可区分模型中的 37 对，造成假饱和。按 (benchmark, task_id) 固定效应控制任务组合后，多数模型的 Recall 差距消失，但 GPT-6.2 Astra（−6.0 pp）与 GPT-6.2 Sol（−6.7 pp）即便在同一批已解任务上仍受显著惩罚；在 20 基准宏平均上，二者分别被压低约 25 pp 和 22 pp，被挤出成本—性能 Pareto 前沿，而 DeepSeek V4.1 Flash 被抬高 6 pp、有效单题求解成本被二者约 45% 的膨胀所扭曲。

**假饱和与假未饱和**是同一问题的两面：8 个基准的最高 Oracle 准确率已超 91%，其中 7 个仍有 22–60 pp 的区分跨度；SWE-bench Pro 的 Oracle 22 pp 三层结构被误报压缩成 7 pp（91%–97.5%），SciCode 与 Agents’ Last Exam 则被脆弱 grader 压到 58% 与 39%，看似远未解决。

**Best-of-n 量化幻象**：在 DeepSWE 1.1、Harvey LAB、Terminal-Bench 4.1 上，Best-of-5 时官方自评分跳升 +13 至 +15 pp（n=32 时最高 +41 pp），真实 Oracle 准确率却只分别 +4、+4、+9 pp（对应 Oracle pass@5 上界 +26、+23、+19 pp）。两条命题解释了原因：逐任务 Precision 给均匀代理 Best-of-n 的渐近真实奖励设上界（$n\to\infty$ 时趋于该任务 Precision），而低 Recall 把有效入选的期望采样成本乘上 $1/R$，在 P=1 理想情形下还带来 $\log(1/R)$ 的 KL 偏移。

证据：e53, e54, e55, e56, e57, e58

## 主要贡献

作者给出四项贡献：(1) 跨 20 个异构前沿 Agent 基准、约 50,000 条 rollout 的 verifier 审计与七类失败模式分类学；(2) 用精确恒等式 $p_\mathrm{official}(i)=p_\mathrm{oracle}(i)\cdot R_i/P_i$ 与任务固定效应分解，说明排行榜、假饱和、假未饱和与成本—性能前沿扭曲的机制，并把静态排名和优化统一到「解分布随 verifier 奖励移动」的同一分布偏移谱上；(3) 在三个基准上把 Best-of-n 推到 n=32，用逐任务 Precision 上界与 Recall 采样成本两条命题量化 Goodhart 幻象；(4) 实测单轮人工测试补丁的泛化极限，以及统计去偏的适用边界。

证据：e59, e60

## 局限与适用边界

四项主要边界：第一，离线参考 Oracle 靠多轮沙箱复核与专家判断校准，仍可能保留残余标注误差；由于复核主要升级 verifier 分歧，若官方与 Oracle 同向犯相关错误，未做一致 rollout 的随机人工抽检就可能漏检。第二，所有模型只在原生 harness 与单一 reasoning effort（high）下评测，榜单反映的是「模型+harness」组合而非裸模型；LLM-as-judge 统一到 Claude Sonnet 5.5 也可能与上游默认裁判不同。第三，Best-of-n 实验直接测的是测试时选择，不是在线 RL 训练，推广到完整 RL 仍待验证。第四，固定效应分析能分离任务难度与模型内惩罚，但究竟哪些代码风格或文档特征触发更高误拒率仍是开放问题。作者也明确声明：任务内差距不能证明基准博弈或厂商意图，观察性 rollout 无法区分针对公开基准惯例的定向对齐与编码习惯、回答简洁度或 agent scaffold 的偶然差异。

证据：e61, e62

## 成本与复现条件

研究成本集中在约 50,000 条 rollout 的生成与 Oracle 复核：12 核心模型 × 20 基准的 29,877 条核心矩阵记录，另加 5 个额外模型在 DeepSWE 1.1 / Harvey LAB 上的生成、约 20,000 条 holdout 与 Best-of-n rollout（单模型单任务最多 32 次尝试），以及几百个分歧案例的人工专家复核与法条核查。缓解侧，人工测试补丁共 84 个（Terminal-Bench 4.1 的 26/27 题 + DeepSWE 1.1 的 57 题），冻结后在同 5 个模型的新 rollout 上重判；统计去偏 Shrinkage PPI++ 只需对随机任务子样本做 5%–20% 的 Oracle 标注。论文未披露总 API 花费或人工复核总工时。

证据：e18, e19, e48, e53, e55

## 与研究主题的关系

与「基准任务、环境、成功条件与指标是否可靠」以及「过程评价与失败诊断」直接相关：本文把评测效度问题从「题目对不对」推进到「判定器对不对」，给出可复用的 Precision/Recall/τ 三维审计口径与七类 verifier 失败模式，并说明排名失真与优化失真分别由什么驱动。与库内基准审计、数据科学 Agent 评测与 AI 审稿评测构成互补证据（知识库分析）：Fantastic Bugs 与 AgentSuite 侧重任务与评测流程缺陷，ARD-Review 关注审稿指标效度，本文则把「评分器本身」作为一阶误差源，且用 Best-of-n 把 Goodhart 定律在 Agent 基准上量化到具体百分点。

研究关联分析；未作为论文结论。

## 原文证据

### e1 · Abstract · 来源页 1

> We test this assumption across 20 frontier agent benchmarks and 17 frontier models over roughly 50,000 rollouts, introducing a reference Oracle (combining an agentic verification workflow with human-in-the-loop expert review, estimated at roughly 94% accuracy) to compare against official grades.

### e2 · Abstract · 来源页 1

> Across benchmarks, we find that official grading rejects 31% of valid solutions (69% Recall) while 20% of accepted solutions are invalid (80% Precision), and only 5 of 20 benchmarks meet our thresholds for Precision (80%), Recall (80%), and pairwise rank fidelity (0.50).

### e3 · Abstract · 来源页 1

> In static evaluation, leaderboard order depends not on average error rates, but on how each model’s Recall-to-Precision ratio varies across models: high-Precision benchmarks can still reverse rankings, while noisy ones can preserve order.

### e4 · Abstract · 来源页 1

> Our central finding is that ranking and optimization fail under different verifier errors.

### e5 · 1 Introduction · 来源页 2

> Frontier agent benchmarks serve two distinct roles in AI development: static evaluation (ranking models and tracking capability progress on leaderboards) and optimization (guiding test-time scaling, iterative harness tuning, and reinforcement learning).

### e6 · 1 Introduction · 来源页 2

> Precision (P ): The fraction of rollouts graded PASS by the official verifier that are genuinely valid.

### e7 · 1 Introduction · 来源页 2

> Recall (R): The fraction of genuinely valid solutions that the official verifier grades PASS.

### e8 · 1 Introduction · 来源页 2

> Pairwise rank fidelity (τ ∈ [−1, +1]): Confidence-interval-filtered (CI-filtered) cosine similarity between the benchmark leaderboard’s and the Oracle leaderboard’s ternary pairwise verdicts across all model pairs.

### e9 · 1 Introduction · 来源页 2

> Only 7 of 20 benchmarks clear 80% on both Precision and Recall, and only 5 of 20 (Terminal-Bench Science v0.1, HLE-Diamond, SWE-bench Verified, LAB-Bench2, and Terminal-Bench-fn) simultaneously clear our quality bar on Precision (≥ 80%), Recall (≥ 80%), and leaderboard ranking fidelity (τ ≥ +0.50; Figure 2).

### e10 · 1 Introduction · 来源页 2

> Static evaluation and leaderboards are governed by cross-model variation in the Recall-toPrecision multiplier (Ri /Pi ), through the exact identity sbench (i) = (Ri /Pi ) soracle (i), rather than by average error level.

### e11 · 1 Introduction · 来源页 2

> LiveCodeBench has the highest Precision among the 20 benchmarks (98%) yet yields τ = −0.03

### e12 · 1 Introduction · 来源页 3

> Across all 20 benchmarks, cross-model variation in Ri /Pi produces 39 statistically significant hard rank flips, inverts the Harvey LAB leaderboard (τ = −0.31), and compresses SWE-bench Pro into apparent saturation.

### e13 · 1 Introduction · 来源页 3

> Whenever Precision is below 100%, any verifier-guided optimizer systematically selects and amplifies false positives into a Goodhart mirage even without adversarial reward hacking; whenever Recall is low, expected sampling cost per accepted valid rollout scales by 1/R and optimization discards valid solutions outside the verifier’s narrow acceptance rules.

### e14 · 1 Introduction · 来源页 4

> Empirical limits of single-round manual test patching (Section 5): Authoring 84 targeted deterministic test patches on Terminal-Bench 4.1 and DeepSWE 1.1 and evaluating them on unseen fresh rollouts from the same models shows net error reduction, yet leaves 50% to 66% of disagreements unresolved while introducing 8% to 16% new regressions.

### e15 · 1.1 Anatomy of an agent benchmark · 来源页 5

> Each task consists of a specification (task prompt), a containerized execution sandbox (environment), and a grading mechanism (benchmark verifier, backed by expert-authored reference tests, rubrics, or solutions).

### e16 · 1.1 Anatomy of an agent benchmark · 来源页 5

> Once a task clears basic hygiene, meaning the execution environment functions, the task is neither trivially solved by every model nor unsolvable by all of them, and the specification is clear enough to distinguish stronger solutions from weaker ones, the verifier carries the entire measurement burden.

### e17 · 1.1 Anatomy of an agent benchmark · 来源页 5

> Unlike container crashes or ambiguous prompts, verifier errors fail silently inside hidden test scripts and rubrics, manufacturing plausiblelooking leaderboards and +40 pp test-time scaling gains without raising any error flag.

### e18 · 2.1 Benchmarks, models, and evaluation protocol · 来源页 6

> For benchmarks with more than 100 upstream tasks, we evaluate a stratified sample of roughly 100 tasks per benchmark (and all available eligible tasks on smaller benchmarks; complete per-benchmark sampling and exclusion disclosure in Section M), totaling 1,818 evaluated tasks and 29,877 comparable harmonized Oracle rollout records across the 12 core frontier models (plus 5 additional GPT-family generations evaluated on DeepSWE 1.1 and/or Harvey LAB, and roughly 20,000 holdout and Best-of-n rollouts).

### e19 · 2.2 Constructing the reference Oracle · 来源页 6

> Specifically, our Oracle combines an agentic verification workflow with human-in-the-loop expert review, running inside each recorded task container with direct access to the workspace files, execution trace, and all official grader scripts and rubrics.

### e20 · 2.2 Constructing the reference Oracle · 来源页 6

> Across our corpus of roughly 50,000 rollouts, the official verifier and our Oracle agree on 71% of rollouts (44% mutual passes and 27% mutual fails; Figure 4).

### e21 · 2.2 Constructing the reference Oracle · 来源页 6

> Combining these strata (44% + 27% + 23% + 6% = 100%) implies roughly 94% population-level Oracle accuracy, with small residual error concentrated in the 6% low-confidence tail rather than systematic directional bias.

### e22 · 2.3 Evaluation metrics · 来源页 7

> Treating each benchmark’s verifier as a binary classifier against Oracle labels yields the four cells of the confusion matrix: True Positives (TP, valid solutions graded PASS), False Negatives (FN, valid solutions falsely graded FAIL), False Positives (FP, broken solutions falsely graded PASS), and True Negatives (TN, broken solutions graded FAIL).

### e23 · 2.4 Aggregate verifier quality · 来源页 9

> Combining Figure 2 and Figure 5 shows pervasive verifier defects across all 20 benchmarks (full per-benchmark reference table in Section A): • Pairwise rank fidelity τ (4 of 20 reach +0.80; 11 of 20 clear +0.50): Only 4 of 20 benchmarks achieve strong pairwise rank agreement (τ ≥ +0.80), and nearly half fail to clear even the permissive +0.50 bar due to false ties (erasing real separations), false wins (portraying unresolved pairs as significant), and hard flips.

### e24 · 2.4 Aggregate verifier quality · 来源页 9

> Nine fall below +0.50, and three reach zero or negative correlation with the true model order: Multi-SWE-bench (JS) (τ = +0.00), LiveCodeBench (τ = −0.03), and Harvey LAB (τ = −0.31).

### e25 · 2.5 A taxonomy of verifier failures · 来源页 10

> To diagnose the root causes behind Figure 5, we classify verifier disagreements into seven mutually exclusive failure modes: four False Negative (FN) modes summing to 100% − Recall and three False Positive (FP) modes summing to the False Discovery Proportion 100%−Precision.

### e26 · 2.5 A taxonomy of verifier failures · 来源页 10

> Across all 20 benchmarks, Hidden Method/Solution Requirements is the single largest falsenegative driver on 15 of 20 benchmarks (reaching 68.8% FN rate on WideSearch and 40.8% on SciCode).

### e27 · 2.5 A taxonomy of verifier failures · 来源页 10

> On the false-positive side, Unchecked Specs (e.g., 52.2% of benchmark passes on Harvey LAB) and Weak Unit Tests dominate, while Missing Integration Tests concentrates heavily in multi-file software engineering suites such as MaxxBench (28.3%) and DeepSWE 1.1 (20.0%).

### e28 · 2.5 A taxonomy of verifier failures · 来源页 11

> gold patches from SWE-bench Verified and SWE-bench Pro inside network-blocked containers with git history cut off at the base commit and no official test scripts mounted, we identify 21 confirmed production bugs that passed the benchmarks’ static unit tests (Section E): 19 were subsequently fixed, reverted, or security-patched upstream by project maintainers (including an authentication bypass patched as CVE-2025-27112), and 2 remain unfixed on upstream main.

### e29 · 3.1 Aggregate Precision and Recall · 来源页 11

> For any model i, let pofficial (i) and poracle (i) denote its Official-verifier and Oracle pass rates, and let Ri and Pi denote the verifier’s Recall and Precision on model i’s rollouts.

### e30 · 3.1 Aggregate Precision and Recall · 来源页 12

> The Recall-to-Precision ratio Ri /Pi therefore acts as a direct score multiplier: Ri /Pi > 1 inflates a model’s reported score (false positives outweigh false negatives), Ri /Pi < 1 penalizes it (false negatives outweigh false positives), and if Ri /Pi is constant across models, every score rescales identically without changing a single rank.

### e31 · 3.1 Aggregate Precision and Recall · 来源页 12

> On MaxxBench (37.3% Precision, τ = +0.71), weak unit tests (26.1% of official passes) and missing integration tests (28.3%) admit broken patches across the entire field, inflating all 12 models with 0 hard flips; on Terminal-Bench 4.1 (70.7% Recall, τ = +0.89), brittle harnesses and overspecified tests reject valid work across the field, depressing 11 of 12 models with 0 hard flips (Tables 5 and 29).

### e32 · 3.2 Artificial score ceilings · 来源页 12

> On the same 100 LiveCodeBench tasks, GPT-6.2 Astra and Claude Fable 5.2 both achieve 100% Oracle accuracy, yet receive 68% and 96% official credit, respectively.

### e33 · 3.2 Artificial score ceilings · 来源页 12

> LiveCodeBench (11-spot drop): Despite the highest Precision (98.2%) and strong Recall (89.7%) among all 20 benchmarks, 100%-accurate GPT-6.2 Astra drops from tied for 1st under the Oracle (alongside 100%-accurate GPT-6.2 Sol) to 12th under the benchmark verifier (68% Recall), and GPT-6.2 Sol drops to 11th.

### e34 · 3.2 Artificial score ceilings · 来源页 12

> SWE-bench Pro (9-spot drop): Despite 85.1% Precision and 97.3% Recall, false passes erase 37 of 43 Oracle-separated model pairs (τ = +0.29), inflating Qwen4 Max to 1st under the benchmark

### e35 · 3.2 Artificial score ceilings · 来源页 13

> SpreadsheetBench 2 (8-spot drop): Rigid formatting assertions reject over 70% of valid workbooks from Claude Fable 5.2 (9th Benchmark vs. 1st Oracle) and GPT-6.2 Astra (8th Benchmark vs. 2nd Oracle), while false passes inflate DeepSeek V4.1 Flash (4th Benchmark vs. 12th Oracle) and Kimi K3.1 Pro (1st Benchmark vs. 6th Oracle).

### e36 · 3.2 Artificial score ceilings · 来源页 13

> By contrast, GPT-6.2 Astra (−6.0 pp, 95% task-clustered CI [−8.2, −3.8]) and GPT-6.2 Sol (−6.7 pp, [−8.8, −4.5]) remain sharply penalized even on identical solved tasks, and significant offsets persist after excluding both LiveCodeBench and Harvey LAB (−3.8 pp for Astra; −5.1 pp for Sol).

### e37 · 3.2 Artificial score ceilings · 来源页 13

> What the fixed-effects decomposition does establish is that official verifiers are not model-neutral: even on identical valid solutions, they reward conformity to unstated harness and rubric conventions alongside genuine capability.

### e38 · 3.3.1 Case 1: Terminal-Bench 4.1 · 来源页 14

> Patching only the tests/ scripts on 27 tasks (TB 4.1-patched) lifts the 12-model mean pass rate from 44% to 54% (Figure 8), raises paired Recall from 71% to 80% while lowering paired Precision from 91% to 87% (Figure 17 in Section H), and moves GPT-6.2 Sol from 6th under the unpatched verifier (52%) to 2nd on TB 4.1-patched (73%, matching its 2nd-place Oracle rank at 77%), aligning with independent reviews (Preference Model, 2026).

### e39 · 3.3.2 Case 2: DeepSWE 1.1 · 来源页 15

> Spanning Go, Rust, TypeScript, and Python repositories (Table 4), its sparse unit tests yield only 54% Precision (85% Recall).

### e40 · 3.3.2 Case 2: DeepSWE 1.1 · 来源页 15

> In a controlled single-rep comparison of six GPT generations on 101 shared tasks, authoring 57 targeted test patches pulls earlier generations down (−7 to −11 pp), lifts frontier models (+5 to +6 pp), restores GPT-6.2 Sol above GPT-6.1 Sol, and widens generational separation (+28 pp to +41 pp, moving toward the Oracle spread of 10% to 66%).

### e41 · 3.3.3 Case 3: Harvey LAB · 来源页 15

> On Harvey LAB (Tables 4 and 31 and Figure 10), the All-Pass rubric grader achieves 40% Precision, 30% Recall, and the lowest ranking fidelity in our study (τ = −0.31 across the 12 core models), 15

### e42 · 3.3.3 Case 3: Harvey LAB · 来源页 16

> Under the All-Pass rubric grader across all 17 evaluated models, the top four Oracle models drop by 7 to 10 positions: GPT-6.3 Astra falls from 1st (92% Oracle) to 10th (15% Benchmark), GPT-6.2 Astra from 2nd (82%) to 12th (13%), GPT-6.2 Sol from 3rd (69%) to 13th (11%), and GPT-6.1 Sol from 4th (61%) to 11th (13%), while lower-scoring models (Gemini 4 Neon, Muse Wonder, and Grok 4.7) occupy the top three reported spots.

### e43 · 3.3.3 Case 3: Harvey LAB · 来源页 16

> Reviewing the 101 of 105 tasks where the benchmark verifier and Oracle disagreed directly against federal and state statutes, regulations, and SEC filings confirms that upstream rubric or corpus defects drive 86% of false positives and 76% of false negatives (only 3% to 5% stem from harness or LLM-judge artifacts).

### e44 · 3.4 Apparent saturation · 来源页 17

> Eight benchmarks already exceed 91% Oracle accuracy for the top model, yet seven of those eight retain substantial discriminative power: AutomationBench spans 58 pp, SciCode spans 60 pp, OfficeQA Pro spans 45 pp, Terminal-Bench-fn spans 43 pp, SWE-bench Verified spans 28 pp (τ = +0.89), SWE-bench Pro spans 22 pp (43 Oracle-separated pairs), and LAB-Bench2 spans 58 pp.

### e45 · 3.4 Apparent saturation · 来源页 18

> False saturation via weak-test compression: On SWE-bench Pro, false passes inflate weaker models above 90%, compressing an Oracle spread of 22 pp (72.5% to 94%) into a measured spread of 7 pp (91% to 97.5%) and erasing 37 of 43 Oracle-separated pairs.

### e46 · 3.4 Apparent saturation · 来源页 18

> False non-saturation via low-Recall ceilings: On SciCode (98% Oracle max vs. 58% Benchmark max) and Agents’ Last Exam (89% vs. 39%), brittle graders make high-scoring benchmarks appear largely unsolved; similar low-Recall suppression affects SpreadsheetBench 2 (87% vs. 33%), Harvey LAB (82% vs. 34%), and WideSearch (66% vs. 16%).

### e47 · 3.4 Apparent saturation · 来源页 19

> Benchmark verifiers corrupt the Cost-vs.-Performance Pareto frontier.

### e48 · 4 Optimization under imperfect verifiers · 来源页 20

> Across DeepSWE 1.1, Harvey LAB, and Terminal-Bench 4.1, self-scored benchmark pass rates jump by +13 to +15 pp at Best-of-5 (and up to +41 pp at n = 32), yet actual Oracle accuracy rises by only +4 pp on DeepSWE 1.1 (vs.

### e49 · 4.1 Experimental setup · 来源页 20

> We study Best-of-n sampling for two reasons: it is a primary test-time scaling method in practice, and because it is asymptotically equivalent to KL-constrained reinforcement learning at KL ≈ log n − (n − 1)/n, it provides a controlled empirical testbed for measuring how verifier errors behave under optimization without confounding training dynamics.

### e50 · 4.1 Experimental setup · 来源页 21

> The gap between (1) and (2) is the Goodhart mirage (reported proxy gains that are false passes), while the gap between (3) and (2) measures valid solutions the model already found that the proxy reward failed to select.

### e51 · 4.2 Asymptotic Precision bounds · 来源页 22

> Unlike explicit reward hacking against shared sandboxes or test hooks (METR, 2025; Wang et al., 2026a), Figure 15 shows that ordinary frontier models trigger a Goodhart mirage simply because static tests fail to catch broken edge cases.

### e52 · 4.2 Asymptotic Precision bounds · 来源页 22

> While we do not run online RL experiments in this report, these two mechanisms suggest a direct implication for reinforcement learning (Huang et al., 2025; Xu et al., 2025): false passes reward broken trajectories, while false rejections raise sample complexity by 1/R and shift the rewarded distribution away from valid base-model modes.

### e53 · 5.1 Generalization limits of manual test patching · 来源页 23

> To measure how well manual test patching generalizes, we authored 84 targeted deterministic testfile patches across Terminal-Bench 4.1 and DeepSWE 1.1, froze the patch branch, and re-graded a fresh holdout cohort generated by the same five frontier models (mirroring concerns raised by Yu et al., 2026; Harvey LAB was excluded as rubric-graded).

### e54 · 5.1 Generalization limits · 来源页 23

> On fresh rollouts, patches resolve 34% to 50% of disagreements, leave 50% to 66% unresolved, and introduce 8% to 16% new regressions.

### e55 · 5.2 Limits of post-hoc statistical debiasing · 来源页 24

> In Section O, we introduce Shrinkage PPI++, which regularizes pooled-λ PPI++ toward naive replacement to dampen small-sample variance spikes while lifting inverted Harvey LAB from pairwise rank fidelity τ = −0.31 to +0.61 with 5% adjudication (and +0.87 at 20%), lifting noisy DeepSWE 1.1 from +0.54 to +0.87 at 20%, and converging smoothly to +1.00 across all three verifier regimes.

### e56 · 5.2 Limits of post-hoc statistical debiasing · 来源页 24

> Crucially, however, statistical debiasing cannot repair rollout-level selection in Best-of-n sampling or online reinforcement learning (Section 4), for two distinct reasons.

### e57 · 5.3 Task-layer vs. verifier-layer repair · 来源页 24

> A major practical advantage of verifier-layer repair is that existing agent rollouts can be re-graded directly without regenerating expensive trajectories, whereas rewriting task prompts or environments invalidates prior rollouts and requires re-running every evaluated model

### e58 · 7 Discussion, implications, and limitations · 来源页 27

> Our study of roughly 50,000 rollouts across 20 frontier benchmarks shows that benchmark verifiers are a first-order source of evaluation and selection error.

### e59 · 7 Discussion · 来源页 27

> Do not retire seemingly saturated tasks or benchmarks without validating verifier Precision: It is now common practice to retire individual tasks or entire benchmarks once frontier models appear to pass them consistently.

### e60 · 7 Discussion · 来源页 27

> Evaluate adaptive and agentic verification methods: Just as solving open-ended tasks required moving from static scripts to tool-using agents, verifying open-ended agent work motivates evaluating adaptive, sandbox-aware agentic verifiers (Zhuge et al., 2024; Fidian, 2026a) alongside stronger deterministic test suites.

### e61 · 7 Discussion, implications, and limitations · 来源页 27

> First, our offline reference Oracle is calibrated through multi-round sandboxed review and human expert judgments, and like any large-scale evaluation may retain residual labeling error; because Oracle review escalates primarily on verifier disagreements, correlated errors where both the official grader and offline Oracle err in the same direction could remain undetected without random-sample human reviews of agreeing rollouts.

### e62 · 7 Discussion · 来源页 28

> Third, our Best-of-n experiments directly measure test-time selection rather than online RL training; extending these measurements to full online RL training runs remains important future work.

## 相关论文

- [fantastic-bugs](../fantastic-bugs/README.md)：都从测量学出发审计既有 Agent 基准的系统性缺陷：Fantastic Bugs 分析任务与信号层面的 bug 并给出修订，The Goodhart Mirage 则把官方 verifier 本身作为一阶误差源，用 Precision/Recall/τ 量化误判及其对榜单与优化的连锁影响。
- [agentsuite](../agentsuite/README.md)：都关心 Agent 评测效度与可定位诊断：AgentSuite 在任务生成后按用户/环境/真值/评测四组件审计基准，The Goodhart Mirage 固定 prompt 与沙箱、只重判评分信号，给出七类 verifier 失败模式与统计去偏边界。
- [ard-review](../ard-review/README.md)：同属评测指标效度研究：ARD-Review 检视 AI 审稿基准的评分维度与评分器偏差，The Goodhart Mirage 则在 20 个 Agent 基准上量化评分器误判如何排反模型次序，并在 Best-of-n 下放大成 Goodhart 幻象。
