# When AI Analysts Disagree: Agentic Multiverse Analysis and the Robustness of Empirical Research

先让 150 个 AI 分析 agent 复现「非标准误差」，再提出分工隔离、事前筛选 fork 的 Agentic Multiverse Analysis（AMA），在 10 篇管理学顶刊实证论文的 1,755 个规格估计上量化结论存活率。

- 作者：Ruijiang Gao, Steven Chong Xiao
- 年份：2026 · 类型：framework
- 主题：AI4S Agent 评测
- [原文](https://arxiv.org/pdf/2611.25198v1) · 收录：2026-12-29 · 更新：2026-12-29

- 子类：评测方法与有效性 / 过程评价与失败诊断

归类依据（知识库分析）：研究 AI 分析者作为经验研究评测与复核工具的可靠性：检验 AI peer review 与示范样本暴露是否收敛分歧，并提出多 agent 分工、有效性 rubric 与产物闸门的稳健性评测框架，属于评测方法与过程有效性。

## 研究问题

在观测数据上做实证研究，几乎总要穿过几十个看似都说得通的分析岔路（fork）：用哪个指标、怎么构造样本、固定效应怎么设、标准误在哪一层聚类。读者在论文里往往只看得到作者走的那一条路。人类多分析者实验反复证明这种分歧真实且巨大：29 个团队分析同一份足球数据在量级和显著性上分歧，73 个团队检验同一社会政策假设连符号都不一致，164 个金融团队在同一数据上检验 6 个市场质量假设得到的跨团队离散度（Menkveld et al. 称之为 nonstandard errors，NSE）堪比单次分析内部的统计不确定性。直接对策是 multiverse / specification curve 分析，把可辩护的替代路径都算一遍，但人力成本极高——Menkveld et al. (2024) 的分析动用了 343 名研究者和约 27 人年的工作量，大多数团队负担不起。作者因此问两个问题：AI 分析者会不会天然收敛到唯一最优设定而消灭 NSE？如果不能，能不能用 agent 把「一张结论敏感性地图」的成本压到普通团队也能日常使用的水平？

证据：e3, e4, e1

## 原有做法与缺口

既有的 many-analyst 研究用人来换多样性，成本按人年计；multiverse 研究需要研究者自己把分支穷举并逐一辩护。新兴的 LLM 多分析者工作（如 Bertran et al., 2026）让一群 LLM 分析者在固定数据上各自跑分析再筛有效性，其 multiverse 是从分析者运行中**抽样**得到的，分支发现伴随大量重复劳动。本文 pilot 也证实：把更多独立 AI 分析者跑一遍确实产生多样性，但大量算力花在重复发现同一批 fork 上，且 AI 探索的分支范围比人类窄（150 个 agent 全部选 OLS 趋势回归，人类团队中占 58% 的 relative-change 范式完全没出现）。另一条看似省事的路线——用 AI peer review 挑出「最好的 fork」或让 agent 参考高分范文修改——在实践中失效：AI 评审几乎不收敛分歧，示范样本反而诱发模仿。与并发工作相比，AMA 的差异在于：由独立 agent **一次性枚举**候选 fork 空间，并在看到任何估计值之前用 Simonsohn et al. (2020) 的有效性准则做事前筛选。

证据：e4, e10, e15, e28

## 核心方法

AMA 接收一篇已发表论文的 replication package（数据、代码与 headline 结论），用 1 个运行前 config 起草 agent + 7 个运行中 agent、4 道闸门组成流水线，核心原则是「没有任何 agent 检查自己的工作」：

1. **Step C / Step 0（配置与复现，闸门 G0）**：config 文件固定 headline 估计目标（惯例取主表第一列）与结论表述，开跑前由人审阅——作者承认「哪个估计算 headline 本身就是判断」。复现 agent 运行、翻译或重写原包分析；G0 形式阈值是系数偏差 15% 以内，但十篇主实验**完全不跑 Stata**，全部用 Python 或 R 独立重写，实测偏差基本落在发表小数位的舍入级别（原包无结果日志时用作者代码在随附数据上的输出作锚点）。
2. **Step 1（Brainstorm 枚举 fork）**：由一个高能力 agent 读取设计、原始数据与代码，直接列出 fork 空间（样本构造、处理/结果定义、估计量、固定效应、时间窗口等），每个选项必须落到包内具体变量或文件；它**不做有效性判断**（prompt 原文：'a separate auditor judges. Do NOT assess validity.'）。十篇共枚举 138–266 个选项/篇、覆盖 10–28 个决策维度。
3. **Step 2（独立 Fork Auditor 有效性审查，闸门 G2）**：按固定 rubric 把 Simonsohn et al. (2020) 三条件操作化为 S1 construct consistency（构念一致，改 estimand 的选项标为不同 estimand 不计入存活）、S2 statistical validity（估计与推断适配设计；低于 assignment 层级聚类、控制处理后变量、拿已处理个体当对照判 invalid）、S3 non-redundancy（代数等价合并）。每个选项判 `valid` / `questionable`（保留但标记）/ `invalid`（剔除并记理由）并附一句话理由与文献依据，**对论文自己的 headline 选择用同样严厉的标准**。随后 auditor 选出 4–8 个最关键维度的笛卡尔积（100–250 格），其余维度固定在有依据的默认值，并在**任何估计产生之前**指定约束性的推断方法（如 assignment-level clustering、few-cluster wild bootstrap、randomization inference、异质性稳健 DiD），同时声明必须随 headline 一起披露的安慰剂等诊断。G2 由脚本检查覆盖率与推断书面指定。
4. **Step 3 / Step 4（确定性实现与代码审查，闸门 G4）**：实现 agent 把网格写成确定性脚本，输出每格的估计、标准误与指定推断下的 $p$ 值；独立审查 agent 对照原始数据与 fork 定义逐行查代码，按 `blocker` / `major` / `minor` 分级并独立重算 3 个随机格核对。发现 blocker 就打回修改并重审，直到 0 个未解决 blocker 才能读结果。十篇审查共记录 5 个 blocker 级与 41 个 major 发现，每篇只需 0 或 1 轮修复，全部在阅读结果前解决或书面反驳。
5. **Step 5 / Step 6（作者论述对照与报告，闸门 G6）**：评论 agent 在原文与公开网页中找作者对每个关键 fork 的原话（逐字引用并标位置，找不到记 `silent`），分类为已预见并辩护/部分预见/披露但弱化/沉默/被数据反驳，并在包数据上复算论文声称的稳健性检验；报告 agent 汇总报告，**每个数字必须由已审计脚本生成，手工誊写数字会直接挂掉 G6**。编排器按固定顺序 `C, 0, 1, 2, 3, 4, 5, 6` 启动独立 session 并把关闸门——作者也坦承部分检查仍需独立 agent 裁决，artifact-based verification 不等于 deterministic verification。

核心度量（Section 4.3）是结论存活三件套：**sign 一致率**（与发表同号的有效规格占比）、**survival 率**（同号且在指定推断下 $p<0.05$ 的占比）、以及每个 fork 的 **invalidation rate**（该 fork 各选项下存活率的极差，单位百分点）。附录 E 进一步把不稳健拆成五个轴：符号、量级（cell/published 比值中位数 [IQR]）、显著性、识别诊断（安慰剂/平衡性）、estimand 依赖。

证据：e7, e21, e22, e23, e24, e25, e26, e27, e65, e28, e29, e63, e68, e69, e70, e72, e73, e74

## 一个具体例子

**Pilot（侦察实验）像一部微缩版「AI 分析者社会学」**：150 个 Claude Code agent（100 个 Sonnet 4.6、50 个 Opus 4.6）在隔离的 Singularity 容器里独立分析同一份 SPY 2015–2024 毫秒级 NYSE TAQ 数据（2,516 个交易日、约 66 GB、70 亿行；只读挂载，因为试跑时发现不隔离 agent 会偷看并复制彼此输出），各自检验 6 个市场质量假设。以 H1（市场效率）为例：同一数据下，选自相关系数（AC）族还是方差比（VR）族是第一道 fork；更细的是纯计算选择——AC 族内取绝对值还是带符号值，把估计中位数从 +1.6%/年推到 −0.6%/年，直接翻号。成交量假设里选成交额得到 +6.1%/年、选成交股数得到 −4.6%/年。六条假设的 Stage-1 IQR 介于 0.43 到 10.69%/年，跨 agent IQR 是单个 agent 标准误的 0.6–15 倍（6 条中 4 条超过 3 倍），且交易量假设上 100% 的估计 $p<0.05$ 却分裂在正负两侧——分歧来自分析选择而非抽样噪声。分歧又高度集中：单一主导 fork 的虚拟变量单变量 $R^2$ 最高达 0.95（H4 美元成交额 vs 股数），固定主导 fork 后多数假设臂内 IQR 大幅收窄。同时模型家族有稳定「实证风格」：87% 的 Sonnet 选 AC 测度，100% 的 Opus 选方差比；Anderson–Darling 检验在全部 6 条假设上拒绝两模型分布相等（$p\le0.001$）。

**三阶段走向揭示了 AMA 为什么要「隔离职责」**：Stage 2 让每篇报告接受 2 个独立 AI 评审（0–10 分打分 + 书面意见）后修改，42% 的 agent 更换了测度、44% 移动估计超过 0.5%/年，但六条假设的 IQR 变化全部不到 11%——移动方向是随机的：H1 向中位数靠拢 39%、远离 43%；六条合并向中位数移动 28%、远离 36%。Stage 3 把平均分最高的 5 篇示范报告发给 agent 看，收敛果真发生了（收敛测度族内 IQR 暴跌 80–99%），但机制是模仿而非理解：H1 中 71% 原本用 AC 的 agent 改投示范文偏好的 VR（占全体 41%）；H4 中 87% 的美元成交额 agent 改成股数、同时 68% 的股数 agent 改成美元成交额——近乎随机的大换血，毫无分析理由。作者据此判断：让 agent 互看结论容易「因错误的理由达成一致」（与谄媚文献一致）。跨厂商检查（35 个完成的 OpenAI Codex agent，gpt-5.2-codex / gpt-5.3-codex）复现了同一 fork 分类学（如 H3 交易权重把中位数劈成 +6.0 与 +2.3），但 34/35 的 Codex 选成交股数（Claude 只有 60/150），把成交量 IQR 从 10.7 压到 1.7%/年，说明分歧结构跨厂商稳定、离散幅度依赖模型。

**单篇案例（Paper A 与 Paper J）展示 AMA 如何改变结论本身**：Paper A 是时间断点（RD in time）设计，有效网格 216 个规格（去重后 191 个不同估计）**全部为正**，位移 cutoff 置换检验整条曲线联合显著（中位数 $p=0.035$、正显著占比 $p=0.006$，而代码审查前原位移窗口下是 $p=0.09/0.12$）；但论文把若干处理后变量放进控制集，其中两个在 cutoff 处连续性检验不过（$p=0.046, 0.048$），被 validator 判 headline 无效；去掉控制后去重中位估计只剩原文的 0.50 倍 [IQR 0.42–0.85]，且 58% 用发表结果定义的去重格 $p<0.05$，换替代结果定义只剩 2%——作者总结为「设计站得住、方向一致、可辩护量级约为发表值的一半」。Paper J 反过来演示了为什么不能只看 survival：47%（91/192）规格显著为正，看似稳健，但其中 90 个过不了处理前安慰剂（在处理前就出现「效应」）；作者重新分配实验的无效应模拟在原设定下平均也高达报告估计的约 4/5，饱和固定效应后估计缩水约 40% 且远不显著。唯一在安慰剂上表现好的 within-unit 设计修复样本后估计接近 0（$p=0.76$，96 格仅 1 格存活）。此外 invalidation rate 的例子很直观：某论文用发表结果定义时 58% 规格存活、换替代定义只有 2%，该 fork 的 invalidation rate 就是 56 个百分点。

证据：e5, e6, e11, e12, e13, e14, e15, e16, e17, e18, e19, e20, e30, e66, e67

## 输入与产出

**输入**：一篇非实验（含准随机自然实验）实证论文的 replication package（分析数据、多为 Stata 的估计代码、README，部分需从公开原始记录重建结果变量）；外加运行前由 config agent 起草、经人审阅的 `config.yaml`（论文身份、一句话因果问题、headline 估计及精确表格位置、2–4 句设计描述、作者自己的 `dimension:option` 选择、可读数据路径与已知坑、解释器路径与 16 GB 内存上限）。

**产出**：(i) 经 G0 核验的原估计复现（十篇全部通过，实测精度见表 D1，例如线性项精确到 7 位有效数字、其余多在 4 位小数或舍入级一致）；(ii) 经验证的有效性筛选规格网格及每格估计、SE、指定推断 $p$ 值（十篇共枚举 1,857 个 fork 选项：952 判 valid、624 判 questionable 保留并标记、281 判 invalid 剔除，10 张网格合计 1,755 个规格估计，单篇 96–243 格不等）；(iii) 结论存活分析（sign、survival、各 fork invalidation rate，附录 E 再拆成符号/量级/显著性/识别诊断/estimand 五轴）；(iv) 与作者原文论述逐条对照的评论（含逐字引文与 `claim-contradicted-by-data` 等分类）。所有中间产物（配置、网格 CSV、审查意见、修复日志）都是独立可检查的文件，报告内数字全部脚本生成。

证据：e21, e22, e23, e24, e27, e36, e68

## 关键结果与实验条件

**总体图景（Table 1、Table 3）**：10 篇来自某管理学顶刊超过 400 个复现包的实证研究（涵盖 IS、金融、应用经济；设计含 RD、DiD+RD、匹配 DiD、面板 DiD、交错 DiD、三重差分、随机分配+IV），全部通过复现检查。有效规格宇宙中的结论存活率从完全一致（100% sign）到 0% 都有，且 **sign 一致率系统性地高于 survival 率**：A（sign 100% / survive 30%，无控制后量级减半）、B（72% / 9%，243 格仅 22 格存活，但第二识别策略 RD 腿稳健）、C（95% / 3%，176 格中位数约为原文 1.2 倍，仅显著性垮掉）、D（两个结果 99%/40% sign、78%/7% survive）、E（22% / 0%，108 个有效信息格中 78% 反向）、F（核心结果 67% / 67% 稳健，次级冲击腿 68% sign / 20% survive 较弱）、G（95% / 17%，方向稳而显著性边际）、H（77% / 0%，180 格随机化推断最小 $p=0.12$）、I（64% / 10%，效应缩到原文约 1/4–1/3）、J（93% / 47% 但 91 个存活格里 90 个败给处理前安慰剂）。在 8 篇有存活格的论文中，最关键单一 fork 的 invalidation rate 为 15–93 个百分点，即至少有一个分析选择能把存活率推动 15 个点以上。

**失败机制高度集中在「推断层级」「样本/对照构造」与「处理前诊断」三类**（附录 E 五轴拆解很关键）：
- **推断层级改变 $p$ 值而非点估计方向**：Paper C 论文在低于处理分配的地理层级聚类，validator 按 Abadie et al. (2023) 判其无效并改用 assignment 层级推断，原文自身设定从 $p<0.001$ 变成聚类 $p=0.150$、随机化推断 $p=0.305$；176 格点估计中位数却是原文的 1.2 倍（单位可比格 1.27），仅 8 格反向且全来自未匹配样本。Paper B 把聚类上移到分配层级后 headline $p$ 从 <0.05 升到约 0.1，但 72% 规格保留方向、反向格最小 $p=0.20$，真正稳的是作者第二条 RD 识别策略（带宽敏感性下区间几乎总排除原假设，作为佐证位于主网格外）。Paper G 原文在 wild bootstrap 下 $p=0.033$，修正样本清洗规则后 wild bootstrap $p$ 移到 0.051–0.098，而常规 CRV1 下仍在 0.020–0.047——5% 边界判决对推断选择本身极度敏感。
- **已处理个体当对照与选择偏差（Paper E）**：108 个有效信息格中 78% 符号与发表相反、0 格按发表方向显著；分解表明原系数全部来自与「已接受处理」个体的比较，剔除后干净转换者比较给出反向符号，Callaway–Sant’Anna (2021) 估计量 99% 规格反向。论文自称剔除部分处理簇结果相似，复算后估计却跌到近零且失去显著性。少簇下推断本身也分叉：指定 wild cluster bootstrap 给出 $p=0.15$，三种随机化方案把 $p$ 夹在 0.0015（反保守受限方案）、0.025（分层中间值）与 0.33（保守宽方案）之间，但在 108 个信息格内三种方案下均无发表方向显著格，所以 Table 3 的 0 不依赖选哪一套方案。
- **Paper H 与 Paper D**：H 在指定随机化推断下 180 格无一显著（最小 $p=0.120$，原设定 $p=0.229$），而作者用的 wild bootstrap 在 5% 显著（换用该推断的另一模型给出 38% survival）；论文固定效应未吸收单元格内既有组间差异，无效应重抽分配下原设定平均估计达报告的约 4/5。D 的第一结果稳（96 格 99% 同号、75 格在前期安慰剂 cutoff 随机化推断下显著），第二结果仅 7/96 存活且依赖一个条件于处理后选择的子样本（附录 E 还指出条件效应区间估计从不排除 0）。
- **Paper I 的事前趋势**：复现完全精确，但处理组与对照组存在接近发表效应量级的事前差异趋势，且对照组在处理前后构成变化；所有格强加组×时间趋势控制后（159 个去重估计、表 3 计 168 格），量级缩到原文 1/4–1/3、$p$ 在 0.075–0.25 之间，64% 同号、10% 存活、无反向显著格。

**作者自己说了什么（Section 5.8）三种模式**：第一，**沉默**——聚类层级、已处理对照、样本清洗规则、估计量、选择子样本、对照池等最能掀翻结论的 fork 往往原文几乎不讨论。第二，**明确稳健性声明在复现数据上不成立，共 5/10 篇**——3 篇声称某选择不影响结果但数据不支持（如声称按分配层级聚类不改变结果，实际所有 headline 设定失去显著性；剔除处理簇估计归零；替代结果定义下稳健性不成立），另 1 篇估计量标准诊断被包输出反驳，最后 1 篇发表诊断表与 headline 过程产出的样本对不上且用论文公式重算远更不利。第三，**作者明确解释过理由的选择往往经得起检验**——Paper A 的 cutoff、Paper F 偏好的函数形式（该形式下结果全程稳健）、Paper J 讨论的坏控制问题（不含这些控制的报告值与复算一致）都得到支持。

**跨模型复核（gpt-5.6-sol 完整重跑 + gpt-6-astra 单测 Step 2）**：第二厂商 OpenAI `gpt-5.6-sol`（Codex CLI，medium reasoning，沙箱内有授权 Stata）盲跑全部十篇，复现锚点全过、代码审查闸门全过。334 个手工配对 fork 选项上两边结论一致 221 个（66%，17 处 valid/invalid 完全反转），单篇一致率从 I 的 45% 到 B 的 88%；分层看，估计机制层一致率 74%，而「测什么、对谁测」层只有 60%（表 G1 数字）。底线判决 10 篇中 6 篇一致（B、C、E、F、G、J）。4 处分歧中 3 处（A、D、H）不是估计值不一致，而是 Step 2 指定的 headline 推断方法不同（例如 A 两边符号结论一致，厂商用更严的 null-imposed moving-block bootstrap 读出 0/30 存活 vs 原文 30%；H 厂商指定 wild cluster bootstrap 读出 38% 存活）；第 4 处（I）来自 fork 空间遗漏——对方根本没提出主网格每格都强加的组×时间趋势控制，读出 46% 存活（主实验 10%），作者观察到漏掉的臂都让地图更宽容而非更严苛，因此建议实践中合并多个模型提出的 fork。Stata 可用并未改变主要定性结论（第二厂商仅 5 篇复现、2 篇网格用了 Stata）。再用第三个最新模型 `gpt-6-astra` 单独重跑 4 篇的 Step 2：在教科书答案明确的 B（聚类层级）上三方完全一致；在推断方案有竞争的 A、D、H 上三方分裂，且最新模型最保守（A 拒绝任何列举方法授权 headline $p$，D 认为分配单元太少任何 $p$ 都无意义，H 改用厂商的 wild bootstrap 并把精确随机化检验判为 questionable）。

证据：e8, e9, e35, e36, e37, e38, e39, e40, e41, e42, e43, e44, e45, e46, e47, e48, e49, e50, e51, e52, e53, e54, e55, e56, e75, e76

## 主要贡献

1. **大规模实证刻画 AI 分析者的分歧结构**：以人类经典 many-analyst 研究为参照（164 团队 27 人年 vs 150 agent 450 次运行约 25 小时），首次在同规模上证明 AI coding agent 像人类一样产生 NSE，且分歧集中在少数可命名 fork、模型家族有稳定实证偏好、AI peer review 无法消除 NSE、示范样本通过模仿而非推理促成收敛。这与 Huang et al. (2026) 等并发工作在方向上一致，并补充了评审/示范暴露三阶段证据。
2. **提出可复用的 AMA 多智能体框架**：把「枚举」与「裁决」分离——单个高能力 agent 枚举 fork 空间、独立 auditor 按 Simonsohn 三条件与固定 rubric 在**看到估计值之前**筛除无效分支并指定推断方法、确定性脚本执行网格、独立代码审查闸门做 blocker 阻断回修、报告数字强制由脚本生成。相比每次从分析者总体重复抽样跑 450 次，每篇只需 8 个 session（加运行前 config 共 8 个角色环节）就能显式展开并检验分析空间。
3. **在真实顶刊复现包上演示「稳健性地图」的双重价值**：不仅能发现脆弱性（5/10 篇原文明确稳健性声明不被自家数据支持；Paper E、H 等在有效宇宙中是少数派），也能给好论文提供更强背书（Paper A 全 216 格同号 + 联合置换显著；Paper B 把证据权重定位到更稳的第二识别策略；Paper F 核心结果稳健）。附录 E 的五轴拆解（符号/量级/显著性/识别诊断/estimand）说明单看 $p<0.05$ 存活率会误判 Paper J 与 Paper D 这类论文。
4. **对作者、期刊与 AI 辅助审稿给出具体制度设计**：投稿前自愿压力测试、把复制包升级为随计量方法演进可重算的「living artifact」稳健性地图、编辑侧与审稿报告并行的 editor-initiated assessment（先验复现，再给审稿人挑出少数真正左右结论的 fork），定位为**可争议的决策支持证据**而非自动录用/拒稿裁决。

证据：e1, e5, e7, e10, e28, e57, e58

## 局限与适用边界

1. **样本小且非随机，不能外推论文脆弱率**：10 篇来自单一期刊 >400 个复现包，其中 3 篇是项目早期管线搭建期手挑的、5 篇是某一年非实验论文固定种子随机抽的、2 篇为 IS 焦点刻意选的；没有随机代表性，存活率分布不能解释为整个档案库甚至已发表文献的稳健/脆弱比例。作者也明确说，标定 AMA 在已知稳健/已知脆弱案例上的误报率还需要更大的基准。
2. **survival 是描述性比例而非正式统计检验**：不做多重性校正（网格里多格相近也只算一票），低存活率既可能是真实的规格敏感性，也可能是统计功效不足；因此必须同时看 sign 一致率、量级分布和识别诊断。并且结论继承枚举出的 fork 空间——没被任何 agent 提出的分支不投票（跨厂商案例中漏掉趋势控制直接把 I 的存活率从 10% 抬到 46%）。
3. **fork 空间与推断指定都依赖模型，推断层最不稳定**：pilot 显示模型家族有稳定风格偏好，agent 探索的范式比人类窄；跨厂商选项一致率 66%（「测什么对谁测」仅 60%），3 模型在 4 篇上比较时，凡存在多个可辩护推断方案处判决就分裂，最新模型两次干脆不授权任何 headline $p$。rubric 约束但不能消除 fork 裁决的主观性。
4. **人工指定与门禁并非完全机械化**：headline 目标与结论表述由人审 config 时锁定（惯例取主表第一列），本身就是关键判断；部分闸门仍需独立 LLM 比较产物或裁决问题是否解决，不等于确定性形式验证；代码审查虽抓到 5 个 blocker 与 41 个 major（含把无效置换伪装成随机化检验、真效应污染的安慰剂），但并不能保证抓尽所有实现错误。
5. **数据、构念与记忆污染边界**：只能评估包内数据和文档可观测的选择，无法还原未记录的数据采集决策、证明测度的构念效度或判定设计之外的因果效应；模型知识截止晚于被审论文发表，原则上存在背过原文内容的污染可能（作者论证要求检查的是原论文里不存在的替代 fork，故实际风险低）。跨厂商/跨模型复现只能覆盖被提出的维度，配置、网格和逐篇报告为匿名保密而未公开。
6. **解释与伦理治理边界**：存活率低或版本间分析变化不等于选择性报告，更不能推断作者意图；公开点名评估对象或发布逐篇报告前必须给原作者审阅、纠错和答辩机会。作者把 AMA 明确限定为可争议的稳健性证据，最终判断留给研究者、审稿人和编辑。

证据：e31, e33, e71, e34, e38, e40, e59, e60, e61, e62, e64, e75

## 成本与复现条件

**Pilot 成本**：总计 $1,558、约 25 小时墙钟（12 路并行），共 450 次 agent-stage 运行（Stage 1 中位 $3.17/agent、中位 53 分钟）；每个 agent 在 Singularity 容器内配 40 GB RAM、6 CPU、每阶段 $20 预算上限（153 个启动、150 个产出可分析结果，2 个触预算上限、1 个无输出）。

**AMA 成本**：十篇主实验共 **$553**，单篇 **$28–$96，中位数 $56**（按列表价折算 token 用量）；单篇主动 agent 时间 **2.0–4.9 小时（中位 3.2 小时）**，从首个 session 到最后一个 session 的中位历时 2.6 小时（一篇因实现审查等待长网格执行而历时 12.8 小时）。每篇 8 个 session，模型分工（附录 A）：检查与判断类角色（fork brainstorm、fork validation、implementation review、author commentary）跑 **Claude Opus 5**（图 4 中 frontier），生成类角色（reproduction、grid implementation、report assembly）跑 **Claude Fable 5**（图 4 中 efficient）；pilot 用 Sonnet 4.6 / Opus 4.6（2026 年 3 月），跨厂商复核用 OpenAI Codex CLI 0.152.1 + `gpt-5.6-sol`，第三模型验证用 `gpt-6-astra`（Codex CLI 0.153.4）。

**运行环境与开源性**：CPU-only 高校 Slurm HPC 集群；网格执行内存上限 16 GB，超过 2 小时预计墙钟需确定性缩减并在脚本头注明规则；增量 CSV 落盘支持断点续跑。主实验只用开源栈（Python `pyfixest 0.60` 含 `did2s`、`rdrobust`、`wildboottest`、`pyreadstat`；R 4.2.2 `fixest`、`did`、`DRDID`、`clubSandwich`），不依赖商业 Stata。流水线开源在 GitHub `ruijiang81/agentic_multiverse_analysis`（pilot 报告与转换笔记本在 `AI_NSE` 仓库），但论文所用的精确版本化 prompts/rubric/gate 模板只「应要求向作者提供」，十篇被审论文身份与逐篇配置/网格/报告因匿名保密不公开；TAQ 原始数据需 WRDS 订阅不可再分发。

证据：e2, e5, e32, e63, e66, e70

## 与研究主题的关系

这篇论文对 AI4S / agent benchmark 评测线有三个直接启发。第一，它把「评价者可靠性」问题从文本评审推进到了**计算执行层**：AI peer review 打分意见并不能收敛实证结论分歧，真正有效的是把检查锚定在可独立重算的 artifact（复现表、网格 CSV、独立重算 3 格）和职责隔离上——这与 Goodhart Mirage 揭示的 verifier 失真、以及 AgentSuite / unfair-evaluators 讨论的评测器偏差形成互补：连给意见和改代码都要小心「示范暴露导致的谄媚模仿」。

第二，「推断指定（inference designation）」充当了类似 Goodhart Mirage 里 verifier 规则的角色：A、D、H 三篇跨模型分歧全部来自事前选哪套 $p$ 值算法，而不是估计值不同；Paper H 在 wild bootstrap 下拒绝、在随机化推断下最小 $p=0.12$。做 benchmark 时把评分口径交给一个模型在估前自由指定，既关键又最不稳定——提示我们在基准设计里要么固定客观指标与检验口径，要么把口径选择本身作为受控敏感性维度报告。第三，「从多模型汇总 fork 提案」直接对应多样性测量思路（用户研究 V4 用多视角 prompt 测方法多样性）：本文证明单一模型枚举会漏掉决定性分支（如 I 的趋势控制），多模型合并提案能扩大覆盖，但合并后仍需独立有效性筛选，否则坏分支会污染分布。

证据：e1, e2, e17, e18, e38, e57, e58

## 原文证据

### e1 · Abstract — framework · 来源页 1

> We develop an agentic multiverse analysis (AMA) framework that makes a conclusion’s sensitivity to those choices visible at scale, and we position it as a decision-support instrument for human experts. A pilot study first deploys 150 autonomous AI coding agents on one dataset and one set of research questions and finds that they disagree through the same defensible methodological choices human analysts make, though over a narrower range. AI peer review leaves their dispersion almost unchanged. Exposure to top-rated exemplar reports then collapses it, largely through imitation rather than analysis. Built on those lessons, AMA has agents enumerate a published paper’s possible fork space, score every fork against a validity rubric, execute the validated specification grid, and cross-examine one another’s work under strict separation of duties.

### e2 · Abstract — cost · 来源页 1

> AI makes multiverse analysis practical, where it once required resources few research teams can afford: our exercises take hours of agent time and tens of dollars per paper.

### e3 · 1 Introduction — NSE and human cost · 来源页 1

> Twenty-nine teams given one soccer dataset disagreed on magnitude and significance (Silberzahn et al., 2018); 73 teams testing one social-policy hypothesis disagreed on the sign itself (Breznau et al., 2022); and when 164 finance research teams tested six market-quality hypotheses on shared data, the dispersion across teams rivaled the statistical uncertainty within any single analysis, the quantity Menkveld et al. (2024) name nonstandard errors (NSE).

### e4 · 1 Introduction — human multiverse cost · 来源页 2

> However, this remedy is expensive and beyond the reach of most research teams. For example, Menkveld et al. (2024) use 343 researchers and 27 years equivalent of workload to perform the analysis.

### e5 · 1 Introduction — pilot design and cost · 来源页 2

> Following the spirit of Menkveld et al. (2024), we deploy 150 autonomous Claude Code agents to independently test six hypotheses about market quality on one shared dataset, NYSE Trade and Quote (TAQ) millisecond data for the SPDR S&P 500 exchange-traded fund (ticker SPY, 2015–2024). The agents pass through three stages: independent analysis, written AI peer review, and exposure to the five top-rated reports. The full experiment cost $1,558 and about 25 wall-clock hours, a small fraction of what the original human study required.

### e6 · 1 Introduction — pilot summary · 来源页 2

> AI peer review leaves the dispersion almost unchanged. Exposure to the top-rated reports collapses the dispersion substantially, though not completely, as multiple defensible choices still survive. Overall, AI does not eliminate nonstandard errors by automatically settling on a single best path.

### e7 · 1 Introduction — AMA roles · 来源页 2

> One high-capability agent enumerates the fork space for a given paper; an independent agent validates every fork against the specification-curve validity criteria of Simonsohn et al. (2020), discarding invalid arms and designating the statistically appropriate inference before any estimate exists; an implementation agent executes the surviving grid deterministically; and a fourth agent reviews the implementation, with a blocking loop that must clear before any result is read.

### e8 · 1 Introduction — corpus findings · 来源页 3

> Three general findings hold across the corpus (Table 1 collects the specifics). Robustness is heterogeneous across papers. The survival of the published conclusion in the valid specification universe runs from unanimous to zero, with most papers in between. For published papers, signs mostly hold in AMA, and significance often does not hold. The choices with the greatest power to overturn a conclusion are largely unmentioned in the published text, and in five of the ten papers an explicit robustness assurance in the published text is not borne out in the paper’s own replication data.

### e9 · Table 1 — cross-paper overview · 来源页 4

> Robustness differs widely across the ten papers, and in every case the specification that overturns a conclusion was itself rated valid by the independent fork validation. In three papers the option rated invalid is the paper’s own headline choice.

### e10 · 2 Related Work — concurrent work · 来源页 5

> Bertran et al. (2026) deploy populations of LLM analysts on fixed datasets, with an AI screen for methodological validity, and document dispersion traceable to identifiable analytic choices. Their multiverse is sampled from analyst runs, which is close to our pilot run. Our approach is to enumerate a candidate fork space once, then screen it for validity ex ante against the Simonsohn et al. (2020) criteria.

### e11 · 3.1 Design — data and containers · 来源页 6

> We deploy 150 autonomous Claude Code agents (100 on the Sonnet 4.6 model, 50 on Opus 4.6) against NYSE TAQ millisecond trade and quote data for SPY, 2015–2024 (available by subscription through Wharton Research Data Services, WRDS): every trade and national-best-bid-and-offer quote update over 2,516 trading days, roughly 66 GB and 7 billion rows, mounted read-only inside isolated Singularity containers. The isolation is important. In trial runs without it, agents located and copied other agents’ outputs.

### e12 · 3.2 Empirical Findings — IQRs · 来源页 6

> Stage-1 interquartile ranges (IQRs) run from 0.43 to 10.69%/yr (Table 2).

### e13 · 3.2 — H1 abs vs signed · 来源页 8

> within H1’s autocorrelation measure family, the purely computational choice of absolute versus signed computation moves the median estimate from +1.6 to −0.6%/yr

### e14 · 3.2 — volume and IQR relative to SE · 来源页 8

> For volume, dollar-volume agents find +6.1%/yr and sharevolume agents −4.6%/yr. Such dispersion persists even within a single measure construct. The three hypotheses whose dominant fork is analytical rather than measure-related (H2, H3, H5) still show IQRs of 0.43–5.28%/yr, driven by functional form and trade weighting. The dispersion is comparable in spirit to the human counterpart that studies similar questions. Menkveld et al. (2024) report NSEs of the same order as individual standard errors, and across our six hypotheses the cross-agent IQR ranges from 0.6 to 15 times the median agent’s standard error, exceeding 3 for four of the six

### e15 · 3.2 — OLS paradigm gap vs humans · 来源页 8

> all 150 agents independently choose ordinary least squares (OLS) trend regression as the estimation paradigm, and the relative-change paradigm used by 58% of human teams never appears.

### e16 · 3.2 — model family styles · 来源页 8

> Model families also carry stable “empirical styles”. For example, 87% of Sonnet agents choose autocorrelation measures for market efficiency; 100% of Opus agents choose variance ratios. This model-driven difference is significant for all six hypotheses, so a committee drawn from multiple models may be more diverse than repeated draws from one.

### e17 · 3.2 — peer review undirected movement · 来源页 8

> AI peer review (Stage 2) leaves the IQR almost unchanged on every hypothesis (Figure 3). Agents revise their analyses, with 42% of them changing their measure, but the movements are undirected: on the two hypotheses whose dispersion is generated by a measure-family split the shares moving toward and away from the cross-agent median are balanced (H1 39% vs. 43%, H4 41% vs. 40%), and pooled across all six the movement is if anything away from the median (28% vs. 36%), never toward it.

### e18 · 3.2 — exemplar imitation mechanics · 来源页 8

> Exemplar exposure (Stage 3) collapses the IQR by 80–99% within converging measure families, but through imitation: for the market-efficiency hypothesis, 71% of autocorrelation agents (41% of all agents) switch to the exemplars’ variance-ratio measure; for the volume hypothesis, 87% of dollar-volume agents switch to share volume while 68% of share-volume agents switch to dollar volume, a near-random reshuffle with no analytical rationale. Thus, it appears that convergence achieved this way is agreement on whom to copy rather than on what is correct

### e19 · 3.2 — cross-vendor check · 来源页 8

> We use 35 OpenAI Codex agents (gpt-5.2-codex and gpt-5.3-codex) to run the identical Stage-1 protocol (Appendix B gives details) as a robustness check. For hypotheses in which the construct is unambiguous, the two vendors agree almost exactly (median quoted-spread trend −6.2 vs. −6.2%/yr; volatility +2.9 vs. +3.1).

### e20 · 3.2 — Codex fork mix difference · 来源页 10

> 34 of 35 Codex agents choose share volume, while among the Claude agents only 60 of 150 do. As a result, the volume IQR among Codex agents falls from 10.7 to 1.7%/yr; the single Codex agent that uses dollar volume lands at +5.8%/yr, close to the Claude dollar-volume median (+6.1).

### e21 · 4 Framework — outputs and gates · 来源页 10

> AMA takes as input a published paper’s replication package (data, code, and the paper’s headline claims) and produces (i) a reproduction of the published estimates, re-implemented where a package’s code cannot be run directly, (ii) a grid of validated alternative specifications with estimates and appropriate inference for each, (iii) a conclusion-survival analysis, and (iv) a commentary comparing decisive forks against the paper’s own discussions. Figure 4 shows the agents and gates. Seven in-run agents, a configurationdrafting agent that precedes the run, and four gates.

### e22 · Step 0 — reproduction gate · 来源页 11

> Which estimate counts as the headline is itself a judgment. We anchor on the paper’s stated main result, by convention the first column of its headline table, and the configuration file records that choice for human review before the run starts. The reproduction agent then runs, translates, or re-implements the package’s analysis. We replicate all the sample studies’ main coefficients with deviations at the level of published rounding (see Appendix D). When a package does not report a target directly, the reproduction target is the output of the authors’ analysis on the shipped data, and the check compares our re-implementation against that output. Nothing downstream starts until the reproduction check passes.

### e23 · Step 1 — brainstorm agent · 来源页 11

> The brainstorm agent reads the paper’s design, the raw data, and the package code, and enumerates the fork space. Every decision (e.g., sample construction, treatment and outcome definitions, estimator, fixed effects, timing) creates a fork. Every option must be grounded in a named variable or file in the package. The pilot’s findings support using one generative agent because a large analyst population mostly rediscovers the same forks in the pilot. A single capable agent with the data in hand can write the candidate list down directly, and what enters the grid is decided by the validation agent rather than by the brainstorm agent itself. Across the ten assessments, the brainstorm agent produced 138–266 options across 10–28 decisions per paper.

### e24 · Step 2 — validation and ex ante inference · 来源页 11

> An independent validation agent scores every option against a fixed rubric (Appendix C) that operationalizes the three validity conditions in Simonsohn et al. (2020), so that each estimate is theoretically justified, statistically valid, and non-redundant. Options are graded valid, questionable (arguable construct match, retained but flagged), or invalid (excluded, with reasons logged). The validation agent then selects the grid, the cross-product of surviving options that is actually estimated (100–250 cells per identification), and designates the binding inference method before any estimate exists

### e25 · Step 3 and 4 — implementation and code review gate · 来源页 11

> The implementation agent writes the fork grid as a deterministic script. Given the validated fork list, the specification set is fixed, and the script writes an estimate, standard error, and designated-inference p-value for every cell. Step 4: Code review gate. A separate review agent checks the grid script against the validated fork definitions and the raw data, and classifies findings as blockers (results cannot be trusted), major, or minor. A blocker sends the code back to the implementation agent for a fix, and the gate passes only when no blocker remains open.

### e26 · Code review findings · 来源页 12

> five blocker-level and around 40 major findings in their severity tallies, every one of them resolved or rebutted in writing before any result was reported. Most were ordinary engineering problems and some of them were substantive. One agent mislabeled an invalid permutation procedure as a randomization test. Another built a placebo test that the true effect contaminated. Both would have produced plausible numbers. The reviewing agent caught both before the human review of the same artifacts.

### e27 · Steps 5–6 — commentary and report integrity · 来源页 12

> The commentary agent searches the published text and the public web for what the authors say about each decisive fork, quotes them verbatim, and verifies every claim against the grid. The report agent then assembles the report, and every number in it must be generated by the verified scripts with no hand-transcription, which is the report gate’s pass condition.

### e28 · 4.2 — elicit rather than sample · 来源页 12

> The pilot shows that running more independent analysts does produce diversity, but much of the additional computation is spent rediscovering the same forks. AMA therefore asks a capable agent to enumerate the relevant analytical choices directly and uses a separate agent to determine which of them are defensible. This changes the role of multiple agents. Instead of repeatedly drawing possible analyses from a population, the system makes the underlying choice space explicit and then evaluates it systematically.

### e29 · 4.2 — artifact verification caveat · 来源页 12

> AMA does not treat an agent’s statement that a task has been completed correctly as evidence that it has been completed correctly. Each important transition instead depends on an artifact that another agent or a program can check, like reproduced estimates, validation records, executable grid code, reviewer findings, or script-generated results. When a check fails, the pipeline stops and prevents the next agent from reasoning with an unverified output. The current implementation does not make every gate fully mechanical. Some checks still require an independent agent to compare artifacts or adjudicate whether a problem has been resolved. Therefore, our artifact-based verification is not equivalent to deterministic verification.

### e30 · 4.3 — invalidation rate example · 来源页 13

> In one paper, for example, the conclusion survives in 58% of the specifications that use the published outcome definition and in 2% of those that use an alternative definition, so that fork’s invalidation rate is 56 percentage points

### e31 · 4.3 — metric caveats · 来源页 13

> First, it is descriptive, so it does not correct for multiplicity across the grid, and it counts each specification once regardless of how closely it resembles its neighbors. And it inherits the fork space, so a specification that no agent proposed casts no vote.

### e32 · 4.4 — cost and time · 来源页 13

> An assessment uses eight sessions described in Figure 4. At list prices for the two models used, the ten assessments cost $553 in total, from $28 to $96 per paper with a median of $56. Active agent time runs from 2.0 to 4.9 hours per paper with a median of 3.2 hours.

### e33 · 5.1 — sample selection and non-randomness · 来源页 13

> The pool is the journal’s replication-package archive, which holds more than 400 packages. A typical package contains the analysis data, estimation code, and a README. We required a package with the analysis data and enough code or documentation to reproduce the headline estimate, and a non-experimental design, including natural experiments with quasi-random assignment, with a headline estimate we could locate in a specific table. The ten were not drawn as one random sample, and the composition matters for how the survival rates should be read. Three were selected at the start of the project, while the pipeline was being built. Five were drawn at random from the archive’s non-experimental papers in a single year, using a fixed seed. Two were selected deliberately for information systems focus. One further package was set aside during the screening for those two papers because it fell outside the information systems focus; the random draw was not filtered by field. No paper was dropped after its assessment produced results.

### e34 · 5.1 — no automated verdicts · 来源页 14

> We therefore caution against treating our findings as automated verdicts. Our key contribution is that AMA makes the sensitivities measurable and visible, and the judgment remains with the research community.

### e35 · 5.2 — Table 3 scope · 来源页 14

> Conclusion survival across the assessed multiverses: “Survive” requires the published sign and p < 0.05 under the designated inference as implemented. Universes are paper-specific and total 1,755 cells.

### e36 · 5.2 — fork option counts · 来源页 14

> the pipeline brainstormed 1,857 fork options in total, of which the fork validations rated 952 valid, 624 questionable, and 281 invalid.

### e37 · 5.2 — invalidation range · 来源页 14

> The invalidation rate of the most decisive fork runs from 15 to 93 percentage points across the families of the eight papers with any surviving specification, so in each of them one analytical choice moves survival by at least 15 percentage points.

### e38 · 5.2 — cross-vendor option agreement · 来源页 15

> At the option level the two enumerations agree on 221 of 334 matched fork options (66%), and they agree more on the estimation machinery (74%) than on what is measured and on whom (60%). Six of the ten bottom-line verdicts agree with ours (B, C, E, F, G, and J). Three (A, D, and H) split at the inference designation rather than at any estimate; on A the sign result agrees and only survival splits. The fourth disagreement, Paper I, comes from the fork space instead: the second enumeration never proposes the trend control our grid imposes in every cell, and it reads 46% survival where ours reads 10%.

### e39 · 5.3 — Paper A all positive and joint permutation · 来源页 15

> All 216 specifications in the validated grid (every combination of sample definition, outcome definition, bandwidth rule, polynomial order, and kernel; 191 distinct estimates after de-duplicating selector coincidences) produce a positive effect (Figure 5, left panel). This is a claim a conventional robustness section has no room to make. The specification curve as a whole also passes a test that no single cell can provide. Under the designated permutation inference, which recomputes the estimate at 172 displaced cutoffs, the all-positive curve is jointly significant

### e40 · 5.3 — Paper A contested inference designation · 来源页 15

> A third model, asked to validate the same fork list under the blind protocol, rated the displaced-cutoff permutation inadmissible on the ground that a calendar cutoff does not supply an exchangeable assignment mechanism, and it declined to authorize headline p-values from any method in the menu (Appendix G.6). The sign result does not depend on that choice. The joint-significance result does, and we report it as one defensible ruling rather than a settled one.

### e41 · 5.3 — Paper A magnitude revision and summary · 来源页 16

> Without the controls, the de-duplicated median estimate is roughly half the published one (median ratio 0.50, interquartile range 0.42–0.85). Per-cell significance concentrates at the published outcome definition: 58% of the distinct cells using it satisfy p < 0.05, against 2% under the alternative definition (30% overall), so a robustness claim the paper makes about this choice does not hold under the alternative. The assessment’s summary sentence for Paper A: the design survives, the direction is unanimous, and the defensible effect size is about half the published one.

### e42 · 5.4 — Paper B inference sensitivity · 来源页 16

> Only 9% of the validated specifications, or 22 of 243, support the published conclusion. Much of this decline comes from inference rather than a reversal of the estimated effect. The paper clusters standard errors below the level at which treatment is assigned. When we instead cluster at the assignment level (Abadie et al., 2023), the headline specification’s p-value rises from below 0.05 to about 0.1

### e43 · 5.4 — Paper B second leg · 来源页 17

> About 72% of the specification universe retains the published direction. Among the specifications with the opposite sign, none is close to statistically significant, with a minimum p-value of 0.20. More importantly, the paper’s second identification strategy is much more robust. Across the bandwidths in the authors’ own sensitivity analysis, the estimates are large and of the published sign, and the authors’ reported intervals exclude the null in nearly every specification. This is a weaker criterion than the 5% rule used for survival, and the RD leg sits outside the validated grid as corroboration under all three models’ designations. The assessment therefore changes where the strongest evidence comes from rather than overturning the paper’s conclusion. The headline difference-in-differences result is sensitive to the choice of inference and several modeling decisions. The regression discontinuity evidence is more stable across defensible alternatives. For Paper B, AMA therefore shifts the weight of the evidence from the first identification strategy to the second.

### e44 · 5.5 — Paper C assignment-level inference · 来源页 17

> About 95% of the 176 estimable specifications have the published sign. However, only 3%, or 6 specifications, remain statistically significant under the designated inference. Most of the difference between sign consistency and conclusion survival comes from the level of inference. Treatment is assigned at a coarser level than the one at which the paper clusters standard errors. The fork validation therefore rates the paper’s clustering as invalid for the headline analysis (Abadie et al., 2023) and uses assignment-level inference instead: assignment-level clustered standard errors, exact randomization inference over the possible assignments, or a wild cluster bootstrap, depending on the sample. With this change, the paper’s own specification moves from p < 0.001 under its own clustering to p = 0.150, and to 0.305 under randomization inference.

### e45 · 5.6 — Paper E opposite sign · 来源页 17

> Across the 108 informative specifications, 78% carry the sign opposite to the published one, and none is significant in the published direction under the designated inference (Figure 5, right panel).

### e46 · 5.6 — Paper E already-treated controls and CS estimator · 来源页 18

> received treatment. Once those comparisons are removed, the clean switcher comparisons contribute with the opposite sign. The heterogeneity-robust estimator of Callaway and Sant’Anna (2021) shows the same pattern, with opposite-signed estimates in 99% of its specifications.

### e47 · 5.6 — Paper E robustness claim and inference schemes · 来源页 18

> When agents reproduce that comparison, the estimate falls to essentially zero and loses significance. Inference provides another source of sensitivity. Under the designated wild cluster bootstrap at the assignment level, the published specification has a p-value of 0.15. Because treatment is assigned across only a small number of clusters, no single randomization scheme is identified in these data. Three schemes bracket the published cell’s p-value between 0.0015, from a restricted scheme that is anti-conservative by construction, and 0.33, from a broad scheme that is conservative by construction, with a stratified middle value of 0.025. The published specification keeps already-treated units as controls and is scored outside the 108 informative cells. Within those cells no estimate is significant in the published direction under the bootstrap or under any of the three schemes, so the zero in Table 3 does not depend on the choice among them.

### e48 · 5.6 — Paper H placebo and randomization inference · 来源页 18

> Under the paper’s own specification these placebo runs average about four-fifths of the reported estimate rather than zero. Absorbing the within-cell subgroup difference, by saturating the fixed effects, brings the placebo average back to zero. The estimate then falls by about 40% and is far from significant. The second issue is the significance test. The published inference uses a wild cluster bootstrap to correct for the small number of clusters. Because the assignment can be redrawn exactly, the fork validation designates randomization inference (Young, 2019). Under it none of the 180 valid specifications is statistically significant. The smallest randomization p-value is 0.120, and the paper’s own specification gives p = 0.229. The same wild cluster bootstrap, which the validation keeps as a required companion statistic, rejects at the 5% level on the paper’s specification. A second model designates that bootstrap as the headline method and reads 38% survival, and a third model adopts the same designation and rates the exact randomization test questionable (Appendix G.6). The two methods answer different questions.

### e49 · 5.7 — Paper D two outcomes · 来源页 18

> Of the 96 specifications for this outcome, 99% have the published sign and 75 remain significant under the designated randomization inference, which builds its null from placebo cutoffs in the pre-period. Two other models held that no headline p-value is informative with very few treated and control units (Appendix G.6), so this designation is also one defensible ruling. The second result is weaker. Only 7 of 96 specifications survive, and the published estimate is not significant in the paper’s own full-sample specification.

### e50 · 5.7 — Paper F main vs secondary · 来源页 19

> Its headline result survives in 67% of the assessed specifications and in every specification using the functional form favored by the authors. The weaker evidence comes from a secondary shock-based analysis, where one specification variant cannot be identified in the shipped data. The assessment therefore leaves the paper’s main result largely intact while showing that the secondary evidence is less robust.

### e51 · 5.7 — Paper G inference borderline · 来源页 19

> 95% of the specifications retain the published direction, but statistical significance depends heavily on the choice of inference. The published construction is significant with assignment-level CRV1 and under the designated wild cluster bootstrap ( p = 0.033). The assessment also identifies a sampleconstruction problem and considers several defensible ways of addressing it. Each correction moves the wild-bootstrap p-value just above the 5% threshold, from 0.051 to 0.098. Under conventional cluster-robust inference the corrected cells remain below 0.05 (0.020 to 0.047), so the marginal verdict reflects the inference method as much as the cleaning rule. A stacked heterogeneity-consistent estimator also finds no significant effect. We therefore view the direction of the result as fairly stable, but the evidence for significance at the 5% level is much less clear.

### e52 · 5.7 — Paper I pre-trend and smaller magnitude · 来源页 19

> The assessment, however, finds a pre-existing differential trend between the treated and comparison groups that is close in size to the published effect. The comparison group also changes around the time of treatment. After accounting for these issues, three different identification approaches produce estimates around one-quarter to one-third of the published magnitude, with p-values between 0.075 and 0.25. Every cell in the 159-specification universe includes the group-by-time trend control, and the published specification itself is not a grid cell. Across those cells, 64% retain the published sign and 10% remain significant under two-way inference. None produces a significant effect in the opposite direction. The evidence therefore still points toward the phenomenon described in the paper, but suggests that the effect is considerably smaller than originally reported.

### e53 · 5.7 — Paper J survival vs placebo diagnostics · 来源页 19

> About 47% of the 192 valid specifications are significant in the published direction. Looking only at the survival rate would therefore suggest that the result holds. The diagnostic checks tell a different story. One control observation receives nearly all of the control weight in the published construction. After bounding those weights, the estimated magnitude falls to about 70–90% of the original. More importantly, 90 of the 91 surviving specifications fail a pre-outcome placebo test and produce an apparent effect before treatment. The one comparison that performs well on the placebo is the within-unit design. On the repaired sample, that design produces an estimate close to zero ( p = 0.76), and only one of its 96 specifications survives. Paper J therefore shows why the survival rate cannot be interpreted on its own. A result can remain statistically significant across a large part of the multiverse while other diagnostics raise serious questions about whether that significance reflects the effect claimed in the paper.

### e54 · 5.8 — silence on decisive forks · 来源页 20

> The first is silence. Many of the choices that matter most for the results receive little or no discussion in the published paper. These include the clustering level, the use of already-treated units as controls, a sample-cleaning rule, the estimator, a selected subsample, and the control pool, each in at least one paper. In each case, changing the choice can substantially alter the assessment of the main result.

### e55 · 5.8 — five robustness claims not borne out · 来源页 20

> We count a paper when the published text makes an explicit statement about a specific analytical choice and the shipped data do not bear it out. This holds for five papers.

### e56 · 5.8 — defended choices supported · 来源页 20

> When authors identify an important analytical choice and explain why they made it, the assessment often supports that choice. Paper A’s choice of cutoff is supported by the data. Paper F argues for its preferred functional form, and that is the specification that remains robust throughout the assessment. Paper J discusses a potential bad-control concern, and its reported estimate without those controls matches our recomputation. These cases suggest that the choices authors discuss explicitly are often less problematic than the choices that remain in the background.

### e57 · 6.2 — editor-initiated review and obstacles · 来源页 21

> A more ambitious possibility is an editor-initiated assessment conducted alongside conventional referee reports. Such a system could first verify that the headline estimates reproduce and then provide referees with a small set of analytical choices that materially affect the conclusion. The purpose would not be to generate an automated accept-or-reject recommendation. Instead, it would focus human attention on the places where methodological judgment matters most. Referees and authors should still decide whether a particular fork is substantively appropriate. There are important obstacles before such a system could be used routinely. For confidentiality, unpublished data and manuscripts cannot simply be transmitted to commercial AI systems without appropriate infrastructure and consent. For accountability, agents and their implementations make mistakes, as our own code-review gates demonstrate. Authors would therefore need access to the assessment and an opportunity to challenge its findings. Finally, the assessment itself needs calibration. Our ten-paper sample is enough to demonstrate that the approach can reveal consequential sensitivities, but not enough to estimate its false-alarm rate.

### e58 · 6.3 — selective reporting caution · 来源页 22

> These patterns are informative, but they do not establish selective reporting or author intent. There are many possible explanations for why researchers choose one specification, omit another, or change an analysis across versions. Authors may have strong substantive reasons for a choice that are not fully documented in the paper; analyses may change during review; and space constraints inevitably limit what can be reported. The contribution of AMA is not to infer intent. It is to make the underlying analytical pattern observable.

### e59 · 6.3 — contestable evidence governance · 来源页 22

> Before publicly identifying assessed papers or releasing paper-level reports, authors should have an opportunity to inspect the assessment, identify errors, and respond to disputed methodological judgments. The same standard should apply to journal-run assessments. AI-generated robustness evidence should be treated as contestable analytical evidence rather than as an automated verdict.

### e60 · 6.4 — limitations part 1 · 来源页 22

> First, the empirical base is small. We assess ten papers from one journal’s replication archive, and the ten were not drawn at random from it (Section 5). The results therefore demonstrate what AMA can uncover, but the distribution of survival rates we report should not be read as an estimate of the archive’s distribution, and the study does not establish how frequently published research is robust or fragile more generally. Second, the survival rate is not a formal statistical test and should be read with caution. A low survival rate can reflect genuine specification sensitivity, low statistical power, or both, and the metric does not correct for multiplicity across the specification grid. This is why we report sign consistency alongside statistical-significance survival and examine the forks responsible for changes as complementary tests.

### e61 · 6.4 — inference least stable · 来源页 23

> The inference designation appears to be the least stable layer. In a three-model comparison on four papers, the models agree exactly where the decisive fork has a settled textbook answer, and they split where several defensible inference schemes exist for the same design; the newest model is the most conservative of the three, twice declining to authorize headline p-values at all (Appendix G.6).

### e62 · 6.4 — data and agent error limits · 来源页 23

> Finally, AMA can evaluate only what the available data and replication package make observable. It cannot recover unrecorded data-collection decisions, establish the construct validity of the original measures, or determine whether an estimated causal effect exists outside the design encoded in the package. Agents and their code can also be wrong; our own review process found blocker-level implementation errors that had to be corrected before the results could be used. For these reasons, an AMA assessment should be interpreted as an attempt to scale up the measurement of empirical robustness. It can identify where a conclusion depends on consequential choices, but deciding what those dependencies mean for the scientific claim remains the responsibility of researchers, reviewers, and editors.

### e63 · Appendix A — models used · 来源页 28

> Formalized pipeline, the checking agents (fork brainstorm, fork validation, implementation review, author commentary) on Claude Opus 5 (claude-opus-5), the generation agents (reproduction, grid implementation, report assembly) on Claude Fable 5 (claude-fable-5). In Figure 4, “frontier” marks the roles that ran on Opus 5 and “efficient” the roles that ran on Fable 5. Cross-vendor replication of the pilot’s Stage 1: 36 OpenAI Codex command-line interface (CLI) agents (35 completed) on gpt-5.2-codex and gpt-5.3-codex. Cross-vendor replication of the complete framework on all ten papers: OpenAI Codex CLI 0.152.1 on gpt-5.6-sol. Third-model verification: gpt-6-astra through Codex CLI 0.153.4 with same protocol (Appendix G.6).

### e64 · Appendix A — human oversight and contamination · 来源页 29

> No human altered agent estimates or verdicts, and automation risk is bounded by gates decided by an agent other than their author and by withholding all destructiveaction permissions (packages the prompts forbid agents to modify, and a separate output directory per run). Limitations and failure modes encountered. Model style biases documented in the pilot imply assessment outputs are not model-invariant; the rubric constrains but does not eliminate judgment variation in fork verdicts. Agent knowledge cutoffs postdate the assessed papers’ publication, so contamination by memorized paper content is possible in principle. However, the task we require the agents to do (checking possible forks that did not exist) is not in the existing papers, so the likelihood of contamination is low.

### e65 · Appendix A — hallucination log · 来源页 29

> Across the ten implementation reviews, five blocker-level and forty-one major findings were recorded in their severity tallies, a count the manuscript’s statistics script reads back from the review files. Among them, one agent mislabeled an invalid permutation procedure as a randomization test, and another built a placebo test that the true effect contaminated. Others were silent scope substitutions; the rest were ordinary engineering bugs.

### e66 · Appendix B — pilot container budget · 来源页 29

> Each pilot agent is an instance of Claude Code running fully autonomously inside a Singularity container (40 GB RAM, 6 CPUs, $20 budget cap per stage) with read-only access to the TAQ Parquet store. Instructions ask the agent, for each hypothesis, to propose and motivate a measure, estimate the average per-year change, test against the null of no change, and report the estimate with its standard error.

### e67 · Appendix B.2 — AD style test · 来源页 29

> the Anderson–Darling test rejects equality of Sonnet and Opus effect-size distributions for all six hypotheses ( p ≤ 0.001, the test’s tabulated floor). The largest gaps are measure choice for market efficiency (autocorrelation: 87% of Sonnet agents vs. 0% of Opus) and functional form (log specification on H1, H2, and H5: 4–31% of Sonnet vs. 64–88% of Opus).

### e68 · Appendix C — S1/S2/S3 rubric · 来源页 34

> The fork auditor scores every brainstormed option on the three conditions of Simonsohn et al. (2020). S1, construct consistency: the option estimates the same theoretical quantity the paper’s headline claim is about (an option that changes the estimand, e.g., a per-unit versus an aggregate version of the same outcome, is retained but labeled as a distinct estimand, but will not be calcuated in survival). S2, statistical validity: the option’s estimator and inference are appropriate to the design (options that cluster below the assignment level, condition on post-treatment variables, or compare against already-treated units are rated invalid as primary specifications, though they may be retained as labeled diagnostics). S3, non-redundancy: options that are algebraic relabelings of other options are merged. Each verdict carries a written reason. The grid is the cross-product of surviving options, capped at 100–250 cells by auditing marginal informativeness. The auditor also designates, before estimation, the binding inference method per Section 4, and flags mandatory companion diagnostics (placebo tests, balance checks) that must disclose with every headline cell.

### e69 · Appendix D — G0 threshold · 来源页 34

> G0 (reproduction). Published headline coefficients reproduced within 15% (in practice they are reproduced almost exactly).

### e70 · Appendix D.1 — Python/R reimplementation · 来源页 35

> Package estimation code is mostly Stata. In the ten original runs no Stata is executed (the main version only tested open-source softwares), so every G0 reproduction in Table D1 is an independent re-implementation in Python or R. As a robustness check, the second vendor’s full-framework run (Section G.6) did use Stata. G0’s 15% translation tolerance was not needed, the measured deviations sit at the level of published rounding.

### e71 · Appendix E — five non-robustness axes · 来源页 35

> A conclusion can fail because its sign is not robust (the published direction is a minority outcome across defensible specifications), because its magnitude is not robust (the direction holds but the defensible effect size is materially smaller), because its significance is not robust (sign and magnitude hold, but p < 0.05 fails under the designated inference), because it fails identification diagnostics (sign, magnitude, and significance all hold, yet a placebo or balance test attributes the estimate to something other than the treatment), or because it is estimand-dependent (different defensible operationalizations of the claim answer different questions, the distinction Shmueli, 2010 draws between the quantity a model explains and the quantity it predicts).

### e72 · Appendix G.2 — orchestration order and gates · 来源页 39

> One run is one paper with a replication package. An orchestrator session renders each role’s fixed prompt template, filling {{PLACEHOLDER}} fields from the paper’s config.yaml, launches the role as an independent agent session in the fixed order C, 0, 1, 2, 3, 4, 5, 6, and checks the gate artifacts between steps; a failed gate stops or loops the run.

### e73 · Appendix G.4 — brainstormer separation · 来源页 42

> a separate auditor judges. Do NOT assess validity.

### e74 · Appendix G.4 — implementation auditor prompt · 来源页 42

> Verify the code implements the recommended grid faithfully. Hunt specifically for: silent fork substitution

### e75 · Appendix G.6 — agreement by layer · 来源页 44

> Agreement runs from 45% on Paper I, where the two grids diverge most, to 88% on Paper B, where the vendor independently reproduced the decisive ruling. It also splits by layer: 74% on the estimation machinery (estimator and functional form, kernel, polynomial order, bandwidth, fixed effects, estimation window, weighting scheme) against 60% on what is measured and on whom (outcome construct, treatment definition, control group, analysis sample, control set). The specification layer transfers across vendors more readily than the layer that decides what the specification is about.

### e76 · Appendix G.6 — third model gpt-6-astra · 来源页 45

> On Paper B, where the decisive fork is the clustering level, the third model reproduces the designation the other two reached independently. Clustering below the treatment unit is invalid, assignment-level clustering binds, and the second identification strategy stays outside the primary grid as corroboration. On the three papers where defensible inference schemes compete, the designations split, and the third model is the most conservative of the three. On H it adopts the second vendor’s wild cluster bootstrap, matching the cluster variable and replication count, and rates the exact randomization test questionable on estimand-isolation grounds. On D it holds that no supplied method yields an informative headline p-value with so few assignment units, the stricter branch of the second vendor’s own reading, and rejects the in-time placebo route as a falsification diagnostic rather than an inference method. On A it declines to certify any headline p-value from the enumerated forks, rating the displaced-cutoff permutation invalid and the block bootstrap questionable, and states the conditions a valid procedure would have to meet.

## 相关论文

- [goodhart-mirage](../goodhart-mirage/README.md)：同样指出评分/推断口径（本文的 inference designation、Goodhart Mirage 的 verifier Precision/Recall）本身会改变排名与结论存活判断。
- [unfair-evaluators](../unfair-evaluators/README.md)：均关注 LLM 评审/评价环节的系统性偏差；本文进一步给出 AI peer review 不降低分析分歧、示例暴露引发模仿的证据。
- [ard-review](../ard-review/README.md)：同涉 AI 生成评审意见的有效性与多样性；本文从实证复核角度说明单一 AI 评审难以替代多路径敏感性检验。
