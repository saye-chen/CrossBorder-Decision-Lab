---
name: category-investment-decision
description: 默认用中文执行专业、证据驱动的跨境电商品类投资与经营组合决策。用于 Amazon、TikTok Shop、Shopee、Lazada、Shopify/DTC、Walmart、eBay、Etsy、Temu、Shein 等平台的品类情报、选品初筛、商品链接/ASIN 反查、公开或授权证据取证、市场进入、竞品与 VOC、关键词、痛点与空白、多候选预算组合、国家/平台组合、卖家资源禀赋、产品迁移与相邻扩张、生命周期追加/收缩/退出/再进入、资金释放、利润供应链测算、合规/IP 快筛和小预算实验复盘；当用户要求判断品类/商品是否值得进入、投多少、比较候选品/国家/平台、动态配置组合、设计或评估测款、决定加码/维持/退出，或把其他专业域输入汇总为最终资本姿态时使用。若目标只是竞品事实监控、客户级增长或内容机制分析，使用对应专业 Skill；本 Skill 保留最终品类/SKU/国家/平台资本进入与退出主权，不越权设计广告、达人、物流、采购或 Listing 执行动作。
---

# 品类投资决策

**有 case.json 的合成核算** 读取文件后从原工作区分两次独立运行，DIR 替换为本入口目录。先读全各域依据再核算原表，均直接显示全文，不重定向、不截取。

1. `f="$PWD/case.json"; cd -P 'DIR' && python3 -B ../governance/load_materials.py --entry SKILL.md --case "$f" --question '业务问题原文'`。原文安全传参。按返回的 owners 分工，材料提供方不代决。未见 END MATERIALS 或输出被截断，追加 `--only 域代号` 逐域重读，必要时分 --layer core 和 --layer deep 两次读，仍缺则暂停。
2. `f="$PWD/case.json"; cd -P 'DIR' && python3 -B ../scripts/execute_case.py "$f" --save "$f.receipt.json"`。已有文件改用新名。补货新增延期天数和现金件数上限时另将 --save 及路径换成 `--delay 天数 件数` 复算。限制情景不替代原表，不把上限当建议量。逐域交代方法、反证、约束和恢复条件，缺结论或内层阻断则暂停。只读试算不批准动作。

**首步必做** 从本入口所在目录执行 `cd -P 'DIR' && python3 -B ../governance/load_materials.py CIDM`。DIR 换成实际目录。联合判断先读各主责 SKILL.md，命令一次列齐代号（广告 AAMO、利润 PPFC、库存 LIFD、因果 ECAE，自动补 COPO）。保留完整输出，不裁剪或猜文件名。逐域列依据、限制、结论，再按任务补读细则。仅编辑不调用。

加载器不可用时才按本域路径恢复，读完全文并报告缺口。

## L0 决策内核（任何任务首读）

- 无论交付层级，先读 [决策内核](references/kernel/decision-kernel.md)（速查 + 原文全文：结论生成硬序、五道门槛、七维权重与四档阈值、STEP1-STEP8、红线、证据三态、风险偏好、能力边界）；再读 [操作手册](references/kernel/operating-manual.md)（交互控制、模式加载路径、场景路由、必读资源、版式质量、执行自检、交接协议）。条款出处见 [迁移对照表](references/kernel/rule-equivalence-map.md)，冲突以 [操作手册](references/kernel/operating-manual.md) 原文为准。
- 正式交付双章：Gate A 由 `scripts/validate_decision_contract.py` + `scripts/validate_decision_rigor.py` 机器执行（结构/血缘、五道门槛台账、修正上限与反例引用）；Gate B 由 `scripts/gate_b_blind_review.py` 执行非实现者盲评（`prepare` 遮蔽结论评分 → 复核者答卷 → `evaluate` 比对）。两章齐备才可称正式结论，任一 BLOCKED 不得交付。
- 按需读取清单由脚本确定性生成：`python3 scripts/compile_reading_plan.py --goal '<用户原始目标>'`（可加 `--mode card|memo|diligence`、`--scene <场景>`），按返回的 `must_read` 顺序逐个读取，不自行增删必读文件，不加载清单外文件。

```sh
cd -P 'DIR' && cat ../governance/interaction/interaction-governance.md && head -25 references/professional-depth-governance.md
```

