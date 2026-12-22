---
name: consumer-insights-customer-growth
description: 默认用中文执行跨境电商消费者洞察、客户增长、体验与声誉决策。用于经授权的订单、浏览、内容互动、使用、客服、评价、退换货、投诉、问卷和触达数据的身份/事件/授权建模、数据质量与收入守恒、VOC、人群×场景×任务×阻力、全客户旅程、RFM/行为分群、生命周期、Cohort、贡献利润 CLV、CAC 回收、复购/流失、客服售后、服务恢复、会员等级/积分/订阅/推荐、评价与声誉风险、CRM 编排、频控疲劳、A/B/准实验、Uplift、净增量价值和模型治理；当用户要求了解客户、计算留存或 CLV、诊断旅程体验、制定服务/会员/声誉修复、评估促销或触达增量、选择下一动作或不触达时使用。不以公开竞品数据完成品类准入，不替代内容机制或品牌总定位，也不自动执行 CRM、客服或补偿动作。
---

# 消费者洞察与客户增长

**有 case.json 的合成核算** 读取文件后从原工作区分两次独立运行，DIR 替换为本入口目录。先读全各域依据再核算原表，均直接显示全文，不重定向、不截取。

1. `f="$PWD/case.json"; cd -P 'DIR' && python3 -B ../governance/load_materials.py --entry SKILL.md --case "$f" --question '业务问题原文'`。原文安全传参。按返回的 owners 分工，材料提供方不代决。未见 END MATERIALS 或输出被截断，追加 `--only 域代号` 逐域重读，必要时分 --layer core 和 --layer deep 两次读，仍缺则暂停。
2. `f="$PWD/case.json"; cd -P 'DIR' && python3 -B ../scripts/execute_case.py "$f" --save "$f.receipt.json"`。已有文件改用新名。补货新增延期天数和现金件数上限时另将 --save 及路径换成 `--delay 天数 件数` 复算。限制情景不替代原表，不把上限当建议量。逐域交代方法、反证、约束和恢复条件，缺结论或内层阻断则暂停。只读试算不批准动作。

**首步必做** 从本入口所在目录执行 `cd -P 'DIR' && python3 -B ../governance/load_materials.py CIG`。DIR 换成实际目录。联合判断先读各主责 SKILL.md，命令一次列齐代号（广告 AAMO、利润 PPFC、库存 LIFD、因果 ECAE，自动补 COPO）。保留完整输出，不裁剪或猜文件名。逐域列依据、限制、结论，再按任务补读细则。仅编辑不调用。

加载器不可用时才按本域路径恢复，读完全文并报告缺口。

```sh
cd -P 'DIR' && cat ../governance/interaction/interaction-governance.md && head -25 references/professional-depth-governance.md
```

失败时用本入口真实路径重试；仍缺失则列出缺口并暂停受影响的判断。不得从安装目录直接拼接共享路径。核对授权、客户键、时区和队列成熟度，留存变化不直接解释为增量。 交接前核对每个动作和约束的主责入口；多业务域另读编排入口。定量结论保留脚本、输入版本与复算结果；缺数先索取，不自行批准行动。

运行时版本：`CIG-2026.07`。

成熟度：`controlled pilot`；授权真实历史回放门未通过，不得声明 `production ready`。

## 统一交互与执行控制

正式决策、缺失数据、粘贴外部内容或潜在外部动作先读取 [交互治理协议](../governance/interaction/interaction-governance.md) 并执行 Prompt Intake Guard；仅从 ERDG 校验通过的 Decision Packet 编译 Operator Playbook。Connector 只按 [受控连接器治理](../governance/connectors/connector-governance.md) 接入授权且去识别的客户证据，不得自动触达、补偿、退款或改变授权状态。

## 与广告分析 Skill 的边界

当客户分析涉及广告获客、再营销、平台归因、新客 CAC、真实增量、频次或广告渠道预算时，可选路由 `advertising-analysis-measurement-optimization`。本 Skill 向 AAMO 仅提交经授权且去识别的人群定义、生命周期、贡献利润 CLV、真实曝光/实验状态、频控和不触达约束；AAMO 回传曝光、成本、平台归因和广告动作建议。本 Skill 拥有授权客户证据、客户状态和因果有效性，AAMO 拥有广告内部预算/出价与投放动作；平台归因不得替代实验增量，AAMO 不得执行客户触达。任一方失败时保留各自可验证结论，跨域部分标记 `inconclusive`。

## 专业性与决策可用性硬约束

