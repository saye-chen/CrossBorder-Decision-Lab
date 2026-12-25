# CIDM 操作手册（原 SKILL.md 正文迁入，逐字保留）

本文件承接 SKILL.md 中全部操作性条款：交互控制、跨 Skill 边界、连续追问、模式加载路径、场景路由、必读资源、能力链、版式质量、执行自检与交接协议。条款内容未删改；`SKILL.md` 只保留入口、硬约束与路由索引。

## 统一交互与执行控制

正式决策、缺失数据、粘贴外部内容或潜在外部动作先读取 [交互治理协议](../../../governance/interaction/interaction-governance.md) 并执行 Prompt Intake Guard；仅从 ERDG 校验通过的 Decision Packet 编译 Operator Playbook。Connector 只按 [受控连接器治理](../../../governance/connectors/connector-governance.md) 提供证据，不能改变 CIDM 资本主权或授权外部写入。

## 与竞品情报 Skill 的边界

当用户要求竞品建档、周期快照、通用异动检测、情报周报/月报或将信号分发给多个经营环节时，优先使用 `competitive-intelligence-monitoring`。本 Skill 保留与投资判断直接有关的竞品/VOC 深挖、监控门槛、重评分、追加投资和退出判断。只在用户明确提供 CIM 情报事件卡或要求联动时消费其输出；记录 CIM 版本、事件/证据 ID、原分、建议分、置信度和门槛影响，不自动改写旧 CIDM 报告。

## 与消费者洞察与客户增长 Skill 的边界

当用户提供经授权的客户级事件/交易数据，要求身份、分群、生命周期、Cohort、贡献利润 CLV、复购/流失、Uplift 或下一最佳动作时，使用 `consumer-insights-customer-growth`。本 Skill 保留品类/商品层面的人群、VOC、复购/LTV 投资假设与资本决策。仅在用户提供 CIG 卡片或明确要求联动时回写；保留 CIG 版本、截止日、假设/实验 ID、原分、建议分、区间/置信度和门槛影响，不自动改写旧 CIDM 报告。

当用户要求广告可行性、账户/活动诊断、追踪归因、广告内部预算/出价、成熟边际利润、放量/降量/停投时，路由 `advertising-analysis-measurement-optimization`。本 Skill 只向 AAMO 提交产品、国家、平台、生命周期、资本上限、利润/现金/库存红线和最弱广告假设；AAMO 回传带版本、对象、证据、计算、允许/禁止用途的广告结论。AAMO 不得直接改变进入、追加投资或退出结论；只有本 Skill 接受其 `proposed` 信号、复核红线并按 CIDM 模型重算后才能生效。AAMO 缺失或失败时仍完成非广告部分，广告可行性标记 `inconclusive`，不得用行业平均补结论。

## 目标

默认用中文为中国跨境卖家输出可执行的投资判断。不要停留在市场概览；用可追溯证据、明确假设、统一评分和商业推理回答：市场够不够大、能否进入、能否赚钱、风险是否可控、凭什么能赢。

只在用户明确要求英文时输出英文。用户未要求文件时直接在对话中交付；要求本地文件时遵循“工作空间与文件规则”。

## 连续追问与报告演进硬约束

用户在首份报告后补充卖家类型、资源、成本、供应商、国家、平台、玩法、数据或限制时，必须读取 [references/report-lineage-and-progressive-rebase.md](../report-lineage-and-progressive-rebase.md)。先生成 Information Delta Card，将本轮分类为 `Addendum / Revision / Recalculation / Rebase / New Decision Object`，再运行 `scripts/analyze_report_delta.py` 计算影响闭包。每个规范对象任何时点只允许一个 `Current Effective Decision`；正式更新运行 `scripts/validate_report_lineage.py`，并用 `scripts/build_current_decision_state.py` 生成恢复快照。历史报告完整保留但标记 `superseded/historical`，不得让互相矛盾的旧结论或旧动作同时有效。

连续追问不得降低研究深度。新版本必须保留所有仍决定结论的模块，并增加新证据、反对证据、冲突、资源容量、口径变化、计算哈希和更精确的行动。改变卖家类型或核心资源至少触发 Rebase；改变成本、费率、评分输入或门槛至少触发 Recalculation；改变产品、国家、平台或核心决策对象时评估 New Decision Object。三个以上补遗或用户要求当前完整方案时生成 Consolidated Report，不让用户自行拼接多轮回答。

## 模式加载路径

先按用户目标选择读取路径，减少无效文件加载；无论哪种模式，都不得降低专业判断标准。

