# 第 14 轮专业执行与复核

## 首读、深查与限制

在仓库根目录运行。把盘点、业务输入、回执和评审记录放在仓库外。入口先读共享协议与对应首读正文，随后根据具体动作查阅各自 SKILL.md 的方法、例外、证据和审批章节。库存上限、财务红线、准入缺口互不抵消。没有给定商用参数时保留情景或索取资料。

```bash
python3 -B scripts/professional_review.py > "${work:?}/inventory.json"
python3 -B governance/load_materials.py AAMO LIFD PPFC
python3 -B scripts/test_professional_review.py
```

注册表 governance/materials.json 按代号绑定文件、去首尾空白后正文的 SHA256 和首要职责。变更资料时先复核内容，再更新对应摘要。入口由各自专业域维护。加载器不依赖 glob，先解析全部文件再输出。缺文件、版本漂移或目标异常时回到同一签出的真实目录核验。不得按其他域的命名惯例替代。保留失败命令和重试记录。

盘点范围为 16 个入口各自 references 下的 Markdown 及 scripts 下的 Python 文件，含测试、验证、辅助脚本。登记不等于开放执行。根目录统一入口只允许下表八种合成任务，其他任务保留原专业入口。所有正式交接继续使用既有专业门禁和 COPO 审批协议。

## 定量验证范围

|任务|依据与限制|
|---|---|
|ad-profit|复用成熟广告利润计算器，区分成熟销售、退款与已消耗广告，不能证明因果或现金流。|
|product-test|复用反向漏斗，验证回本销量、点击和曝光，未验证转化率稳定性。|
|replenishment|复用补货计算器。保留原决策状态，即使有数量也可能阻断。|
|lots|复用 ledger_evidence.cost_book。按指定 FIFO 或移动平均核算，原币每件分除以每美元原币汇率，再加本币每件运费。仅限 USD 账本、双小数货币与指定汇率，非结算汇兑损益。|
|unit|单件美元分。按商家券后实付计佣，基点费率，半入到分，二分搜索覆盖成本的最低标价。不可直接用于阶梯税费和退款。|
|refund|单订单按原销售队列、退款月分别归集，核对退款 ID、截止日和累计上限，不推断退货残值。|
|coverage|逐日开盘可售到货与需求滚动，负值为积压，期末严格低于保护线才触发。只适用于给定确定性情景。|
|experiment|独立随机二元试验两组风险差与近似 Wald 区间，检查无流失声明、每组正负样本至少十例。集群、污染、重复曝光或观察性比较须转 ECAE，不按此认定实际增量。|

```bash
python3 -B scripts/execute_case.py "${work:?}/case.json"
python3 -B scripts/audit_execution.py "$work" > "$work/observed.json"
```

两条命令分别用于单题和面板。单题输入为 id、synthetic=true、task、payload。示例结构见 scripts/execution_benchmark.py 的 build() 返回值中 case 字段。只把该字段交给模型，评测脚本、预期结果和组别映射保持隔离。输出含输入、实现和结果的摘要。原生工具可能在临时目录写入中间文件。退出 2 代表拒绝，退出 0 表示有待审结果，仍需检查内层 decision。不能绕过原有合同。

## 联合判断与评审

1. 先声明动作、约束、主体、时间、数据版本及主责。多业务域补 COPO。单独做因果识别的 ECAE 不计第二个业务域。工具附加的主责单独校验，不回改已冻结的路由答案。
2. 用 professional_review.coverage 核对真实事件。完整正文须在成功命令输出中连续出现，或由按序无缺口的独立行片段组成。重定向后仅显示长度、混合命令失败、截断或标题不计完整。命令可见不保证内容被模型理解。计算证明要求完整 JSON 与本地同版本重新计算一致。脚本路径字样只能算候选事件。
3. 调用 professional_review.review 时传入 owners、同一范围与版本标识 scope、上述 observed、逐域 results 及可选 case。各域记录 scope、material 正文摘要、conclusion、constraint、evidence、recovery、version、state 和 conflict。出现冲突、缺材料、错版本或缺回执则暂停。复核后至多进入 review_required。不得把自报 verified 当成独立签审。没有结构化结果的自由回答必须另行评审。
4. 广告与库存冲突时先验可售边界，再评估贡献与现金。准入证据缺失时暂停发货。利润为正不能自动批准扩量。使用同一数据版本重新评估后再交接。
5. 历史 22 题按原三组复跑。业务题使用空项目、上轮完整项目及候选执行环境，每题三组。稳定性单列。audit_execution.audit 可用于中途观察，完整性另核对 66、60、12 个独立会话。按题冻结适用项后用 grade 归一化计分，严重错误独立否决，评分人和结论必须独立取得。不得用路由或工具成功率替代盲评。

整轮结束后可执行 `python3 -B scripts/audit_execution.py "$work" --complete`。根目录为历史路由组，business 为新增主测，stability1A、stability2A 为 R17～R19，stability1B、stability2B 为 Q02、Q08、J01。每组含 plan.json 和 runs/组名-题号 下的 stats.json、events.jsonl、answer.md。命令核对题面、组别、运行环境、一致性和 138 个唯一会话。盲评时只分发匿名问卷，保留预期值与私有映射。
