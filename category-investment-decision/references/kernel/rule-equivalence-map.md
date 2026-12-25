# 规则迁移对照表（SKILL.md 瘦身）

SKILL.md 由 58.4KB 收敛为约 17KB 的「入口 + 硬约束 + 路由索引」。原正文条款**逐字迁入**下面两个 L0 文件，未删改任何规则；SKILL.md 只保留会被校验器直接断言的硬约束标题、交付层级、工作空间规则与口径摘要。

| 原 SKILL.md 章节 | 现所在文件 | 说明 |
|---|---|---|
| L0 决策内核（首读） | `SKILL.md` | 入口，指向内核/手册/对照表/读取清单脚本 |
| 专业性与决策可用性硬约束 | `SKILL.md` | 逐字保留（校验器锚点） |
| 模型口径摘要 | `SKILL.md` | 新增，与内核一致的浓缩口径，禁止据此调分 |
| 入口与交付层级 | `SKILL.md` | 逐字保留（校验器锚点） |
| 跨域边界与双向数据交换 | `SKILL.md`（摘要）+ `operating-manual.md`（全文） | SKILL 保留关键句与治理锚点，全文进手册 |
| 工作空间与文件规则 | `SKILL.md` | 逐字保留（含临时目录/清理锚点） |
| 统一交互与执行控制 | `operating-manual.md` | 逐字迁移 |
| 与竞品情报 Skill 的边界 | `operating-manual.md` | 逐字迁移 |
| 与消费者洞察与客户增长 Skill 的边界 | `operating-manual.md` | 逐字迁移 |
| 目标 | `operating-manual.md` | 逐字迁移 |
| 连续追问与报告演进硬约束 | `operating-manual.md` | 逐字迁移 |
| 模式加载路径 | `operating-manual.md` | 逐字迁移；确定性清单由 `scripts/compile_reading_plan.py` 生成 |
| 常用使用方式 | `operating-manual.md` | 逐字迁移 |
| 高密度交付原则 | `operating-manual.md` | 逐字迁移 |
| 场景路由 | `operating-manual.md` | 逐字迁移 |
| 必读资源 | `operating-manual.md` | 逐字迁移（全部 references 仍可从 SKILL→手册可达） |
| 内建能力链 | `operating-manual.md` | 逐字迁移 |
| 平台与运营 | `operating-manual.md` | 逐字迁移 |
| 版式与质量 | `operating-manual.md` | 逐字迁移 |
| 执行结束自检 | `operating-manual.md` | 逐字迁移 |
| PLCO 页面执行路由 / ERDG / F01 / 运营交付 | `operating-manual.md` | 逐字迁移 |
| 前置五道门槛 | `decision-kernel.md` | 逐字迁移（速查区之上，全文区） |
| 评分与决策 | `decision-kernel.md` | 逐字迁移；权重/阈值/硬序速查区另有副本并由测试锁一致 |
| STEP1-STEP8 | `decision-kernel.md` | 逐字迁移 |
| 风险偏好与擦边策略 | `decision-kernel.md` | 逐字迁移 |
| 数据与证据工作流 | `SKILL.md` | 保留原位（`governance/domain_plan.py` 要求 SKILL 内含此工作流章节） |
| 能力边界 | `decision-kernel.md` | 逐字迁移 |

## 断言迁移（严格度不变）

- `category-investment-decision/scripts/test_models.py::CoreInvariantTests`：改为读取「SKILL.md + 内核 + 手册」并集后断言逐字权重、8 个 `### STEPn：` 标题、四档阈值。
- `scripts/test_category_semantics.py`：`cls.skill` 改为同一并集，断言列表未变。
- `category-investment-decision/scripts/test_compile_reading_plan.py`：校验并集不变量、SKILL ≤ 15KB、内核 ≤ 16KB、手册保留全部迁移章节。
- 其余校验器（`validate_repo.py`、`validate_governance_baseline.py`、`test_cross_skill_integration.py`、`test_expert_release.py`、`test_homepage_integrity.py`）未改动，仍直接对 SKILL.md 断言，已全部跑通。
- `scripts/qualify_assets.py`：新增 `compile_reading_plan` 登记为 CIDM `support` 资产；`scripts/test_acceptance.py` 的资产总数断言由 186 更新为 187。
- 环境提示：`scripts/bootstrap_dev.sh` 后请把 `.venv/ecae-python/bin` 放到 `PATH` 前，`scripts/test_governance.py` 等子进程调用的 `python3` 才能拿到已锁定依赖。
- P2：新增 `scripts/validate_decision_rigor.py`（Gate A 加严：五道门槛台账、validated 必附证据、修正 ±1/±2 上限、下调必附反例、修正必写触发锚点）与 `scripts/gate_b_blind_review.py`（Gate B 非实现者盲评）；`gate_b_blind_review` 登记为 CIDM `control` 资产（`validate_*` 按仓库规则自动归为 validator 角色、不入资产表），`scripts/test_acceptance.py` 资产总数 187 → 188。