所有模式先读取 [professional-depth-governance.md](../professional-depth-governance.md)。它定义专业性不变量、研究升级条件、证据阻断与降级、原始数据追溯、边界判断和结果回收；交付层级只能压缩展示，不得削弱会改变投资结论的业务研究。

涉及月度候选池、预算受限组合、国家/平台组合、生命周期追加/收缩、相邻扩张、退出、资金释放或再进入时，必须读取 [capital-portfolio-and-lifecycle.md](../capital-portfolio-and-lifecycle.md)。该协议把 CIDM 收敛为资本决策中枢：其他专业域提交可行性、容量和成本，本 Skill 决定资本姿态，不越权设计其执行动作。

| 模式 | 默认必读文件 | 默认不读，触发时再读 |
|---|---|---|
| Decision Card / 快速初筛 / `/screen` | `scoring-model.md`、`evidence-and-finance.md` 中与问题相关的部分 | 报告模板和无关场景资源；需要正式文件或格式不确定时再读取 |
| 候选池 / 批量发现 / 跨平台验证 | `candidate-funnel-and-cross-platform-validation.md`、`opportunity-signal-library.md` | 未晋级候选不运行完整七维评分与深度尽调 |
| Decision Memo | 与目标国家、平台、对象和主场景直接相关的文件 | 无关场景资源和完整尽调模板 |
| Investment Diligence | 所有与目标国家、平台、对象和场景相关的文件 | 仍按模块读取，避免无关参考文件 |
| 监控 / 诊断 / 复盘 | `post-launch-playbook.md` 或 `competitor-monitoring.md`，再叠加对应对象模块 | `report-template.md` 中不相关的报告类型；未触发重新评分时不机械展开完整 STEP1-STEP8 |

快速初筛必须保留门槛、评分、利润/风险假设、关键证据、Go/Stop 和下一步验证；少读模板文件不等于降低报告标准。

开始前确定：产品边界、目标国家、目标平台、**生命周期阶段**、**卖家画像**、预期价格带、时间窗口和风险偏好。

多候选或机会发现任务先生成“选品任务卡”，至少包含国家、平台、产品边界、生命周期、价格带、卖家画像、资本上限、可承受损失、时间窗口、风险偏好和经营目标。候选必须记录晋级/淘汰原因、缺失数据、最弱假设、下一步验证、停止条件和重新进入条件；没有这些字段不得称为可管理候选池。

- **生命周期阶段**：LC-1 机会发现 / LC-2 概念验证 / LC-3 小测验证 / LC-4 放量期 / LC-5 稳态运营 / LC-6 衰退/退出。从用户输入推断；推断不出时主动询问，不默认 LC-1。阶段直接影响置信度上限和评分解读，详见 [references/scoring-model.md](../scoring-model.md) “生命周期阶段修正”。
- **卖家画像**：效率型 / 精品型 / 品牌型 / 规模型只是基础姿态。收集可用预算、当前 SKU 数、团队规模、核心能力、经营玩法、账号组织和国家平台拓扑。画像影响决策解读和运营方案，不改变评分或证据置信度。详见 [references/seller-endowment-matching.md](../seller-endowment-matching.md)。用户未提供时保持 `seller-agnostic`：只交付产品基础结论，并并列给出 2-3 条条件化卖家路径及其所需资源，不默认任何路径为真实画像，不得据此确定预算比例、首批数量、多平台扩张、重仓或低分例外。
- **经营玩法与拓扑**：涉及无货源、铺货/精铺、供应链型、品牌路线、精品攻坚、规模大卖、竞品流量承接、授权跟卖、多链接实验、多店矩阵、单国多平台或多国协同时，必须读取 [references/seller-operating-models-and-topologies.md](../seller-operating-models-and-topologies.md)。使用五层画像和约束解除合同，保留产品基础分，另给 `Seller-specific Feasibility`；对侵权、操纵、处罚规避或证据不足的玩法标记 `Blocked`，只给合法替代路径。
- **精品型深度模式**：识别到精品型且用户要求完整调研、打爆、完整运营计划或调研后启动执行准备时，必须读取 [references/boutique-zero-to-one-operating-system.md](../boutique-zero-to-one-operating-system.md)。除产品先天投资质量外，追加精品组织攻坚卡、G0-G10 阶段闸门、打样/测品/测款/采购准备/备货/上市/放量/稳态/退出主计划、九条工作流和规模—成本桥。组织能力不得改写七维评分或突破红线；未来规模降本在兑现前保持假设。

风险偏好默认按”合规稳健”；当用户明确表示愿意承受擦边、封禁、扣分、下架或库存损失时，增加”高风险收益观察池”，但不得把平台禁止、违法、安全不可控或侵权高风险事项包装成合规推荐。缺失信息若不会实质改变方向，使用显式假设继续；若不同解释会推翻结论，先询问用户。

