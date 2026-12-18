# 从合成案例到真实经营复核

[中文首页](../README.md) · [English](field-pilot.en.md)

**先做 08d。** 一个已结算 SKU 就能暴露字段、日期和费用口径问题。07c 可独立进行。09b 先指定结果保管人，再交当时可见的资料，避免把后来发生的事泄露给预测方。

## BROOK

美国宠物饮水机模拟。七位情景码从左到右为跟价 89→69 美元、质量异常与退款 4%→18%、达人发布 8→24 条、到货日 12→20、人民币结算汇率 0.14→0.17 USD/CNY、无线资料缺失、月留存 24%→6.5%。0 为基准值，1 为风险值。质量和退款在同一情景变化，无法据此判定因果。

**先分开两个期间。** 历史 500 单用于核对广告后贡献、寄样与创意成本。基准为 10,545 − 600 − 1,800 = 8,145 美元。未来 21 天逐日按可售库存限制发货，不把历史 500 单当作需求预测。基准库存等式为 415 + 180 − 20 − 407 = 168 件。全部风险叠加时，180 件隔离、60 件寄样，只能发 355 件，失销 215 件，对应毛收入 14,835 美元。该损失已体现在发货量内，不再从贡献中扣减。

| 0000000 方案 | 广告预算 USD | 发货件数 | 预测贡献 USD | 压力贡献 USD | 经营条件 |
|---|---:|---:|---:|---:|---|
| 维持 | 6,500 | 407 | 4,974.63 | −754.25 | 压力亏损 |
| 减半 | 3,250 | 344 | 6,076.96 | 1,234.86 | 通过 |
| 仅自然与达人 | 0 | 281 | 7,179.29 | 3,223.97 | 通过 |

预测贡献 = 发货量 × [售价 × (1 − 退款率 − 15% 平台费率) − 30 美元货品 − 8 美元履约] − 广告预算 − 30 美元 × 寄样件数 − 1,800 美元创意费。压力系数为销量 0.75、售价 0.95、单位变动成本 1.10。广告预算锁定，退款与平台费随收入变化。现金谷底只调整首日广告支出，采购与其他回款不变。

**不能直接建议停投。** 每天自然 9 件、广告 6/3/0 件、前 14 天达人需求额外叠加且无重叠，均为假设。真实复核需检查停投是否改变自然销量、达人归因重叠和获客质量。六个月耗材贡献假定每月留存固定、每次复购贡献 6 美元、月折现率 1%，不计入首期现金。恢复放量评估前，核实准入结论、异常批次放行与可售日，再用最新库存和资金重算并提交负责人。

## 08d 平台导出与独立对账

仅使用授权资料。记录授权引用、用途、允许字段、保存期限、撤销方式和保管人。删除身份信息、密钥及支付凭证。用稳定代号跨表关联订单、SKU、账号和客户，映射表单独保管。真实输入、轨迹、结果和凭证全部留在授权的仓库外环境。缺数留空并注明来源，确认真实为零后才填 0。

| 提供方交付 | 核算与验收 |
|---|---|
| 报表登记 | 平台、租户、账号、站点、SKU、币种、时区、日期口径、筛选条件、导出时点、模板版本、原始行数。首轮用同范围四表，另取不同版本保留原表头。 |
| 订单与结算 | 订单号、日期、数量、成交额、折扣、税、成熟状态、退款、拒付、平台费、服务费、核算净额。跨期退款另存事件号与入账日。 |
| 成本与履约 | 每单整行货品成本与履约费。核对批次、出入库顺序、采购币种、运费、汇率方向与有效期、FIFO 或移动平均。 |
| 广告 | Profile、活动、日期、花费、归因销售和窗口。共享费用给出分摊依据、其他 SKU 份额和未分配余额。订单级触点保留窗口外记录。 |
| 独立控制数 | 从独立汇总取得销售额、退款、核算净额、货品成本、履约费和广告费。记录差额、原因和复核人。不得从转换后的表自证。 |

按[标准四表](../examples/reconciliation/)逐版本保存原列名、标准列、正负号、单位、日期转换、拆分与排除依据。表头映射只处理更名。多商品订单先可追溯拆分，订单、成本、结算按原订单日一单一行，广告按活动和日期唯一。核算净额扣除折扣、税、退款、拒付、平台和服务费，未扣货品、履约和广告。银行实收须另行调节。广告与退款分别检查成熟窗口。

真实自有资料用 `authorized_first_party`。深度验证另设 `require_evidence=true`，提供同租户 `evidence.json`、独立汇率簿、促销税费、成本流水、退款和广告分摊与认领。该路径金额使用整数分，限 USD、GBP、EUR、CNY。核对失败先隔离差异，修正后另建目录。保留每版原件摘要、转换规则、独立复算和签核记录。见[核算边界](stress-audit.md)。

## 07c 模型与 Skills 对照

同一模型、客户端版本、权限和采样设置，各用干净环境运行 `none`、`base`、`candidate` 三组，每组 22 题。冻结计划含答案，只向模型发送当题 prompt。记录真实激活代号、唯一轨迹、实测 Token 和毫秒数。独立评审按匿名回答判定事实、计算、遗漏、越权与是否通过。禁止从回答猜测激活情况。