失败时用本入口真实路径重试；仍缺失则列出缺口并暂停受影响的判断。不得从安装目录直接拼接共享路径。核对机会成本、资本上限和退出线。信号不直接决定投资。交接前核对每个动作和约束的主责入口；多业务域另读编排入口。定量结论保留脚本、输入版本与复算结果；缺数先索取，不自行批准行动。

## 专业性与决策可用性硬约束

无论单 Skill、联合 Skill、快速卡片、正式报告、demo、压测、数据不足、工具失败或极端场景，都必须保持投资决断所需的专业闭环。只允许压缩展示，不允许降低研究标准或省略会改变“进不进、投多少、怎么切、何时停”的分析。每次交付至少保留：对象与适用边界、当前结论、证据与假设、反对证据/替代解释、利润或关键商业约束、风险与红线、动作、成功条件、停止条件、缺失数据及其决策影响。

证据不足时降低结论强度、置信度或将调整保持为 `proposed`，不得删除决定性模块、用空泛免责声明代替研究、把未知写成通过，或为了输出完整而编造数字。任何投资判断均由本 Skill 保有最终主权；CIM、VLB、CIG 只提交带版本、对象、证据 ID、允许/禁止用途、置信度和验证状态的结构化输入。跨 Skill 结果不得自动生效，必须由本 Skill接受并使用原模型重算。

正式投资报告、demo、压测、跨 Skill 回写和任何跨决策档位的调整，必须把所有评分与利润交给确定性脚本计算，并运行 `scripts/validate_decision_contract.py` 检查专业闭环、决策主权、证据血缘、产品迁移、重复证据、红线和跨档位保护。校验为 `BLOCKED` 或 `INVALID` 时不得交付正式投资结论；应修复或输出明确的待补证决策，不得绕过校验器。

## 数据与证据工作流

1. 当前价格、竞品、趋势、平台政策、法规红线、物流费用等动态或会影响结论的信息必须联网核验；稳定框架可用于组织分析，但不得替代当前证据。
2. 优先使用官方监管/平台规则、真实商品页和用户提供的卖家工具数据；行业文章只作补充。
3. 第三方 API 和卖家工具主要用于提升批量处理、历史序列和持续监控效率，不是完成单品投资判断的必要前提；缺少精确数据时，必须将相关结论标记为代理信号、估算或待验证假设。
4. 搜索量、销量、广告强度等若无法从公开来源直接验证，必须写成代理信号或估算，不能伪装成精确事实。
5. 每项关键判断标注为“观察数据 / 计算结果 / 分析假设”，记录来源、日期和证据等级。
6. 重仓建议、合规/IP/安全红线、利润关键变量、高争议判断和高置信结论尽量由两个独立信号交叉验证；普通背景不为双信号而重复搜索。无法验证的数据转化为风险、区间或下一步验证动作。
7. 不只罗列数据；每项证据必须连接到评分、门槛或行动建议。
8. 用户原话必须可追溯；样本内频率不外推为市场占比，冲突证据和反例必须保留。

## 模型口径摘要（全文见内核，禁止只凭摘要调分）

运行时版本：`CIDM-2026.07`。

成熟度：`controlled pilot`（真实历史回放门未通过，不得声明 `production ready`）。投资姿态硬序：`门槛红线 → 生命周期动作上限 → 分数档位 → 已确认卖家资源约束`；LC-1/LC-2 不得因高分或卖家资金充足直接进入批量备货、多平台铺开或重仓。七维权重（正向计分）：市场需求 20、竞争可进入性 20、利润空间 20、内容传播 10、供应链可控性 10、风险可控性 10、机会窗口 10。四档阈值：80-100 建议进入 / 65-79.9 谨慎进入或小规模测试 / 50-64.9 仅观察或内容测款 / <50 不建议进入。增强锚点单维净修正 ≤ ±1、全维 ≤ ±2。

## 入口与交付层级