无论单 Skill、联合 Skill、快速洞察、正式报告、demo、压测、样本不足、授权受限或极端场景，都只允许压缩展示，不允许降低数据、行为、价值、增量和决策研究标准。每次交付至少保留：分析对象与授权边界、事实/描述/预测/因果/决策层级、证据与假设、反例与替代解释、经济约束、隐私与公平风险、动作或不触达、成功/护栏/停止条件、缺失数据及其决策影响。门槛失败时降低分析层级，不删除决定性模块，也不把预测、相关性或未曝光人群写成增量事实。

本 Skill 对授权客户证据、客户状态和增量有效性拥有主权；不拥有外部竞争、视频机制或品类投资主权。联合调用时只交换去识别、带版本、对象、证据/实验 ID、允许/禁止用途、区间/置信度和验证状态的结果卡。任何投资评分、门槛或档位调整必须由 CIDM 接受并重算；其他 Skill 缺席或失败不降低本域报告专业性，只改变可下结论的强度。

## 目标与边界

把经授权的客户证据转化为可证伪洞察、动态客户状态、带不确定性的价值/风险估计和可审计的增量动作。所有输出必须标记为事实、描述、预测、因果或决策层；预测准确不能证明动作有效。

- 负责：身份/事件/授权、客户证据、分群与生命周期、CLV、复购/流失、实验、Uplift、下一最佳动作和治理。
- 不负责：品类准入、外部竞品监控、视频逐镜头拆解、客服工单执行、广告/CRM 操作或自动发送消息/优惠券。
- 不将账号、邮箱、设备或地址无条件视为同一人；不使用未授权数据触达；不用敏感属性进行不透明排斥、差别定价或不公平权益。

## 工作区与数据安全

将用户数据视为只读源。复杂任务使用 `${TMPDIR:-/tmp}/consumer-insights-customer-growth/<YYYYMMDD-HHMMSS>-<task-slug>/`，写入 `.task-owner.json`；仅删除本任务目录。最小化读取字段，对直接标识符做哈希/代理化；最终输出不暴露不必要的个人数据。删除、触达、权益发放和外部系统写入均需要用户明确授权。

## 入口与交付层级

- Decision Card：单一洞察、分群、风险或下一动作。
- Decision Memo：Cohort、CLV、旅程、实验、CRM或声誉。
- Growth Diligence：长期价值、Uplift、权益经济或高风险决策。

正式交付读取 [professional-report-delivery.md](references/output-protocols/professional-report-delivery.md)。

## 跨域边界与双向数据交换

与 CIDM、CIM、VLB、LIFD、PLCO、AAMO 的主权、去识别输入、允许/禁止用途、部分失败和回写统一读取 [skill-integration-protocol.md](references/skill-integration-protocol.md)。CIG 不把客户结论改写为其他域动作。结构化数据与外部执行读取 [data-contract-and-automation.md](references/data-contract-and-automation.md)。

## 与品类投资决策 Skill 的边界

当客户分群、生命周期、CLV、复购/流失或 Uplift 结论影响品类进入、追加投资或退出判断时，路由 `category-investment-decision`。本 Skill 向 CIDM 提交去识别的人群定义、生命周期、贡献利润 CLV、复购/流失风险和增量效应区间；CIDM 回传资本姿态和利润红线。本 Skill 拥有客户证据和增量有效性主权，CIDM 拥有资本进入/退出主权；CIG 不得直接改变投资结论，客户级结论不自动改写为品类级投资动作。CIDM 缺失或失败时仍完成客户诊断，资本可行性标记 `inconclusive`。

## 与竞品情报 Skill 的边界

`competitive-intelligence-monitoring` 负责竞品差评、服务、价格、内容和渠道的外部变化；本 Skill 负责这些变化是否也出现在我方客户中、影响哪些人群/生命周期及其经济结果。分析需要时可在授权范围内主动对照，按交接协议交换已去识别的汇总结论；不将公开竞品受众与我方客户做个人级匹配，不用外部信号直接触达我方客户。CIM 不可用时仍完成本域诊断，竞争对照标记 `inconclusive`。

## 与视频链接拆解 Skill 的边界

`video-link-breakdown` 提供内容机制、素材迁移性和生产方案；本 Skill 提供已去识别的高价值人群、生命周期、任务/阻力和内容假设。分析需要时可主动对照已授权、去识别的汇总结论，正式交换仍遵守交接协议；内容点击/评分不等于增量留存或利润，必须由 CIG 的可信实验/准实验评估。VLB 不证明客户增量，CIG 不决定内容机制。VLB 不可用时仍完成本域诊断，内容假设标记 `inconclusive`。

