<picture><source media="(max-width: 760px)" srcset="guides/assets/mobile/cover.svg"><img src="guides/assets/decision-lab.svg" alt="CrossBorder Decision Lab · 跨境电商全链路经营决策系统"></picture>

[English](README.en.md) · [快速开始](#如何使用) · [BROOK 案例](#brook-联合推演) · [系统结构](#系统结构) · [专业能力](#专业能力) · [验证与边界](#当前能力) · [维护规则](RULES.md)

> 竞品降价、退款上升、到货又延迟，还能加广告吗？用 14 个专业域核对利润、库存和准入条件，追溯每个判断的依据与停止条件。
>
> **受控试点** · 可核算和复核。生产自动决策、高风险用途及外部写入均未开放。
## 先完成一个经营任务
| 你想解决的问题 | 可先得到什么 |
|---|---|
| 广告有单但不赚钱 | 净收入、广告前后贡献、缺数与优先检查 |
| 商品值不值得小预算测 | 单位贡献、保本订单和流量、待验证门槛 |
| 现在补不补货、补多少 | 数量情景、库存缺口、排期与现金约束 |
| 竞品降价，要不要跟价 | 对比促销期限、可比规格和跟价后的单位贡献 |
| 达人寄样后还能加广告吗 | 扣除寄样后的可售量、可承接订单和停止条件 |

**初次使用** · [运行样例](guides/getting-started.md) → [准备脱敏输入](guides/input-and-privacy.md) → [核对真实资料](guides/field-pilot.md)

**专业复核** · [决策闭环](#连续经营决策闭环) → [BROOK 案例](#brook-联合推演) → [复算与验收](guides/field-pilot.md#复算与验收)
## BROOK 联合推演
**合成案例** · 美国宠物饮水机竞品从 89 美元降到 69 美元。跟价、退款率升至 18%、到货推迟至第 20 天时，达人带来的需求能兑现多少？

| 美元，数量除外 | 基准 0000000 | 七项风险叠加 1111111 |
|---|---:|---:|
| 历史 500 单活动贡献 | 8,145 | −5,985 |
| 现金谷底 | 3,673.18 | −977.70 |
| 未来 21 天发货 / 失销件数 | 407 / 0 | 355 / 215 |
| 维持投放的预测贡献 | 4,974.63 | −7,178.35 |

基准方案在压力下贡献降至 **−754.25 美元**。减半投放和仅保留自然与达人两种方案通过经营约束，但准入待审，均不能放量。详见[三档测算与恢复条件](guides/field-pilot.md#brook)。
## 系统结构
### 专业能力协作架构
实线展示主要交接，虚线展示跨域约束与反馈。例如，达人寄样先占库存，可履约量会反过来限制广告扩量。

<picture><source media="(max-width: 760px)" srcset="guides/assets/mobile/domains.svg"><img src="guides/assets/mobile/rule.svg" alt="COPO 分配经营问题 · 竞争、客户、财务与准入并行核查 · 投资与产品 · CIDM 确定投入边界 · PIPM 定义产品规格 · 供应与履约 · SPPQ 核验质量与产能 · LIFD 确认可履约量 · 营销与增长 · 寄样先扣库存，再核定投放量 · 用退款和复购结果复核利润 · 全程复核 · ERDG 治理 · ECAE 因果资格 · LCCA 本地适用性"></picture>
```mermaid
flowchart LR
    U["经营问题 · 事件 · 新证据"] --> COPO["COPO<br/>跨域经营姿态与决策编排"]
    COPO --> CIM["CIM<br/>竞争事实"]
    COPO --> CIG["CIG<br/>客户、体验与增长"]
    COPO --> CIDM["CIDM<br/>资本与组合决策"]
    COPO --> LTMA["LTMA<br/>合规与市场准入"]
    COPO --> PPFC["PPFC<br/>定价、利润与现金"]

    CIDM --> PIPM["PIPM<br/>产品定义"]
    PIPM --> SPPQ["SPPQ<br/>供应采购生产质量"]
    LTMA -.准入与持续合规.-> SPPQ
    PPFC -.经济与现金边界.-> SPPQ
    SPPQ --> LIFD["LIFD<br/>物流、库存与履约"]

    LIFD --> MBCM["MBCM<br/>营销、品牌与活动"]
    MBCM --> VLB["VLB<br/>内容创意"]
    MBCM --> CAPM["CAPM<br/>达人联盟"]
    VLB --> PLCO["PLCO<br/>平台与转化"]
    VLB --> AAMO["AAMO<br/>广告测量"]
    CAPM --> PLCO
    CAPM --> AAMO
    PLCO --> O["客户、伙伴与经营结果"]
    AAMO --> O
    CIG --> O
    CAPM -.寄样占用与新增需求.-> LIFD
    LIFD -.可履约销量.-> AAMO
    AAMO -.广告后贡献.-> PPFC
    CIG -.退款与复购.-> PPFC
    O --> REVIEW["经营复盘与选择性重算<br/>资本 · 经济 · 竞争<br/>质量 · 合规"]
    REVIEW -->|新证据 · 新约束 · 新周期| COPO

    ERDG["ERDG 治理控制面<br/>对象 · 证据 · 计算 · 经济 · 风险 · 状态 · 参数 · 血缘"] --> Q["资格与边界汇合<br/>合同与红线校验<br/>因果与增量资格<br/>本地化适用性资格"]
    ECAE["ECAE<br/>实验、因果与增量资格"] --> Q
    LCCA["LCCA<br/>作用域、时效与迁移上限"] --> Q
    Q -.全周期治理与资格边界.-> COPO
    Q -.Claim 与本地化边界.-> O
    REVIEW -.结果回放与参数校准.-> ERDG
    REVIEW -.实验诊断与复现.-> ECAE
    REVIEW -.动态事实与迁移校准.-> LCCA
    classDef control fill:#173954,stroke:#173954,color:#ffffff
    class COPO,ERDG control
```
十四项专业能力与 ECAE、LCCA、ERDG 均处于当前受控试点范围。各专业能力保留最终专业主权；ECAE 只裁定实验设计、因果/增量 Claim 资格与证据等级，LCCA 只裁定本地化作用域、动态事实新鲜度、可比性和迁移上限；COPO 只负责编排、冲突升级，以及在各 owner 已批准结论和资源边界内合成协同姿态与安排顺序。它们均不越权批准资本、替代专业结论或执行外部写入。
### 连续经营决策闭环
下图展示有条件的主路径。G0 检查证据，G2 联审产品、供应、经济与准入，G5 追踪哪些判断需要重算。任何阶段的阻断都优先于后续行动。

<picture><source media="(max-width: 760px)" srcset="guides/assets/mobile/cycle.svg"><img src="guides/assets/mobile/rule.svg" alt="G0  核验证据 · 证据不足时，列出缺口 · 限定还能继续的分析范围 · 确定投入与退出条件 · 先定预算与停止规则 · 再明确产品和供应要求 · G2  联合审查 · 产品、供应、经济与准入联审 · 准入待审时暂停相关行动 · 履约与投放 · 异常批次先隔离，重算可售量 · 再复核依赖库存的投放计划 · G5  复盘与重算 · 根据经营结果重算受影响项 · 复核追加、维持、收缩或退出"></picture>
```mermaid
sequenceDiagram
    actor U as 用户/经营事件
    participant COPO as COPO
    participant CIM as CIM
    participant CIG as CIG
    participant CIDM as CIDM
    participant PIPM as PIPM
    participant SPPQ as SPPQ
    participant LTMA as LTMA 合规与市场准入
    participant PPFC as PPFC
    participant LIFD as LIFD
    participant M as 品牌·内容·达人·页面·广告
    participant E as ERDG
    U->>COPO: 问题、事件或新证据
    par 事实与约束
      COPO->>CIM: 竞争事实
      COPO->>CIG: 客户证据
      COPO->>PPFC: 经济与现金边界
      COPO->>LTMA: 合规与准入
    end
    COPO->>E: Gate G0 证据资格
    E-->>COPO: 通过 / 降级 / 阻断
    break 证据不足以继续
      COPO-->>U: 返回缺口与可继续的分析范围
    end
    COPO->>CIDM: 资本姿态
    CIDM-->>COPO: 预算、停止与退出边界
    COPO->>PIPM: 产品定义
    PIPM-->>COPO: Product Definition Packet
    par 产品落地
      COPO->>SPPQ: 供应、样品、产能与质量
      COPO->>PPFC: 产品经济重算
      COPO->>LTMA: 产品正式准入
    end
    COPO->>E: Gate G2 产品—供应—经济—准入
    E-->>COPO: 通过 / 部分接受 / 阻断
    break 准入待审或存在红线
      COPO-->>U: 暂停相关行动，交专业负责人
    end
    opt 批次质量异常
      SPPQ->>LIFD: 隔离批次并重算可售量
      LIFD-->>COPO: 标记下游投放假设失效
    end
    SPPQ->>LIFD: 合格批次、产能与交期
    LIFD-->>COPO: ATP/CTP、履约与逆向计划
    COPO->>M: 定位、内容、达人、页面与广告并行协作
    Note over COPO,E: 回放时由独立保管人留存预测摘要与截止时间
    M-->>CIG: 转化、获客、服务与伙伴结果
    CIG-->>COPO: Outcome Packet
    par 经营复盘
      COPO->>PPFC: 实际经济重算
      COPO->>CIM: 竞争变化复盘
      COPO->>SPPQ: 质量与供应恢复
      COPO->>LTMA: 持续合规复盘
    end
    COPO->>E: Gate G5 血缘闭合与选择性重算
    E-->>COPO: child cycle 与影响闭包
    COPO->>CIDM: 实际经营结果
    CIDM-->>COPO: 追加 / 维持 / 收缩 / 退出
    COPO-->>U: 返回复核状态、有效版本与下一步
```
连续时序只展示跨阶段主链；市场能力组中的五项专业能力仍各自拥有主权，并通过标准 Packet 交接。完整能力注册表位于 [`governance/domain-architecture-registry.json`](governance/domain-architecture-registry.json)。全系统统一使用 v2 交接与 Decision Cycle；旧 v1 运行主链已经退役。
### 经营数据与专业计算
<picture><source media="(max-width: 760px)" srcset="guides/assets/mobile/data.svg"><img src="guides/assets/mobile/rule.svg" alt="合并经营记录 · 订单与结算、采购与库存 · 广告与客户队列 · 统一口径并核对来源 · 按账号、站点、SKU、币种 · 和经营日核对总额与成熟窗口 · 缺数或冲突 · 补证或标记暂估，限制用途 · 核对通过后计算 · 核算成本、净收入与费用 · 复核贡献、现金谷底和失销"></picture>
```mermaid
flowchart LR
    A["汇集经营数据"] --> K["统一核算口径"] --> D["核对数据"]
    D -->|可核算| F["核算成本与收入"] --> G["测算贡献与风险"] --> J["专业复核与回放"]
    D -.缺数或冲突.-> H["补证或限制暂估用途"]
    classDef control fill:#173954,stroke:#173954,color:#ffffff
    class D control
    %% Reserve the right edge for GitHub diagram controls.
    J ~~~ gutter["#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;"]
    style gutter fill:none,stroke:none
```

<details><summary>数据来源、核算口径与计算方法</summary>

- 汇集订单、结算、退款、采购、汇率、批次、在途、广告、活动和客户队列数据。
- 按账号、站点、SKU、币种和经营日对齐，核对来源、总额与成熟窗口。缺数或冲突时补证，或标记为暂估并限制用途。
- 按先进先出或移动平均法核算批次成本，计算净收入并分摊费用，再复核广告前后贡献、现金谷底和失销。

</details>

[四表对账](guides/decision-validation.md)可以检查算术一致性。追溯到批次、促销、汇率和归因还需[来源台账](guides/stress-audit.md)。平台连接器目前仅定义合同，真实导出需逐版本验证。
### 跨域经营约束与情景推演
<picture><source media="(max-width: 760px)" srcset="guides/assets/mobile/scenarios.svg"><img src="guides/assets/mobile/rule.svg" alt="比较三档投放 · 维持投放、减半、仅自然与达人 · 扣除寄样和隔离库存后重算 · 核验六项约束 · 现金、压力利润、保本量 · 质量、库存与留存 · 未通过时重算 · 记录原因，调整假设后再测 · 通过后核验准入 · 比较贡献与失销，准入待审 · 则阻断放量并交专业复核 · 准入确认后 · 交负责人审核，不自动执行"></picture>
```mermaid
flowchart LR
    A["比较三档投放"] --> B["按可售量重算"] --> D["核验经营约束"]
    D -->|通过| E["比较贡献与失销"] --> F["核验市场准入"]
    F -->|确认| H["负责人审核"]
    D -.未通过.-> R["调整假设后重算"]
    F -.待审.-> G["阻断放量并复核"]
    classDef control fill:#173954,stroke:#173954,color:#ffffff
    class D control
    %% Reserve the right edge for GitHub diagram controls.
    H ~~~ gutter["#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;#160;"]
    style gutter fill:none,stroke:none
```

<details><summary>三档投放方案、六项约束与放量条件</summary>

- 分别模拟维持投放、投放减半、仅靠自然流量与达人。逐日扣除寄样和隔离库存，按可售量重算贡献。
- 核验现金、压力利润、保本量、质量、库存和留存。未通过时记录失败原因，调整假设后重算。
- 通过后比较贡献并记录失销。市场准入未确认时阻断放量，交专业复核。确认后仍须负责人审核，禁止自动执行。

</details>

BROOK 回归将各域结果、门槛和版本绑定到同一请求。替换专业结果后，旧回执会失效。临时密钥仅验证该流程，不能证明已获得独立审批。
## 专业能力
按“需要做什么决策”选择主 Skill。每个 Skill 的平台覆盖、专业模型、执行流程、输入输出和失败边界，可点下方缩写查看。窄屏上可左右滑动表格。

- **机会与产品** · [CIDM](category-investment-decision/SKILL.md) · [CIM](competitive-intelligence-monitoring/SKILL.md) · [PIPM](product-innovation-product-management/SKILL.md)
- **供应与准入** · [SPPQ](supplier-procurement-production-quality-decision/SKILL.md) · [LTMA](legal-tax-intellectual-property-market-access-decision/SKILL.md) · [LIFD](logistics-inventory-fulfillment-decision/SKILL.md)
- **营销与增长** · [MBCM](marketing-brand-campaign-management/SKILL.md) · [VLB](video-link-breakdown/SKILL.md) · [CAPM](creator-affiliate-partnership-management/SKILL.md) · [PLCO](platform-store-listing-conversion/SKILL.md) · [AAMO](advertising-analysis-measurement-optimization/SKILL.md) · [CIG](consumer-insights-customer-growth/SKILL.md)
- **财务与跨域协作** · [PPFC](pricing-profit-finance-cashflow-decision/SKILL.md) · [COPO](cross-domain-operating-posture-orchestration/SKILL.md)

| Skill | Runtime | 主要解决的问题 | 专业入口 |
|---|---|---|---|
| **CIDM** | `CIDM-2026.07` + `OSL-v1` | 比较品类投入、保本销量与退出条件，外部信号只生成候选。 | [品类投资决策](category-investment-decision/SKILL.md) |
| **CIM** | `CIM-2026.07` | 区分临时优惠与持续降价，核对竞品、时间和可比规格。 | [竞品情报监控](competitive-intelligence-monitoring/SKILL.md) |
| **PIPM** | `PIPM-2026.07` | 将机会转成规格、MVP 和路线图，校验公差链与包装计量单位。 | [产品创新与产品管理](product-innovation-product-management/SKILL.md) |
| **SPPQ** | `SPPQ-2026.07` | 评估供应商、采购与产能，判断异常批次的隔离、放行和恢复条件。 | [供应商、采购、生产与质量](supplier-procurement-production-quality-decision/SKILL.md) |
| **LTMA** | `LTMA-2026.07` | 识别法律、税务、知识产权及准入缺口，区分待审与已获确认。 | [法律、税务、IP 与市场准入](legal-tax-intellectual-property-market-access-decision/SKILL.md) |
| **LIFD** | `LIFD-2026.07` | 核实在途可售日、箱规和产能，判断补货、调拨、履约与失销风险。 | [物流、库存与履约](logistics-inventory-fulfillment-decision/SKILL.md) |
| **MBCM** | `MBCM-2026.07` | 确定品牌定位与上市节奏，区分固定和变动费用，复算活动压力保本点。 | [营销、品牌与活动](marketing-brand-campaign-management/SKILL.md) |
| **VLB** | `VLB-2026.07` | 拆解视频机制与迁移条件，核算素材投入和可承受获客成本。 | [内容创意与传播](video-link-breakdown/SKILL.md) |
| **CAPM** | `CAPM-2026.07` | 评估达人报价、寄样消耗、需求峰值、授权、联盟结算与退出。 | [达人与联盟经营](creator-affiliate-partnership-management/SKILL.md) |
| **PLCO** | `PLCO-2026.07` | 检查主推变体库存及流量承接，定位店铺、主图与详情页转化问题。 | [平台、店铺与转化](platform-store-listing-conversion/SKILL.md) |
| **AAMO** | `AAMO-2026.07` | 核对成熟贡献与重复归因，制定预算、扩量和停止条件。 | [广告分析、测量与优化](advertising-analysis-measurement-optimization/SKILL.md) |
| **CIG** | `CIG-2026.07` | 按经营时区核对留存队列，识别复购阻力与增量证据缺口。 | [消费者洞察与客户增长](consumer-insights-customer-growth/SKILL.md) |
| **PPFC** | `PPFC-2026.07` | 复算定价、贡献、汇率及回款影响，判断现金谷底与资金缺口。 | [定价、利润、财务与现金流](pricing-profit-finance-cashflow-decision/SKILL.md) |
| **COPO** | `COPO-2026.07` | 校验路由、回执与依赖，升级冲突，按已批准的边界安排协作顺序。 | [跨域经营姿态与决策编排](cross-domain-operating-posture-orchestration/SKILL.md) |
## 全局决策基础设施
共享底座不拥有业务最终决策主权：

| 基础设施 | Runtime | 主要解决的问题 | 专业入口 |
|---|---|---|---|
| **ECAE** | `ECAE` · `controlled_pilot` | 实验是否可执行、因果量是否可识别、结果可声称到什么等级、何时必须降级或重做？ | [实验与因果评估](experiment-causal-assessment/SKILL.md) |
| **LCCA** | `LCCA-2026.07` · `controlled_pilot` | 事实是否适用于目标市场和时点、口径是否可比、参数如何转换、跨市场结论最多能迁移到什么程度？ | [本地化与国家校准](localization-country-calibration/SKILL.md) |
| **ERDG** | `ERDG-CONTRACT-2026.07` | 校验证据、计算、决策状态与跨域交接。 | [治理合同](governance/erdg/ERDG.md) |

十四项专业能力通过 [`ERDG-CONTRACT-2026.07`](governance/erdg/ERDG.md) 共享底层决策原则；[ECAE](experiment-causal-assessment/SKILL.md) 统一实验协议、估计量、CE0—CE5 证据等级、诊断、复现和因果 Claim 上限；[LCCA](localization-country-calibration/SKILL.md) 统一作用域、动态事实、币税单位时区转换、可比性和迁移等级。ERDG 负责结构安全、确定性公共计算和跨域合同校验；各专业能力继续拥有自己的模型、阈值与最终业务决策。

模型交互前由 [`Prompt Intake Guard`](governance/interaction/interaction-governance.md) 把请求路由为回答、补数、研究、计算或阻断；ERDG 通过后的 Decision Packet 才能编译为面向运营的 Operator Playbook。动态平台知识使用带来源、证据等级、复核日和失效条件的 [平台知识卡](governance/platform-knowledge/platform-knowledge-contract.md)；外部数据按 [Connector 合同](governance/connectors/connector-governance.md) 接入，当前均为只读合同，不授权外部写入。

<details><summary>八项决策治理原则</summary>

1. **证据与反证**：观察、用户输入、授权数据、外部基准、推断和假设分开记录。
2. **数学与守恒**：利润、增量、容量、组合和风险通过可复算模型计算。
3. **专业主权**：资本、广告、客户、页面、履约、内容、伙伴和品牌结论不互相越权。
4. **版本与血缘**：对象、证据、计算、结论和动作均保留版本与来源。
5. **连续追问**：新信息只重算受影响部分，不静默覆盖历史判断。
6. **动作闭环**：每个结论绑定责任人、资源、观察窗、成功条件、停止和回滚。
7. **失败治理**：缺失、冲突、污染、异常、事故、收缩和退出均有明确处理路径。
8. **长期校准**：随着持续使用，逐步形成适配国家、平台、品类和生命周期的经营基准。

</details>

## 如何使用
### 1. 用样例核验环境
在仓库根目录使用 Python 3.12 和独立虚拟环境，按[首次使用教程](guides/getting-started.md)安装依赖。以下命令只使用合成输入，输出到新的临时目录。

```bash
python3 -m pip install -r requirements-dev.txt
python3 -B scripts/run_starter.py ad-profit examples/starter/ad-profit.json --output-dir "$(mktemp -d)/result"
```
### 2. Agent 如何选择和交接 Skills
以“广告有单但不赚钱，还能加预算吗”为例。先让 AAMO 核对成熟订单与支出，再由 PPFC 核对现金、LIFD 核实可售量。单域问题可直接使用相应 Skill。复杂任务由 COPO 协调依赖，图中的箭头表示证据与约束的传递，不代表所有模块都会自动运行。
### 3. 复核与回放
按对象、周期、版本和用途核对交接包。若供应质量变化，先重算库存，再复核依赖库存的投放建议。保留原判断及反例，先冻结预测再揭盲。经独立复核后才能提议调整参数。
## 真实经营使用指引
先选一个有完整结算的 SKU，保留原始导出版本、订单与退款的关联、成本口径和独立汇总。真实资料须经授权、脱敏并保存在仓库外。历史回放时单独保管后续结果。[07c 模型对照、08d 平台对账、09b 历史回放](guides/field-pilot.md)仍待真实证据。

建议和问题可联系 `chensaye1@gmail.com` 或 `chensaye1@outlook.com`。请勿发送凭证、客户身份或原始财务报表。
## 系统价值与长期壁垒
同一次降价，财务关心每单还剩多少贡献，仓储关心何时缺货，运营关心能否承接新增需求。先对齐站点、SKU、币种和观察窗，才能看出分歧来自数据、假设还是行动权限。
### 为什么它不容易被更强的通用模型替代
模型可以换，企业积累的决策资产需要保留。每次判断都要能查到当时可用的证据、计算版本、专业负责人、备选方案和停止规则。按市场、价格带和生命周期拆开比较，避免把一个站点的成功经验直接搬到另一个站点。
### 面向长期使用的复利机制
随着持续使用，经过授权、去重和独立复核的成熟结果可用于建立经营基准。保留失败、未执行和退出案例，检查预测偏差与同期变化。将反例纳入回归测试，参数变更另行评审。

<details><summary>适用团队、版本与专业职责</summary>

当前统一发布列车：`2026.07`；目标架构：`CBDS-ARCH-2026.07`；共享合同：`ERDG-CONTRACT-2026.07`。

CrossBorder Decision Lab 面向跨境经营者、品牌团队、投资者与专业服务团队。它把品类投资、竞争情报、产品、供应与质量、市场准入、定价财务、履约、页面、广告、达人、内容、品牌与客户增长连接起来，让每项专业判断都能单独复核，也能跨域协作。

系统由十四项专业决策能力与三项全局决策基础设施组成：COPO 负责跨域编排，CIDM、CIM、PIPM、SPPQ、LTMA、PPFC、LIFD、MBCM、VLB、CAPM、PLCO、AAMO 与 CIG 分别拥有各自专业主权；ECAE、LCCA 与 ERDG 统一实验因果资格、本地化适用性和治理合同。核心工程与 L1—L3 发布门已经完成，当前成熟度为 `controlled_pilot`。L4 仍需通过真实使用、结果回放、参数校准和独立保证逐步完善；在此之前，不开放真实生产自动决策、高风险用途或外部写入。

</details>

## 当前能力
当前版本已经形成十四项可独立运行、可跨域联动的专业决策能力。受控试点覆盖以下内容。

| 证据维度 | 当前状态 | 能证明什么 | 不能证明什么 |
|---|---:|---|---|
| 专业能力 | 14 个域 | 专业主权、独立运行与跨域合同 | 不等于真实经营效果 |
| 全局基础设施 | ERDG、ECAE、LCCA | 治理、因果资格和本地化适用性 | 不拥有业务最终决策权 |
| 规范化评测 | 835 个源案例 | 场景、异常和语义覆盖 | 不等于 835 个真实经营案例 |
| 专业验证 | 34 个入口 | 语义校验、报告合同与数值复算可执行 | 不等于生产成熟 |
| 防篡改验证 | 12 类突变 | 关键守卫不能被静默删除或放宽 | 不替代外部独立保证 |
| 当前成熟度 | `controlled_pilot` | L1—L3 工程门完成，可受控试点 | 不授权生产自动决策、高风险用途或外部写入 |

[10a–10o](guides/stress-audit.md)覆盖 9 个商品、28 项反例与 50 次组合扰动。[11a–11r](guides/joint-operations-audit.md)覆盖 128 组情景、384 个方案、两轮反馈。频数只表示测试覆盖，不代表风险概率。

专业工程门以 [`governance/professional-engineering-release.md`](governance/professional-engineering-release.md) 为统一口径。ECAE 与 LCCA 均已完成独立 L1—L3 受控试点门和 13/13 消费者合同接受；本地 fixture 和只读预检不构成生产证据。运行总发布校验可复算当前状态；L4 的生产双跑、真实结果校准、外部资格和非实现者独立复核单独管理。

系统不依赖固定的大模型供应商。模型可以持续升级，专业决策合同、计算工具、业务基准和历史资产保持连续。

<details><summary>工程覆盖与报告校验</summary>

- 报告合同与交付校验见 `governance/report-contract-registry.json` 和 `scripts/validate_report_contracts.py`。
- 专业场景与生命周期覆盖；
- 确定性经济模型与统计估计工具；
- 单 Skill、跨 Skill 和连续追问执行；
- 极端组合、冲突、缺失、失败和压力测试；
- 证据、计算、结论、动作和版本血缘；
- 专业主权、风险红线、停止、回滚与退出治理；
- 仓库级自动化校验和发布门禁。

</details>

## 质量与安全边界
- 动态平台规则、法规、价格和市场事实在执行时按日期核验。
- 平台归因、相关性、预测和因果增量保持严格区分。
- L4 未关闭前，真实生产决策、高风险用途、自动执行和外部写入必须失败关闭；合成或只读预检不得冒充生产证据。
- 财务结论区分事实、用户输入、外部基准和情景假设。
- 法律、税务、知识产权和监管事项保留适格专业主权。
- 系统不支持虚假互动、欺骗性宣传、侵权、刷评或规避平台规则。
- 内容迁移聚焦可转移机制和测试逻辑，不复制受保护表达。
## 重点能力更新：OSL-v1
CIDM 现包含受治理的 `OSL-v1` 机会信号层：以 clean-room 方式把外部研究启发归并为八类确定性候选信号，覆盖多源字段质量、五类组合剧本、有效供给/VOC、CIDM→PLCO Proof 交接、部分失败 DAG、R0–R4 恢复、独立 Oracle 和 13 项源码 mutation。该信号层只扩大候选池，不能直接改变七维评分、资本姿态或跨域主权；授权 20 例盲选回放、20 人非实现者理解测试和前向校准仍未完成，因此不构成生产成熟度声明。

<picture><source media="(max-width: 760px)" srcset="guides/assets/mobile/signals.svg"><img src="guides/assets/mobile/rule.svg" alt="整理外部证据 · 记录对象、时间窗与来源 · 查找反证与替代解释 · 生成候选信号 · 8 类模型与独立 Oracle 双算 · 形成 12 类信号和 5 类剧本 · CIDM 审核 · 检查五道门槛与七维评分 · 红线或否决项直接阻断 · 决策卡与回放 · 进入、小测、观察或不进入 · 证据失效时冻结相关动作 · 重算后进入下一决策周期"></picture>
```mermaid
flowchart LR
    RAW["外部研究原始证据"] --> ADP["Evidence Adapter<br/>归一 · 时效 · 来源 · 血缘"]
    ADP --> CON["信号合同<br/>对象 · 窗口 · 反证 · 替代解释"]
    CON --> MOD["8 类确定性模型"]
    MOD <--> ORA["独立 Oracle<br/>状态与指标双算"]
    ORA --> SIG["12 类规范信号"]
    SIG --> PLAY["5 类组合剧本<br/>Required · Supporting · Counter · Veto"]
    PLAY --> GATE["CIDM 五道门槛<br/>七维评分"]
    GATE --> CARD["Rapid Decision Card<br/>进入 · 小测 · 观察 · 不进入"]
    CARD --> HAND["受控交接<br/>PPFC · SPPQ · LIFD · PLCO"]
    HAND --> OUTCOME["经营结果与新证据"]
    OUTCOME --> REVIEW["结果回放<br/>反例 · 漂移 · 参数校准"]
    REVIEW -->|进入下一决策周期| ADP
    GATE -->|红线 / Veto| BLOCK["Blocked<br/>不可被高分补偿"]
    CARD -.证据失效.-> DRIFT["证据失效<br/>字段漂移 · 口径变化"]
    DRIFT --> FREEZE["冻结受影响动作"]
    FREEZE --> RECOMPUTE["影响闭合 · 逐域重算<br/>生成新有效决策"]
    RECOMPUTE -.进入下一决策周期.-> ADP
    EXT["外部门仍关闭<br/>盲选回放 · 非实现者测试 · 前向校准"] -.限制成熟度.-> CARD
```
这张图展示的是“候选发现如何受治理”，不是另一套投资评分器。红线、否决条件或证据失效优先阻断并触发恢复；信号层无权直接批准投资、备货、页面或广告动作。
## 仓库导航
<details><summary>展开目录、合同与发布工具</summary>

| 位置 | 内容 |
|---|---|
| [`guides/`](guides/getting-started.md) 与 [`examples/starter/`](examples/starter/) | 首次使用、字段映射、三任务样例和回放评测 |
| 十四个专业 Skill 目录 | 各专业域的入口、工作流、模型、参考资料和测试 |
| [`evaluations/`](evaluations/) | 单 Skill、跨 Skill、连续追问、对抗与极端场景 |
| [`governance/`](governance/) | 主权、成熟度、变更影响与共享治理合同 |
| [`governance/erdg/`](governance/erdg/ERDG.md) | ERDG 经济、风险、证据、状态、参数、血缘与跨域决策治理底座 |
| [`experiment-causal-assessment/`](experiment-causal-assessment/SKILL.md) | ECAE 实验设计、因果资格、证据分级、诊断、复现、消费者接受与 L4 预留门 |
| [`localization-country-calibration/`](localization-country-calibration/SKILL.md) | LCCA 本地化作用域、动态事实、确定性转换、可比性、迁移等级、消费者接受与 L4 预留门 |
| [`governance/foundation-capability-registry.json`](governance/foundation-capability-registry.json) | ECAE/LCCA 共享底座身份、能力、消费者、主权和成熟度 |
| [`governance/report-contract-registry.json`](governance/report-contract-registry.json) | 所有专业报告、决策卡、结构化报告和基础报告的统一交付合同 |
| [`governance/interaction/`](governance/interaction/interaction-governance.md) | Prompt Intake Guard 与 Decision Packet → Operator Playbook 编译控制 |
| [`governance/platform-knowledge/`](governance/platform-knowledge/platform-knowledge-contract.md) | PLCO、AAMO、LIFD 的版本化平台知识卡与失效门 |
| [`governance/connectors/`](governance/connectors/connector-governance.md) | SP-API、Seller Central、广告与 ERP 的只读证据接口和 Action Gateway |
| [`scripts/`](scripts/) | 全仓校验、质量评分、集成与发布门禁 |
| [`.github/workflows/expert-release.yml`](.github/workflows/expert-release.yml) | 自动化发布质量门 |
| [`requirements-dev.txt`](requirements-dev.txt) | 本地与自动化校验使用的锁定依赖 |
| [`RULES.md`](RULES.md) | 仓库维护、版本、测试和发布规则 |

</details>

## Copyright
Copyright © 2026 Miles Chen. All rights reserved.

CrossBorder Decision Lab / 出海决策实验室及其原创决策框架、评分模型、工作流、文档和代码受版权保护。未经版权所有者事先书面许可，不得复制、修改、分发、转授权、销售、商业使用或基于本仓库内容制作衍生作品。详见 [LICENSE](LICENSE)。