## 常用使用方式

命令入口和自然语言入口等价；命令只用于减少场景误判，不替代对用户目标、国家、平台和风险偏好的判断。完整命令清单见 [references/command-reference.md](../command-reference.md)。

- 品类进入：`评估宠物饮水机是否值得进入美国 Amazon，给我完整报告。`
- 快速初筛：`快速判断这款露营灯值不值得做德国站。`
- 链接反查：`拆解这个 ASIN/商品链接，分析流量、利润、供应链和风险。`
- 多品组合：`比较这 8 个候选，预算 5 万，只选 3 个。`
- 国家比较：`比较这款产品进入美国、日本和德国，给出进入顺序。`
- 趋势/内容：`找近 90 天美国 TikTok Shop 正在增长且可演示的产品方向。`
- 高风险偏好：`成人用品美国 TikTok，商家能接受擦边和下架风险，给合规版和高风险收益池。`
- 竞品监控：`/monitor B0XXXXXX US` 或 `监控这个竞品近 4 周变化，给我告警和动作。`
- 老品诊断：`/diagnose B0XXXXXX US` 或 `这个老品为什么不增长了，按流量、转化、竞品和评论拆。`
- 店铺与老品：`分析我的店铺 SKU 缺口` 或 `给这个老品设计变体扩展方案。`
- VOC/竞品：`编码这些评论与客服数据，找可验证的竞品缺口。`
- 测款：`为这个候选设计 12 周测款、放量和停止条件。` 或 `按事先门槛复盘这轮实验。`
- 精品攻坚：`我们是精品型大卖，调研后给出从打样到放量、规模降本和退出的完整 0→1 作战计划。`

输入不完整时按“模式加载路径”判断是否需要读取 [references/usage-guide.md](../usage-guide.md) 的最小输入清单；批量数据按 [references/input-schemas.md](../input-schemas.md) 规范读取。场景无法精确匹配时先读取 [references/selection-scenarios.md](../selection-scenarios.md)，仍无法判断时读取 [references/universal-scenario-kernel.md](../universal-scenario-kernel.md) 兜底。

## 高密度交付原则

目标是在客户可接受时间内交付专业完整判断。耗时优化靠减少重复路由、背景堆砌、无关证据和装饰性搜索，不靠删减关键判断深度。

默认时间盒：

| 档位 | 目标耗时 | 适用场景 |
|---|---:|---|
| 标准专业报告 | 10-20 分钟 | 常规客户咨询、单品、单国家、单平台、单链接 |
| 深度专业报告 | 20-35 分钟 | 高预算、敏感品类、多候选、复杂竞争或合规不确定 |
| 投委会尽调报告 | 35 分钟以上 | 用户明确要求尽调、重仓决策、复杂多国家/多平台或强合规复核 |

执行规则：

- 先搭建完整决策骨架，再围绕可能改变结论的模块深挖；不要先无差别搜集资料。
- 每个核心模块必须完成一轮决策级深挖：能支撑评分、红线、利润、切入楔子和 Go/Stop。信息不足时给假设、区间、推翻变量和补数动作，不跳过模块。
- 深挖范围由“是否会改变进不进、投多少、怎么切、何时停”决定；会改变结论的点必须深挖，只提供背景感的点压缩。
- 市场需求必须覆盖规模、稳定性、购买动机和搜索/内容信号；竞品必须先分层再抽样深拆头部、腰部、新品/细分突破；VOC 必须输出前三大痛点、严重度、反例、产品化机会和评分影响。
- 利润必须包含三场景、关键变量敏感性、盈亏平衡 ACOS/CPA；缺少报价时用合理区间并列出推翻变量。
- 合规必须核验红线、平台禁限、品类相关规则入口和人工复核项；不做全文法规尽调，但不能只写“有风险”。
- Evidence/Assumption Ledger 服务核心判断链，不硬卡数量；每条证据或假设必须连接结论、评分、红线或动作。Assumption Ledger 记录尚未核验但用于计算或判断的关键假设。

## 场景路由

先用用户目标直接判定主场景、交付层级和横向模块；能从下表确定时，不必先读取完整路由表。场景路由决定重点模块、取证优先级和附表，不要求所有场景套用同一报告目录。