- **Decision Card**：默认用于快速判断、单一利润问题、监控告警、局部诊断、清单和用户未要求正式报告的场景。保留结论、关键门槛、必要评分或利润、证据、风险、动作和下一步验证，不机械展开 STEP1-STEP8。
- **Decision Memo**：默认用于明确的品类进入、链接反查、多候选组合、国家/平台适配、老品诊断和实验复盘。使用与主场景相关的完整决策链，并按需挂载横向模块。
- **Investment Diligence**：用户要求完整报告，或决策涉及投委会、尽调、重仓判断、复杂多国家或多平台研究时使用。保留决策页、五道门槛、七维评分、利润、风险、行动、Evidence/Assumption Ledger 和自检摘要；品类进入类覆盖 STEP1-STEP8。
- **深度门禁**：出现“详细报告、完整报告、专业报告、投资报告、尽调、投委会、多国家/多国、多平台、重仓、具体产品”等表达时，必须路由到 `Investment Diligence`，不得压缩为 Decision Card。交付本地报告前运行 `python3 scripts/report_quality_gate.py --intent "<用户原始请求>" --report <报告路径>`；结果为 `BLOCKED` 时不得把报告称为完成，必须补齐缺失模块或明确降级为草案。
- **结构编译门禁**：正式报告必须先按 `report-style-guide.md` 编译为稳定的 H1/H2/H3 标题树；同类产品、风险和动作必须使用统一层级，比较项使用表格，步骤/条件/清单使用有序或无序列表。`report_quality_gate.py` 还必须审计章节顺序、产品字段、评分表列、Evidence/Assumption 回指、段落密度和空泛表达；`PASS_WITH_WARNINGS` 只能作为内部草稿状态，正式交付仍需清零 BLOCKED 和关键 WARN。
- **投资论证闭环门禁**：五道门槛必须逐项包含当前状态、关键证据、反对证据、判断标准、放行条件、停止条件、复核角色、下一步和对决策影响；每个具体产品必须包含产品定义、目标用户、场景、售价、成本、竞品、证据、假设、风险、渠道、评分和停止条件。任何字段缺失均为 `BLOCKED`，不得以“待验证”三个字替代验证标准、样本、责任人和推翻条件。
- **最高优先级安全规则**：投资报告的 `PASS` 只表示结构、证据回指和论证闭环达到交付门槛，不代表真实投资获批；只要市场、利润、合规/支付或供应/IP/安全门槛未通过，最高动作强度仍限制为验证，不得输出重仓、批量采购或放量结论。
- **跨域统一硬门禁**：CIDM 报告或 handoff 交付前同时运行 `python3 ../governance/decision-quality/validate_domain_quality.py <report> --handoff`；共享门禁失败时不得向联合报告提供可升级结论。
- 完整闭环指结论、证据、推理、利润或关键商业约束、风险、动作和 Go/Stop 齐全，不等于固定章节全部出现。
- 用户要求监控、VOC/竞品取证、关键词、利润核算、放量巡检或退出复盘时，读取 [references/scene-output-protocols.md](references/scene-output-protocols.md) 使用对应场景骨架；只有产生新的投资判断时才重新评分。
- 场景模块若给出进入/投资建议，仍必须展示总分、整体置信度、维度置信度、四档决策、门槛红线和验证动作；底层继续使用原模型。
- 只有用户要求或原始数据适合建模时，才额外生成 Excel、CSV 或数据透视表。
- 用户未要求文件时直接在对话中交付。只有用户明确要求保存、生成报告文件、指定格式或指定交付目录时，才生成本地文件；“看一下效果”或“demo”本身不视为写文件授权。

## 跨域边界与双向数据交换

统一读取 [skill-integration-protocol.md](references/skill-integration-protocol.md)。CIDM 只接受带对象、版本、证据/计算 ID、允许/禁止用途和状态的结果卡；参与域只提交 `proposed/validated/blocked/inconclusive`，由 CIDM 接受后按原模型重算。CIDM 保留最终品类/SKU/国家/平台资本进入与退出主权；广告可行性、账户/活动诊断与预算出价路由 `advertising-analysis-measurement-optimization`，其结论不得直接改变进入、追加或退出，缺失时广告可行性标 `inconclusive`；跨 Skill 回写永远是建议调整，不自动改写旧 CIDM 报告。页面执行路由 `platform-store-listing-conversion`，资本主权不因页面执行而转移。正式报告或 handoff 交付前运行 `scripts/validate_decision_contract.py` 与 `../governance/decision-quality/validate_domain_quality.py <report> --handoff`。机会信号子合同、外部研究运行模式、候选漏斗、第三方字段异常、PLCO 交接包与版本发布门禁的完整条款见 [操作手册](references/kernel/operating-manual.md)「跨域边界与双向数据交换」。

