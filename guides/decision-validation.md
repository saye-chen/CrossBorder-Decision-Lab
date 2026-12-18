# 经营核对与评测操作

在仓库根目录使用 Python 3.12，真实输入、轨迹和输出保存在授权的仓库外目录。所有工具均不批准外部操作。

## 07 路由对照

```bash
work=$(mktemp -d)
python3 -B scripts/route_benchmark.py --base f9d81202e1bfd8c40e271734b36f360aa98d52e0 > "$work/plan.json"
```

需要本地具有该基线提交。每个问题在 none、base、candidate 三个干净环境分别运行。只把 prompt 发给被测模型，禁止提供 owners 或评分答案。none 必须禁用项目 Skills。记录真实激活的能力代号，不能从最终文字猜测。固定客户端版本、模型、工具权限和采样设置。每轮 66 条，每次重复实验单独提交一组。

观测文件为 JSON 数组。每条填写 benchmark_hash、arm、case（如 R01）、model、client、permissions、settings、trace_ref（每次运行唯一）、activated（代号数组）、tokens、elapsed_ms、critical_errors 和 task_pass。任务通过与严重错误由复核人根据证据、计算、遗漏和权限边界判定。用相同 --base 追加 `--observations /path/to/observations.json` 评分。程序仅核验记录一致性，无法认证模型身份、轨迹内容与评审独立性。若基线提交或候选文件变化，需重新生成计划。

## 08 四表对账与恢复

```bash
work=$(mktemp -d)
python3 -B scripts/reconcile_reports.py examples/reconciliation "$work/run" --check-only
python3 -B scripts/reconcile_reports.py examples/reconciliation "$work/run" --resume
cat "$work/run/decision-card.md"
```

[合成文件示例](../examples/reconciliation)限定单一账号、站点、商品、币种和统一时区。meta.json 可加 column_map，例如 `{"orders":{"order_id":"订单号"}}`。各文件只保留所需列，金额用非负值，payout 允许负值。控制总数必须来自独立记录。

- 订单按订单号唯一，结算和成本均按同一订单队列聚合。三表 date 均为原订单日期。多商品订单须先按可审计规则拆分；退款按原订单归集。成本是整行金额，已反映数量。
- payout 为扣除折扣、税、退款、拒付、平台费和服务费后的核算净额，尚未扣除履约、货品和广告。银行到账款、含预留款的结算余额不能直接填入。已扣履约费的结算须先还原，防止双扣。
- 广告按单一 profile、活动、日期去重。只纳入该 SKU 的当期支出，跨商品支出须先分配。attribution_window 用 14d 等形式。归因销售额仅作旁证，窗口未闭合时只出暂估。订单成熟标记另需核实退货及拒付窗口。
- 可在输入目录放入与[补货样例](../examples/starter/replenishment.json)同结构的 replenishment.json，增加 account 和 marketplace，并对齐对象、站点、来源类别和截止时间。补货日期不得早于截止日。库存约束只限制扩量研判，不改变利润。
- checkpoint.json 保留核对总额、输入与代码指纹、复核状态和未解决问题。摘要用于检测不一致，不能证明来源真实，也不能替代签名。恢复时重新核对，不信任旧缓存。result.json 保留轨迹。中断后使用同一命令加 --resume，变更范围时使用新目录。

## 09 预测冻结与揭盲

```bash
python3 -B scripts/replay_audit.py "$work/prediction.json" "$work/frozen.json"
# 由独立保管人在揭盲前留存命令输出的摘要
python3 -B scripts/replay_audit.py "$work/frozen.json" "$work/error.json" --outcome "$work/actual.json" --anchor "$anchor"
```

prediction.json 只允许 case_id、object_id、source_class（authorized_historical 或 synthetic_fixture）、authorization_ref、deidentification_ref、input_hash（原始输入 SHA-256）、evidence_cutoff、metric、unit、horizon、owner、model_version、parameter_version、prediction、baseline。两个预测值必须为相同口径的数字。所有时间带时区。

真实历史记录在 actual.json 中还须填写与冻结记录相同的 source_class 和 freeze_hash，不能用合成观测替代。actual.json 重复 case_id、object_id、metric、unit、horizon，补充 actual、evidence_ref、matured_at、reviewed_at、reviewer、review_status、conflict_of_interest、concurrent_changes（数组）。仅接受 passed 且无利益冲突 none 的复核声明。anchor 使用此前另存摘要，不从揭盲后文件重新取值。

误差为预测减实际。绝对误差改善为基线绝对误差减本次绝对误差。单例改善不能证明因果效果。此处只检查声明和一致性，不能证明冻结时间、授权真实性或复核独立性。正式登记仍执行[历史回放流程](pilot-evaluation.md)。