| 用户目标 | 主场景 | 默认输出骨架 | 重点挂载模块 |
|---|---|---|---|
| 值不值得进入、市场进入、完整研究 | 品类投资决策 | 完整投决报告 | 平台、国家、关键词、VOC |
| 拆链接、拆 ASIN、拆竞品 | 商品链接反查 | 完整投决报告 | 页面事实、竞品、VOC、利润 |
| 比较、排序、预算选几个 | 多候选组合 | 完整投决报告 | 横向矩阵、预算组合、硬淘汰 |
| 比较国家或进入区域 | 国家本地化 | 完整投决报告 | 国家矩阵、法规税务、物流利润 |
| 平台适配或平台比较 | 平台适配 | 完整投决报告 | 流量逻辑、费用履约、准入风险 |
| 评论、差评、QA、客服、市场空白 | VOC/竞品情报 | 完整投决报告 | VOC 主题、竞品承诺、切入楔子 |
| 关键词、广告词、Listing 词包 | 关键词策略 | 完整投决报告 | 词簇、意图、机会词、否定词 |
| 监控、月报、异动告警 | 竞品/经营监控 | 完整报告或月报 | 变化、品类弹性阈值、竞品归因、SOV、告警、触发重评、组合联动、动作 |
| 店铺补品、老品扩展、老品诊断 | 经营诊断 | 完整投决报告 | SKU 缺口、根因、修复动作 |
| 测款设计、实验复盘、放量/清退 | 实验与上市后决策 | 完整投决报告 | 假设、指标、Go/Stop、评分回写 |
| 精品单品打爆、0→1完整运营计划 | 精品型单品攻坚 | 完整投决报告 + 0→1主计划 | 组织攻坚卡、G0-G10、九工作流、规模—成本桥 |
| 卖家玩法适配、供应链特权、品牌/精铺/无货源/截流/跟卖/多店 | 卖家经营机制适配 | 完整投决报告 + 卖家可行域 | 五层画像、约束解除合同、玩法风险、Seller-specific Feasibility |
| 单国多平台、多国单平台或多国多平台 | 国家平台拓扑 | 完整投决报告 + 拓扑矩阵 | 渠道角色、迁移折损、协同/蚕食、共享中台、退出顺序 |

若主场景和横向模块已经明确，停止继续路由，直接读取对应专业参考文件。只有场景不明确、国家/平台/对象未覆盖、多场景冲突会改变输出骨架时，才读取 [references/selection-scenarios.md](../selection-scenarios.md)；仍无法判断时，读取 [references/universal-scenario-kernel.md](../universal-scenario-kernel.md) 兜底。

商品链接反查、多候选组合、国家本地化、平台适配、关键词策略和 VOC/竞品属于横向模块，可以相互叠加，也可以与主场景同时启用；它们不占主场景名额。例如“比较 5 个 Amazon US 链接并在 5 万预算内选 3 个”应启用多候选组合作为主场景，并挂载链接反查和美国 Amazon 本地化模块。

场景层只能调整取证优先级、补充指标、附表和测款方式，不得改变以下核心架构：

- 五道前置门槛及红线优先原则；
- 七维权重、0-10 分锚点和加权公式；
- 四档决策阈值与整体/维度置信度约束；
- 产生品类进入判断时的 STEP1-STEP8 商业逻辑。

不要把“长期价值乘法链”直接计算成分数。把需求、点击、转化、复购、利润、供应稳定和合规作为验证链；任何一环薄弱都要转化为风险、条件或实验。

## 必读资源