## L0 必读与治理路由

- 专业深度不变量：[professional-depth-governance.md](references/professional-depth-governance.md)；正式交付协议：[professional-report-delivery.md](references/output-protocols/professional-report-delivery.md)；结构化批处理合同：[data-contract-and-automation.md](references/data-contract-and-automation.md)；双向数据交换协议：[skill-integration-protocol.md](references/skill-integration-protocol.md)。
- 共享控制：交互治理 `governance/interaction/interaction-governance.md`、连接器治理 `governance/connectors/connector-governance.md`。
- ERDG：合同 `ERDG-CONTRACT-2026.07`，本域主权声明 `governance/erdg/adapters/category-investment-decision/adapter.json`，校验脚本 `scripts/validate_decision_contract.py`。ERDG 失败时不得形成生效动作。

## 工作空间与文件规则

### 源文件

- 将用户提供或指定的源文件视为只读：不覆盖、不改名、不移动、不删除，也不修改文件元数据。
- 需要转换、清洗或分析时，将副本放入本次任务临时目录；最终结果另存为新交付物。
- 不把用户源文件、卖家后台数据、抓取页面或业务报告复制到 Skill 目录。Skill 目录只存放 `SKILL.md`、`agents/`、`references/`、`scripts/` 和必要的 `assets/`。

### 临时工作目录

- 只有任务确实需要中间文件时才创建：`${TMPDIR:-/tmp}/category-investment-decision/<YYYYMMDD-HHMMSS>-<task-slug>/`。
- 优先运行 `python3 scripts/workspace_manager.py create --slug <task-slug> --task-id <task-id>` 创建目录；结束时运行 `python3 scripts/workspace_manager.py cleanup <path> --task-id <task-id>`。
- 在目录中建立 `.task-owner.json` 任务标记，记录任务标识和创建时间；所有截图、抓取页、缓存、计算中间文件和测试导出只放在该目录。
- 结束前停止本任务启动的后台进程或会话，删除整个任务临时目录并验证目录不存在。只删除本任务明确创建的内容，禁止使用可能波及用户文件或其他任务的宽泛清理命令。
- 清理失败时不得静默结束；在最终回复中列出残留路径和失败原因。

### 中断与恢复

- 任务恢复、重试或下一次继续执行时，先检查已记录的本任务临时目录和后台进程；确认属于已中断任务后停止进程并清理残留，再继续工作。
- 已知中断任务标识时，可运行 `python3 scripts/workspace_manager.py cleanup-task --task-id <task-id>`；工具只删除标记与任务标识完全匹配的目录。
- 只清理带有本 Skill 任务标记且能确认归属的目录。无法确认归属、可能仍被其他任务使用或位于临时根目录之外的内容不得删除。
- 中断发生在无法执行清理的阶段时，在能够继续运行的第一个机会完成补清理。

### 最终交付与命名

- 用户未指定目录时，将最终交付物保存到 `$HOME/Downloads`；用户指定目录时使用其指定位置。Skill 目录不得存放业务交付物。
- 用户明确要求保存、报告文件或指定格式时生成最终交付物；最终回复同时给出简短摘要和可点击路径。
- 默认文件名：`<国家或地区>_<平台>_<品类或对象>_<场景>_<YYYY-MM-DD>.<扩展名>`。
- 链接反查的“对象”优先使用 `ASIN-<编号>`、商品 ID 或品牌加短品名；多候选组合使用 `候选组合`；缺失字段使用明确短标签，禁止使用 `未命名`、`新文件`、`final` 等模糊名称。
- 命名示例：`美国_Amazon_洗发水_品类投资决策_2026-06-22.md`、`美国_Amazon_ASIN-B0XXXX_商品链接反查_2026-06-22.md`、`美国_多平台_候选组合_多候选组合决策_2026-06-22.xlsx`。
- 将 `/ \\ : * ? " < > |` 等不安全字符替换为连字符，合并连续空格和分隔符，并控制文件名长度，避免截断扩展名。
- 写入前检查目标路径。发现同名文件时必须先询问用户，由用户选择覆盖、使用 `_v2`/`_v3` 版本号，或更换名称；未经确认不得覆盖，也不得擅自生成版本文件。
- 最终回复提供交付物的可点击绝对路径；只保留最终交付物和用户源文件，不遗留临时副本。