每轮 66 条，字段为 `benchmark_hash arm case model client permissions settings trace_ref activated tokens elapsed_ms critical_errors task_pass`。按组比较漏选、多选、负例误触发、任务通过与资源消耗。缺组、环境变化、轨迹复用均需排查。入口指纹仅覆盖 SKILL.md 与客户端配置，同步留存完整代码提交号和环境。单轮不能证明统计优势。

## 09b 历史回放与校准

1. 选取同口径的成功、失败、退出、未执行和资料不足案例。建议从广告利润、新品测试、补货各 3 例起步。未执行方案的结果保持未知。各域正式要求以各自 evaluations 下的历史回放合同为准。
2. 预测方只看截止时可知的输入。每个指标用一份 prediction.json，记录 `case_id object_id source_class authorization_ref deidentification_ref input_hash evidence_cutoff metric unit horizon owner model_version parameter_version prediction baseline`。真实回放填 `authorized_historical`。输入摘要用 SHA-256，时间带时区。预测与基线使用相同对象、单位和窗口。
3. 独立保管人在揭盲前另存冻结摘要。窗口结束并成熟后，在 actual.json 中重复 `case_id object_id source_class metric unit horizon` 并补 `freeze_hash actual evidence_ref matured_at reviewed_at reviewer review_status conflict_of_interest concurrent_changes`。复核人须独立于预测者，该工具只接受真实的 passed 和 none 声明。同期活动以数组记录。签名和保管时间需外部核实。
4. 将人工原方案、通用模型和项目方案匿名配对，按[盲评模板](../examples/starter/blind-review.json)保留同一评审人的三份记录。比较基线绝对误差减项目绝对误差，正值表示该例改善。按市场与阶段留出未参与校准的样本，检查反例、漂移和回滚，再提出参数变更。不得据单例改权重或宣称因果。

| 域 | 截止前保留 | 揭盲后核对 |
|---|---|---|
| D01 CIDM | 投入、机会成本、退出线 | 回收期、亏损与退出 |
| D02 CIM | 竞品快照、券与规格 | 价格持续性与实际变化 |
| D03 PIPM | 需求、版本、公差及单位 | 验收、退货及改版表现 |
| D04 SPPQ | 工厂、批次、产能、质检 | 良率、延误、隔离和恢复 |
| D05 LTMA | 适用市场、证书有效期、宣传材料 | 适格主体审核和整改记录 |
| D06 PPFC | 定价、账期、汇率、资金计划 | 净贡献、回款、资金缺口 |
| D07 LIFD | 可售、在途凭证、箱规、MOQ | 实际可售日、缺货与积压 |
| D08 PLCO | 页面版本、变体、流量结构 | 转化、退货与回滚 |
| D09 AAMO | 预算、归因窗口、停止条件 | 成熟贡献、重复认领 |
| D10 CAPM | 报价、授权、寄样、佣金 | 发布、结算、续约与退出 |
| D11 VLB | 素材版本、镜头、制作成本 | 留存、点击和获客成本 |
| D12 MBCM | 活动机制、费用归属与排期 | 促销承担额和活动贡献 |
| D13 CIG | 脱敏客户键、首购、时区 | 成熟队列、复购与客户贡献 |
| D14 COPO | 决策周期、依赖、冲突与回执 | 执行顺序、失效范围与重算 |

## 复算与验收

在仓库根目录使用 Python 3.12、requirements-dev.txt 和 Bash。每次新建工作目录。首段只生成合成数据。检查四表广告后贡献 170 USD、压力回归的 24 项拒绝、2 项暂估、1 项到货未核实及 1 项可行，最后查看 brook/matrix.csv、0000000.json 与 1111111.json。情景码按文本读取，保留前导零。

```bash
work=$(mktemp -d)
python3 -B scripts/reconcile_reports.py examples/reconciliation "$work/run" --check-only
python3 -B scripts/reconcile_reports.py examples/reconciliation "$work/run" --resume
cat "$work/run/decision-card.md"
python3 -B scripts/stress_regression.py "$work/stress"
python3 -B scripts/test_stress_regression.py
python3 -B scripts/test_brook_joint.py "$work/brook"
```

下列命令分阶段使用，需要基线 Git 历史及独立收集的文件。先指定授权的仓库外私有目录 work。不要将含答案的 plan.json 交给被测模型。冻结与揭盲分开运行，anchor 使用保管人先前另存的摘要。

```bash
base=f9d81202e1bfd8c40e271734b36f360aa98d52e0
python3 -B scripts/route_benchmark.py --base "$base" > "${work:?}/plan.json"
python3 -B scripts/route_benchmark.py --base "$base" --observations "$work/observations.json"
python3 -B scripts/replay_audit.py "$work/prediction.json" "$work/frozen.json"
```

```bash
python3 -B scripts/replay_audit.py "${work:?}/frozen.json" "$work/error.json" --outcome "$work/actual.json" --anchor "${anchor:?}"
python3 -B scripts/evaluate_operator_pilot.py "$work/blind-review.json"
```

合成回归覆盖 128 组、384 个方案和 8,064 条逐日结余。第二轮有 76 组门槛变化，64 组待准入复核、64 组缺资料，均未放量。测试签名由隔离的临时密钥生成。07c、08d、09b 保持待验收，L4 外部保证未通过。
