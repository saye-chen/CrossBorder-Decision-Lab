# Codex 入口、执行证据和 07c 回归

## 安装与恢复

在仓库根目录用 Python 3.12 运行下列检查。只检查已安装的指定版本，不会修复或替换用户文件。

```bash
python3 -B scripts/install_skills.py --root "${CODEX_HOME:-$HOME/.codex}/skills" --check
python3 -B scripts/test_skill_runtime.py
```

16 个入口都沿实际链接验证 SKILL.md、客户端配置、共享交互协议、交付规则、首读专业资料和入口直接引用的本地文件。安装器检查完整目录后才创建所选链接。遇到已有同名对象、异仓库链接或失效链接时保留原状。只安装部分入口时使用重复的 `--skill 目录名` 参数。

典型故障是将安装目录当成仓库目录。每次打开新的 shell，用 `cd -P` 进入具体 Skill 的真实目录后再访问相邻的 governance。示例中先检查解析位置，再读取协议。

```bash
(
  cd -P "${CODEX_HOME:-$HOME/.codex}/skills/advertising-analysis-measurement-optimization" &&
  pwd -P &&
  cat ../governance/interaction/interaction-governance.md &&
  head -25 references/professional-depth-governance.md
)
```

路径错误时保留原错误和重试记录。若目标不属于预期仓库，停止并核对安装来源。文件确实缺失时，从同一版本完整签出恢复。不要复制另一个版本的协议凑齐校验。共享文件能读到但后续细则缺失时，保留未受影响的描述性结果，暂停受影响的行动或交接。

## 联合决策的证据复核

在查看模型轨迹前，记录业务动作及各项硬约束的专业主权。可使用能力代号或[注册表](../governance/domain-architecture-registry.json)中的决策类型。例如 advertising 和 inventory 分别要求 AAMO 与 LIFD。两个业务域共同决策时还要求 COPO。技术底座 ECAE、LCCA 单独出现不增加业务域数量。已签署结论仅排序时可单列 COPO。正式放量、资金审批、实验主张和外部动作仍遵守各自原有门槛。

真实材料与测试轨迹放在仓库外。以下是缺数据时对一个已结束会话进行只读审计的请求结构，trace_ref 应与实际 thread.started 事件相同。

```json
{
  "trace_ref": "REPLACE_WITH_THREAD_ID",
  "owners": ["advertising", "inventory"],
  "calculations": {},
  "receipts": {}
}
```

```bash
python3 -B scripts/skill_runtime.py "${work:?}/request.json" --events "$work/events.jsonl"
```

- 正式核算时，calculations 和 receipts 必须分别按任务名放入原始输入对象和相应首版 result.json 对象。可复算任务为 ad-profit、product-test、replenishment。工具补入计算所需的负责人，重新调用仓库内的计算器，并核对整份结果及模型、输入、指标摘要。未知工具、缺回执、错配或篡改均阻断。连续版本和其他专业域需要各自的正式校验器。
- 该检查只覆盖事先声明的范围。两个空对象仅适合无需计算的材料核查，不能证明数值正确。生产者不得按模型已经读到的内容反向删减委托范围。审计程序不会执行日志里的命令。
- activated 要求命令中有 SKILL.md 且返回对应名称。严格复核另要求成功命令的输出与当前版本共享协议开头 6 行及各域首读资料开头 5 行一致。仅标题、计划读取、失败调用或缺资料不能通过。其他等效读取方式可能需要人工核对。evidence_consistent 只表示可见证据一致，不能证明模型理解、历史工具身份或全部专业判断正确。

## 复跑与盲评

保留独立目录，先按[评测操作](decision-validation.md)冻结三组计划。禁止把路由答案、其他组回答和盲评映射交给模型。独立会话使用相同模型、客户端、权限、推理强度和空工作区。保留所有失败，不挑选有利的重试。模型端推理过程、登录凭证与缓存不属于交付材料。

每轮包含 plan.json 和 `runs/{arm}-{case}/`。每次运行保留以下文件。

- events.jsonl 为原始 Codex CLI JSON 事件。answer.md 为最终回答原文，保留换行。
- stats.json 记录 benchmark_hash、arm、case、model、client、permissions、settings、trace_ref、tokens、elapsed_ms、usage、catalog、answer_sha256。catalog 来自运行时实际可见的项目入口。tokens 为输入加输出，缓存是输入子集，推理是输出子集。耗时含启动、排队和工具等待。
- 匿名评审时另存 key.json，按题指定 A/B/C 的真实组别排列。评审人只接收匿名回答。导出文件含 reviewer 和 records，每条要求 id（如 R01-A）、hash（回答摘要）、task_pass、critical_errors 和 reason。含严重错误的回答不得判通过。

```bash
python3 -B scripts/audit_codex_panel.py "${work:?}"
python3 -B scripts/audit_codex_panel.py "$work" --previous "${previous:?}"
python3 -B scripts/audit_codex_panel.py "$work" --reviewed "${review:?}"
```

第一条生成可测指标。第二条比较两轮，要求题面与预期、基线版本、环境一致且轨迹不复用。第三条只在取得真实盲评后运行。材料缺失时质量为 null。比较时保留原有宽口径的治理标题命中和路径报错，同时记录可能的参考资料及脚本调用，不能将候选事件当成复算通过。路由精确匹配包含 3 道编辑负例，另列联合题与漏项。无项目 Skills 组不计算路由准确率。额外稳定性抽测单列，不混入 66 题。所有本地记录必须独立保管并复核，程序不签发审批、不更改参数或 L4。