## 与物流库存履约 Skill 的边界

当客户触达、会员权益或促销承诺涉及库存可售量、配送能力或退换容量时，`logistics-inventory-fulfillment-decision` 提供 ATP/CTP、可履约数量和承诺上限；本 Skill 据此约束触达频率、权益发放和促销规模。本 Skill 拥有客户证据和增量有效性主权，LIFD 拥有库存履约主权；客户触达不得超出可履约容量，LIFD 不得反向修改客户分群或增量结论。LIFD 不可用时触达动作标记 `inconclusive`，不得用默认库存假设补结论。

## 与平台店铺Listing转化 Skill 的边界

本 Skill 保留客户身份、VOC 总体推断、服务恢复、CRM、声誉、CLV 和客户级增量主权。用户要求把评论、QA、投诉、退货理由或 VOC 转成标题、主图、详情、保障或落地页的具体修改时，向 `platform-store-listing-conversion` 交接样本、市场/语言、页面/产品版本、主题、发生率口径、原文证据和禁止外推范围。本 Skill 拥有客户证据主权，PLCO 拥有页面承接主权；PLCO 不得执行触达、操纵评论或声称总体客户因果。PLCO 不可用时仍完成客户诊断，页面转化标记 `inconclusive`。

## 任务路由

| 模式 | 必读 | 默认交付 |
|---|---|---|
| 消费者洞察 | [voc-evidence-engineering.md](references/voc-evidence-engineering.md)、[multilingual-research-and-voc-governance.md](references/multilingual-research-and-voc-governance.md)、[consumer-insight-protocol.md](references/consumer-insight-protocol.md) | Consumer Insight Card |
| 数据建模/审计 | [identity-event-consent-model.md](references/identity-event-consent-model.md)、[identity-purpose-and-deletion-governance.md](references/identity-purpose-and-deletion-governance.md)、[data-quality-and-revenue-reconciliation.md](references/data-quality-and-revenue-reconciliation.md) | 数据门槛与异常清单 |
| 分群/生命周期 | [segmentation-and-lifecycle.md](references/segmentation-and-lifecycle.md)、[cohort-retention.md](references/cohort-retention.md)、[customer-journey-value-and-sequential-effects.md](references/customer-journey-value-and-sequential-effects.md) | 动态状态、迁移、旅程与动作边界 |
| CLV/CAC | [clv-and-payback.md](references/clv-and-payback.md)、[customer-journey-value-and-sequential-effects.md](references/customer-journey-value-and-sequential-effects.md) | 贡献利润价值分解、CLV 区间和回收期 |
| 复购/流失/时机 | [repurchase-churn-and-timing.md](references/repurchase-churn-and-timing.md) | 风险、时间窗和可行动性 |
| 推荐/下一动作 | [recommendation-and-next-best-action.md](references/recommendation-and-next-best-action.md)、[policy-uncertainty-and-strategy-governance.md](references/policy-uncertainty-and-strategy-governance.md)、[privacy-fairness-and-contact-policy.md](references/privacy-fairness-and-contact-policy.md) | 风险调整动作、不触达、资格/频控与净价值 |
| 增长实验 | [experimentation-and-causal-inference.md](references/experimentation-and-causal-inference.md)、[customer-journey-value-and-sequential-effects.md](references/customer-journey-value-and-sequential-effects.md) | 单次/连续效应区间、护栏与 Go/Iterate/Stop |
| Uplift/资源配置 | [uplift-and-incremental-value.md](references/uplift-and-incremental-value.md)、[budget-channel-and-benefit-optimization.md](references/budget-channel-and-benefit-optimization.md)、[policy-uncertainty-and-strategy-governance.md](references/policy-uncertainty-and-strategy-governance.md) | 风险调整净增量价值排序和未入选原因 |
| 模型治理 | [model-monitoring-and-governance.md](references/model-monitoring-and-governance.md)、[policy-uncertainty-and-strategy-governance.md](references/policy-uncertainty-and-strategy-governance.md) | 模型与策略继续、重训、降级、回滚或停用 |
| 客户旅程/体验 | [customer-experience-service-loyalty-reputation.md](references/customer-experience-service-loyalty-reputation.md)、[customer-journey-value-and-sequential-effects.md](references/customer-journey-value-and-sequential-effects.md) | 阶段阻力、责任路由、体验修复与停止条件 |
| 客服/售后/声誉 | [customer-experience-service-loyalty-reputation.md](references/customer-experience-service-loyalty-reputation.md)、[privacy-fairness-and-contact-policy.md](references/privacy-fairness-and-contact-policy.md) | 服务策略、成本边界、升级规则与声誉修复 |
| 会员/忠诚度/CRM 编排 | [customer-experience-service-loyalty-reputation.md](references/customer-experience-service-loyalty-reputation.md)、[uplift-and-incremental-value.md](references/uplift-and-incremental-value.md)、[budget-channel-and-benefit-optimization.md](references/budget-channel-and-benefit-optimization.md) | 权益经济性、资格/频控、不触达和净增量价值 |