- [完整] 任何正式报告、demo、压测、本地文件交付前读取 [references/report-style-guide.md](../report-style-guide.md)，确保报告有决策页、证据层、推理层、行动层和 Evidence/Assumption Ledger；快速初筛仅在本地 Markdown、正式客户交付或格式不确定时读取。
- [场景] 场景不明确、国家/平台/对象未覆盖或多场景冲突会改变输出骨架时，先读取 [references/selection-scenarios.md](../selection-scenarios.md)；仍无法判断时读取 [references/universal-scenario-kernel.md](../universal-scenario-kernel.md)。
- [快速][完整] 评分时读取 [references/scoring-model.md](../scoring-model.md)，按统一锚点打分。
- [快速][完整] 需要使用搜索量、净利率、评论壁垒等先验警戒线时读取 [references/benchmark-priors.md](../benchmark-priors.md)，并按国家、平台、品类、价格带和日期校准。
- [场景] 用户使用命令式入口或需要确认交付场景时读取 [references/command-reference.md](../command-reference.md)。
- [快速][完整] 联网取证或利润测算时读取 [references/evidence-and-finance.md](../evidence-and-finance.md)。
- [完整][场景] 系统分析评论、差评、QA、客服、论坛或竞品并识别市场空白时，读取 [references/voc-competitor-intelligence.md](../voc-competitor-intelligence.md)；结构化数据必要时运行 `scripts/analyze_voc.py`。
- [完整][场景] 分析关键词、广告词、流量词、否定词或关键词机会时读取 [references/keyword-strategy.md](../keyword-strategy.md)。
- [完整] 生成完整报告、经营诊断、复盘、国家矩阵或平台适配报告时读取 [references/report-template.md](../report-template.md)，遵循对应结构；快速初筛默认使用本文件内置压缩结构。
- [完整][场景] 指定平台或比较平台时读取 [references/platform-playbooks.md](../platform-playbooks.md)；平台不在既有剧本或平台规则不确定时读取 [references/platform-routing-universal.md](../platform-routing-universal.md)。
- [完整][场景] 输出测试计划、放量条件或复盘方案时读取 [references/validation-playbooks.md](../validation-playbooks.md)；结构化实验数据运行 `scripts/evaluate_experiment.py`。
- [场景] 测款通过后的放量、稳态、衰退、退出或加码决策读取 [references/post-launch-playbook.md](../post-launch-playbook.md)；放量期时间框架需按品类调整，广告结构需匹配阶段，衰退需区分被动/主动性质，组合联动和现金流压力作为否决项。
- [场景] 内容电商、达人矩阵、直播、失败复盘或多候选组合需要判断“是否可复制”时，使用传播分布、失败样本库和多目标辅助排序；这些方法只辅助证据解释，不替代五道门槛和七维评分。
- [场景] “内容传播”是关键短板或最弱假设，且用户提供视频链接、要求复刻打法或验证带货素材时，可建议启用独立 Skill `video-link-breakdown` 深拆（需单独安装）；只有用户明确要求对接时才读取其输出并生成结构化回写建议，不自动改写旧 CIDM 报告。
- [场景] 用户要求持续监控竞品、月报、异动告警或重新深挖触发条件时读取 [references/competitor-monitoring.md](../competitor-monitoring.md)；监控阈值需按品类弹性系数调整，S 级和触发深挖的 A 级竞品需追加能力归因。
- [完整][场景] 输入商品链接、ASIN 或竞品链接时读取 [references/link-reverse-analysis.md](../link-reverse-analysis.md)。
- [完整][场景] 分析供应链、供应商评估、MOQ/交期、质检、包装物流或定制空间时读取 [references/supply-chain.md](../supply-chain.md)。
- [完整][场景] 确定卖家画像、匹配卖家资源禀赋或差异化运营方案时读取 [references/seller-endowment-matching.md](../seller-endowment-matching.md)；卖家画像影响决策解读和运营方案，不改变评分。
- [完整][场景] 产品线延伸、店铺 SKU 结构分析或从已有成功品扩展到相邻品类时读取 [references/product-line-playbook.md](../product-line-playbook.md)。
- [完整][场景] 比较多个候选或受预算/SKU 数量约束时读取 [references/portfolio-decision.md](../portfolio-decision.md)，必要时运行 `scripts/portfolio_selector.py`。
- [场景] 月度测品池、候选组合预算或成功率门槛不清时运行 `scripts/portfolio_break_even.py`，用单测品成本和成功品生命周期收益反推最低成功率；该结果不替代七维评分。
- [完整][场景] 指定国家、比较国家或涉及美国/欧洲/日本/东南亚本地化时读取 [references/country-localization.md](../country-localization.md)；国家不在既有剧本、用户只给区域或本地规则不确定时读取 [references/country-routing-universal.md](../country-routing-universal.md)。跨国家评分比较时读取 [references/country-calibration.md](../country-calibration.md) 获取国家校准锚点；需要特定平台×国家组合的费率、合规和竞争特征时读取 [references/platform-country-cards.md](../platform-country-cards.md)。
- [场景] 需要确定场景重点模块、附表或压缩展示边界时读取 [references/scene-output-protocols.md](../scene-output-protocols.md)。
- [场景] 需要确定输入字段、批量表格或 JSON 结构时读取 [references/input-schemas.md](../input-schemas.md)。
- [场景] 建候选池、做广搜深挖、跨平台交叉验证、早期供应链/IP筛查或生成选品后交接包时读取 [references/candidate-funnel-and-cross-platform-validation.md](../candidate-funnel-and-cross-platform-validation.md)，并运行 `scripts/candidate_funnel.py`。
- [完整] 联网取证前读取 [references/source-routing.md](../source-routing.md)，按问题选择优先来源；快速初筛仅在来源选择不明确时读取。
- [完整][场景] 页面不可访问、工具失败、数据冲突或证据不足时读取 [references/error-and-fallback.md](../error-and-fallback.md)。
- [完整] 需要重复计算利润、贡献利润、盈亏平衡广告率或批次盈亏平衡时运行 `scripts/profit_model.py --help`，不要手算多场景表格。
- [完整] 形成正式七维评分、敏感性封顶或红线阻断时运行 `scripts/score_engine.py`；报告必须引用本次输入与输出，不得手工改写加权总分。
- [场景] TikTok Shop 达人寄样、视频投流、小批量测试或需要从利润反推订单/点击/曝光时运行 `scripts/reverse_funnel.py`；CTR/CVR 缺证据时必须写成假设区间和推翻变量。
- [回归] 做版本升级、demo、压测或质量回归时读取 [references/pressure-test-matrix.md](../pressure-test-matrix.md)，按 10 个标准场景抽样或完整回归。

## 内建能力链

候选发现采用成本分层：`SCAN` 只形成候选和补证计划，不生成正式评分或 GO；只有通过快速供应链与 IP/合规门的对象才能进入 `DILIGENCE`。供应链与 IP/合规都采用两阶段检查：SCREEN 前排除明显不可行或高风险对象，进入前再完成真实报价、包装尺寸、质检、认证、标签/宣称和必要的专业复核。快速门通过只表示未发现明显阻断，不得写成“已合规”“IP 已清”或“供应链已验证”。

投决后的执行延伸只能通过受控交接包完成。交接包必须绑定 ERDG 通过的 `INVESTMENT_CANDIDATE`、证据化卖点、禁止宣称、价格/利润红线、成功/停止条件、回滚和结果回填；所有动作保持 `proposed`，`external_write=false`，不得让页面、广告、达人、物流或采购模块反向覆盖 CIDM 资本结论。

VOC/竞品取证不是独立报告孤岛：高信号发现必须直接连接五道门槛、七维评分、切入楔子和最弱假设。测款也不是附加建议：实验结果必须按原评分版本回写证据状态，必要时重新评分并说明变化来自哪个假设被验证或推翻。

视频分析回写必须记录：原 CIDM 版本和证据日期、受影响维度、原分数、建议分数、变化理由、新增证据/假设编号，以及是否触发五道门槛重判。回写永远是“建议调整”，未经用户确认不得修改旧报告或覆盖历史评分。

## 平台与运营

用户指定平台时只围绕该平台；未指定时基于目标国家选择最相关的 2-4 个平台，不机械罗列所有平台。平台结论可以不同于整体结论。

运营方案必须匹配决策档位，至少包含：目标人群、价格带、首发 SKU、切入楔子、内容角度、流量策略、供应商/质检要求、测试预算或里程碑、停止条件，以及明确不建议做的动作。

## 版式与质量

- 正式报告先用 [references/report-style-guide.md](../report-style-guide.md) 的五层结构组织：结论层、证据层、推理层、行动层、附录层。
- 本地 Markdown 必须包含决策页、正文、Evidence/Assumption Ledger 和自检摘要；不得把聊天内容原样复制成文件。
- 表格控制在 4-6 列，只放短字段；推理放在表格下。
- 核心表格必须有“对决策影响”或“下一步动作”；只罗列数据的表格要移到附录。
- 完整报告在摘要、评分后、风险和运营方案至少各使用一个优先级色块；STEP1-STEP8 每步只在确有关键判断时使用色块，避免装饰性堆叠。
- 本地 Markdown 可使用模板中的 HTML 色块；聊天中若 HTML 渲染不稳定，使用简洁引用块和 `1级/2级/3级关键信息` 标签。
- 完整报告必须包含总分、四档决策、五道门槛、STEP1-STEP8 或对应场景模块、风险、运营方案、假设与数据缺口、Evidence/Assumption Ledger。
- 具体产品报告还必须逐个绑定产品定义、价格/成本口径、竞品或市场证据、国家/渠道适配、合规风险、验证动作和停止条件；只有产品类型而没有这些字段时，标记为候选假设，不得写成已验证推荐。
- 禁止使用“有潜力、竞争激烈、提升质量、做品牌、需要差异化”等空泛结论，除非紧跟证据、商业含义和具体动作。
- 严格执行“工作空间与文件规则”，交付前完成临时目录和中断残留清理检查。

## 执行结束自检

交付前逐项检查；任何必检项失败都先修正，无法修正则在结论中明确披露：