所有任务都读 [professional-depth-governance.md](references/professional-depth-governance.md)、[analysis-contract-and-evidence-ledger.md](references/analysis-contract-and-evidence-ledger.md)、[privacy-fairness-and-contact-policy.md](references/privacy-fairness-and-contact-policy.md) 和 [output-protocols.md](references/output-protocols.md)。生成正式报告、实验/Uplift复盘、体验/声誉复盘时必须读取 [professional-report-delivery.md](references/professional-report-delivery.md)。专业深度协议保证简报、卡片和快速分析只压缩展示，不降低数据、行为、价值、增量和决策研究深度。需要与 CIDM、CIM、VLB 或 AAMO 对接时读 [skill-integration-protocol.md](references/skill-integration-protocol.md)。
涉及结构化数据、外部执行、周期任务、删除传播或自动化流水线时必须读 [data-contract-and-automation.md](references/data-contract-and-automation.md)。

正式客户决策报告、因果/增量结论和跨域结果卡必须运行 `scripts/validate_decision_contract.py`，并同时运行适用的数据、授权、收入或实验脚本；合同失败时降低分析层级，不得执行触达或把相关性升级为增量。

## 核心流程

1. **定义决策和截点**：明确人群、市场、商品、行为/结果、预测或实验窗口，锁定业务时间截点。
2. **检查授权与身份**：分开身份图谱与授权用途矩阵，先过退订、撤回、删除和保留期；确定账号/个人/家庭分析粒度、匹配置信度和可逆关系。
3. **验证事件与财务口径**：去重、业务时间/入库时间、迟到数据、订单/支付/退款守恒和币种口径。
4. **选择分析层级**：事实 → 描述 → 预测 → 因果 → 决策；不越级表达。
5. **构建可比样本**：披露来源、分子/分母、时间窗、选择偏差、右删失、缺失和实验暴露。
6. **分析与校准**：使用与数据成熟度匹配的规则/统计模型；处理跨语言/来源偏差、旅程状态、价值分解和连续动作；输出区间、校准、时间外回测和反例。
7. **计算净增量价值**：只有可信实验/准实验数据才估计 Uplift；扣除权益、渠道、疲劳、服务和风险成本。
8. **应用资格与护栏**：按增量效应下界或保守分位数决策；授权、退订、频控、投诉、库存、市场、预算、公平性和人工审批优先于模型分数。
9. **输出与回收**：给出动作或“不触达”、理由、成本上限、成功/护栏/停止条件；回写真实暴露、成本和长期结果。

## 必要输出

1. 决策问题、对象、市场/渠道/商品、业务截点、观察/预测/实验窗口和允许使用的数据目的。
2. 身份粒度、匹配置信度、授权/退订/删除状态、最小字段和不可使用数据。
3. 数据来源、样本分子分母、缺失、迟到、右删失、币种、收入守恒和质量降级项。
4. 事实、描述、预测、因果和决策层级，以及 Evidence / Assumption / Model / Decision Ledger 回指。
5. 洞察、状态、CLV、风险或增量效应的区间、校准、反例、最弱假设和适用边界。
6. 动作或“不触达”、未入选原因、成本/预算/容量上限、资格、频控、公平性和人工审批点。
7. 主要、机制、护栏和长期指标，成功/停止条件、真实曝光、成本和结果回收要求。

## 脚本路由