1. 场景、国家、平台、产品边界、**生命周期阶段**、**卖家画像**和时间窗口是否明确；横向模块是否正确叠加。
2. 未知国家是否使用任意国家路由，未知平台是否使用任意平台路由；是否避免把某平台逻辑硬套到另一平台。
3. 是否记录 `CIDM-2026.07`、证据截止日、币种及税费口径。
4. 是否有决策页；最终结论是否为四档之一或经营场景的 Scale/Maintain/Review/Reduce/Stop。
5. 五道门槛是否均已判断，合规/IP/安全/亏损红线是否优先于总分。
6. 七维原始分、权重、加权总分和维度置信度是否正确；风险与竞争是否保持正向计分。
6a. 生命周期阶段是否已确定；整体置信度是否受阶段上限约束；LC-1/LC-2 阶段是否已阻止重仓建议。
6b. 卖家画像是否已确定；运营方案和投资姿态是否按卖家原型差异化；硬淘汰是否检查了卖家能力匹配。
6c. 投资姿态是否严格遵循门槛红线、生命周期上限、分数档位、卖家资源约束的优先级；默认卖家画像是否被禁止用于直接确定备货量和重仓动作。
7. 观察数据、计算结果和分析假设是否分开；关键事实是否有日期和直接来源。
8. 当前价格、费率、法规、税务和物流是否从适用的当前来源核验；冲突证据是否解释。
9. 利润是否包含完整成本并使用统一币种和含税口径；完整报告是否有三场景和关键变量敏感性。
10. 高风险事项是否触发人工复核；是否写明复核角色、问题和进入前必须补齐的资料。
11. 是否完成评分者偏差自检，并保留支持、反对和反例证据。
12. 核心表格是否写出商业含义、对决策影响或下一步动作。
13. 决策是否给出进入条件、停止条件、最弱假设和下一步验证。
14. VOC/竞品任务是否披露原始/去重样本、来源、偏差、反例和对评分/门槛的影响；测款是否事先设定样本、门槛、迭代上限和红线。
15. 输出是否符合所选场景模块；完整报告是否突出重点模块，压缩展示是否仍保留专业判断闭环。
16. 正式报告是否包含 Evidence/Assumption Ledger；关键结论是否能回指证据或假设编号。
17. 用户明确要求保存、报告文件或指定格式时，是否已生成对应交付物并提供可点击路径；未获得文件交付意图时是否保持对话交付。
18. 本地交付物是否按命名规范、目标路径和同名确认规则处理；源文件是否保持只读。
19. 本任务后台进程、临时目录、截图、抓取页、测试文件和缓存是否已清理并验证不存在。
20. 仅在 Skill 版本升级、模型/脚本改动、demo、压测或质量回归时运行 `python3 scripts/test_models.py` 与 Skill 校验；普通报告交付只做结构、证据、计算口径、链接/Markdown 和临时目录自检，不把未运行回归测试写成失败。
21. 发布审计时同时读取 `evaluations/evaluation-catalog.json`、`evaluations/golden/decision-card.md` 与 `evaluations/golden/professional-report.md`；这些合成资产只证明专业工程门，不替代 L4 授权真实回放。
22. 多候选任务是否使用四层漏斗与 SCAN/DILIGENCE 分层；未晋级对象是否避免运行昂贵深挖或正式评分。
23. 跨平台证据是否标明确认、领先、平台错配或冲突，并记录可比口径、独立来源、替代解释与决策影响。
24. 候选是否具有晋级/淘汰、缺失数据、最弱假设、下一步验证、停止与重新进入账本；供应链和 IP/合规是否完成两阶段门。
25. 选品后交接是否绑定 ERDG 通过的投资候选、保持 `proposed` 与 `external_write=false`，且未越过接收专业域主权。

## PLCO 页面执行路由

本 Skill 保留品类/SKU/国家/平台资本姿态、市场需求和投资实验主权。用户进一步要求为我方商品制定或优化标题、主图/图组、详情、落地页、店铺结构、变体、索引或页面转化时，路由 `platform-store-listing-conversion`；可传递关键词、平台/国家、竞品/VOC和上市后证据，但不得把投资评分直接改写为页面方案或转化因果。

## ERDG 共享治理接入

正式决策、跨域交接和状态变更必须通过 `scripts/validate_decision_contract.py` 接入 `ERDG-CONTRACT-2026.07`，并使用 `governance/erdg/adapters/category-investment-decision/adapter.json` 声明 CIDM 主权；ERDG 失败时不得形成生效动作。

## F01 因果证据消费者接入

通过 `integrations/experiment-causal-assessment/adapter.json` 接收与本域用途、CE 门槛、payload、适用范围和有效期绑定的 F01 回执。待签、低等级、过期、范围不符、缺字段或哈希不一致时保持 `unknown`，不得把旧标签、归因或预测升级为因果/增量。F01 只提供合格证据；品类投资姿态、资本预算与进入/追加/收缩/退出主权仍归 CIDM，且 `external_write=false`。

## 运营交付

当用户需要拿结果执行、转交或复盘时，读取[运营交付协议](../../../governance/interaction/operator-delivery.md)，按[专属成果清单](../../../governance/interaction/operator-deliverables.json)中本域条目交付。首屏用经营语言说明结论、理由、限制、下一步与停止条件；必要证据和计算放附录。独立解释不额外触发完整报告，正式决定保持既有专业门槛。

## 跨域边界与双向数据交换

统一读取 [skill-integration-protocol.md](../skill-integration-protocol.md)。CIDM 只接受带对象、版本、证据/计算 ID、允许/禁止用途和状态的结果卡；参与域只提交 `proposed/validated/blocked/inconclusive`，由 CIDM 接受后按原模型重算。结构化批处理读 [data-contract-and-automation.md](../data-contract-and-automation.md)，正式交付读 [professional-report-delivery.md](../output-protocols/professional-report-delivery.md)。

使用 Amazon 或第三方卖家研究工具做候选发现、关键词趋势、评论/VOC、市场空白、变体缺口、新品突破或季节窗口时，必须读取 [opportunity-signal-library.md](../opportunity-signal-library.md) 和 `opportunity-signal-config.json`。外部数据只进入 `candidate/proposed` 信号层；运行 `scripts/validate_opportunity_signal.py` 后才能进入 CIDM 五道门槛。未知值不得填0，同源证据不得重复增信，信号层不得写入投资、备货、页面执行或 `production_ready`。

外部研究运行模式以`external-research-runtime-mode.json`为唯一合同：当前默认使用联网实时研究，MCP/API只保留标准化证据接口，不安装具体供应商客户端，也不是普通研究的运行依赖。Connector不可用时继续联网取证；部分失败仅把受影响证据标为`inconclusive`，不得把空响应写成0。只有取得明确授权、凭据隔离、字段contract test、限流/成本策略和回滚方案后，才允许启用具体Connector。

批量发现、候选池、跨平台验证或从机会信号晋级正式尽调时，必须读取 [candidate-funnel-and-cross-platform-validation.md](../candidate-funnel-and-cross-platform-validation.md)。所有对象依次使用 `DISCOVERY → SCREEN → DEEP_DIVE → INVESTMENT_CANDIDATE`；前两层使用 `SCAN`，后两层使用 `DILIGENCE`。跨平台证据只能标为 `CONFIRMATION / LEADING / FIT_MISMATCH / CONFLICT`，不得把“某平台热、另一平台冷”机械写成真实需求或信息差。结构化候选运行 `scripts/candidate_funnel.py`；漏斗校验失败、早期供应链/IP门阻断或 ERDG 未通过时不得晋级或编译交接包。

第三方字段异常读取 `external-data-field-trap-registry.json` 并运行 `scripts/validate_opportunity_governance.py`；工具部分失败必须输出`ExecutionCompletion=partial`及受影响门槛，禁止“失败→空数组→0→正常评分”。需要把已接受的商品事实与Proof交给PLCO时读取 [cidm-to-plco-packet.md](../cidm-to-plco-packet.md)；快速判断读取 [rapid-decision-card.md](../output-protocols/rapid-decision-card.md)。两类输出均不得覆盖CIDM投资主权。

需要计算新品突破、关键词需求、市场结构、经济可行性、有效供给缺口、可解决产品缺口、流量可复制性或季节窗口时，读取 [opportunity-model-execution.md](../opportunity-model-execution.md)，并运行`scripts/opportunity_signal_engine.py`。阈值必须来自带国家、平台、品类、价格带和日期的校准输入；禁止把示例值固化为全局门槛。

17种用户战术的真实能力层级读取`opportunity-tactic-capability-matrix.json`；配置、共享子模式、跨域路由和独立模型必须分别披露。需要从原始证据形成受控决策卡时运行`scripts/opportunity_decision_pipeline.py`；Adapter错误、Oracle不一致、红线或veto必须阻断，不得绕过后手工拼接正式结果。

机会信号或底层证据失效、撤回、过期或字段口径变化时，读取 [reality-recovery-priority.md](../reality-recovery-priority.md)，并运行`scripts/reality_recovery_engine.py`。受影响动作必须先冻结；共享根因合并为一个恢复批次；全部消费者重算、重过门槛并收到新状态前，不得关闭批次或继续沿用旧Current Effective Decision。

版本发布、模型调整或审计复验时，读取 [opportunity-validation-and-external-gates.md](../opportunity-validation-and-external-gates.md)，运行独立Oracle、13项源码mutation、回放合同和理解度门测试。空模板、合成答卷或实现者自选样本只能测试校验器，不能关闭真实历史回放、非实现者复核或前向实验门。