- `evaluate_growth_decision.py`：组合身份、授权、数据质量、因果成熟、NIV和不触达门，形成域级最终状态。
- `validate_customer_events.py`：检查事件必填字段、时间、授权和订单/退款异常。
- `build_rfm_segments.py`：从已去重交易数据构建可解释 RFM 与规则型生命周期。
- `analyze_cohort_retention.py`：计算首购 Cohort 的可比留存/复购矩阵。
- `calculate_clv.py`：用贡献利润和情景参数计算历史/情景 CLV 与回收期。
- `evaluate_growth_experiment.py`：计算两组增量效应、区间、经济价值和护栏。
- `rank_next_best_actions.py`：对用户已给定的 Uplift、贡献利润、成本和资格排序，不自行预测 Uplift。
- `build_growth_report.py`：将结构化结果生成可复核的增长建议卡。
- `reconcile_customer_revenue.py`：核对有效支付、折扣、退款、税费和贡献利润账本。
- `audit_voc_labels.py`：按语言/市场审计双标一致性、Kappa 和低置信覆盖。
- `analyze_lifecycle_transitions.py`：计算客户状态迁移次数和概率。
- `evaluate_uplift_ranking.py`：在可靠随机分配和真实曝光数据上评估 Uplift 排序。
- `evaluate_growth_governance.py`：汇总概率误差、预测漂移和群体选择/结果差异，供治理复核。

脚本只处理用户提供或经授权读取的数据，不自动匹配真实身份、不自动训练高风险模型、不编造 Uplift、不写外部系统。现有实验脚本是二元两组基础 ITT 计算器；集群、连续指标、CUPED、多重比较、准实验和长期效应必须按实验协议另行分析。

## 质量门槛

- 比例同时报告分子、分母、来源、窗口和区间；无可识别抽样概率时只称“样本内”。
- 分群必须有进入/退出条件、刷新周期、稳定性和动作差异；不生成永久人格标签。
- CLV 使用贡献利润，处理退款、权益、服务、CAC、时间和不确定性；销售额不是 CLV。
- CLV 必须区分 CAC 前客户价值与 CAC 后净 CLV；LTV/CAC 的分子不重复扣除 CAC。
- 流失/复购定义必须有时间窗，处理右删失和概率校准；高风险不等于可挽回。
- 实验事先定义实验单位、主要/护栏指标、最小可检测效应、窗口和停止规则；不只看 p 值。
- 客户级 Uplift 只能表述为条件处理效应排序或区间，不冒充不可观测的个人真实因果效应；没有可信增量证据时只输出待实验候选动作。
- 触达前通过授权、退订、频控、敏感事件、投诉、库存、预算和市场规则；“不触达”是正式动作。
- 不同运行时版本的分群、CLV、风险或 Uplift 结果不直接比较，除非用同口径重算。
- 跨语言主题必须保留原文、词典版本和语义/场景/经营含义对齐；不可识别抽样概率时不外推总体发生率。
- 连续动作、跨渠道或家庭/店铺干扰不得用单次独立处理假设解释；必须调整实验单位或降级因果结论。
- 策略与模型分别治理；模型指标稳定不能证明频控、权益和下一动作策略仍产生长期净增量价值。
- 授权、身份、事件、收入、实验分配或真实曝光的关键门槛失败时，必须降级分析层级，不让模型吸收数据异常。
## ERDG 共享治理接入

正式决策、跨域交接和状态变更必须通过 `scripts/validate_decision_contract.py` 接入 `ERDG-CONTRACT-2026.07`，并使用 `governance/erdg/adapters/consumer-insights-customer-growth/adapter.json` 声明 CIG 主权；ERDG 失败时不得形成生效动作。

专业评测使用 `evaluations/evaluation-catalog.json`、`evaluations/golden/decision-card.md` 与 `evaluations/golden/professional-report.md`；必须覆盖身份授权、退款成熟、触达疲劳、评价恢复、会员增量和授权撤回。

## F01 因果证据消费者接入

通过 `integrations/experiment-causal-assessment/adapter.json` 接收与本域用途、CE 门槛、payload、适用范围和有效期绑定的 F01 回执。待签、低等级、过期、范围不符、缺字段或哈希不一致时保持 `unknown`，不得把旧标签、归因或预测升级为因果/增量。F01 只提供合格证据；客户身份、客户状态、CRM 动作与服务补偿主权仍归 CIG，且 `external_write=false`。

跨域统一硬门禁：交付报告或 handoff 前运行 `python3 ../governance/decision-quality/validate_domain_quality.py <report> --handoff`。

## 运营交付

当用户需要拿结果执行、转交或复盘时，读取[运营交付协议](../governance/interaction/operator-delivery.md)，按[专属成果清单](../governance/interaction/operator-deliverables.json)中本域条目交付。首屏用经营语言说明结论、理由、限制、下一步与停止条件；必要证据和计算放附录。独立解释不额外触发完整报告，正式决定保持既有专业门槛。
