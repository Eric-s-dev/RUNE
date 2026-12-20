**简体中文** · [English](host-tests.en.md) · [한국어](host-tests.ko.md)　·　[README](../README.md)

# 宿主实测与离线自检
本版使用隔离的合成数据目录，直接启动 `plugin.py plugin`，按 `2025-11-25` 协议测量 `tools/list` 完整 UTF-8 响应行（含换行）。新增只读 `preview_profile` 后，默认 6 → 7 项，4820 → 7661 字节。单开初判 8 项、8822 字节，全开 14 项、13835 字节。普通工作区和单任务仍为 5 和 4 项。下方宿主安装记录为旧版，本次未运行真实宿主。

<a name="doctor"></a>

## 先在本机检查 RUNE

使用项目的 `doctor` 启动 RUNE 自己的子进程。它在源码根目录创建一次性私有目录，固定导入 12 条合成数据，忽略外部 `--state`。只执行当前解释器与项目入口，读写范围是该合成任务。临时目录退出后清理。

<!-- example: doctor -->
```sh
python3 -I -S -B run.py doctor
```

成功时 `ok` 为真，`records` 为 5，`ca_score` 为 80。分别走[逐请求元数据](https://modelcontextprotocol.io/specification/2026-07-28/basic)和[旧版初始化](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)两套流程。新协议的每个结果都包含 `resultType` 为 `complete`。两路都核对 `task_info`、`list_items`、四项只读工具、审核调用被拒绝和数据库字节不变。 `records` 统计默认列表，另有 `unmatched` 4 条，`total` 为 9。

`--host workbuddy` 可只检查一个配置片段。`previews_only` 是静态配置检查，`external_hosts_tested` 始终为假。无宿主调用、注册、网络或模型调用。若遇 `doctor_write_boundary` 或 `doctor_mismatch`，暂停接入，检查源码版本、权限和测试结果。

<a name="pair"></a>
## 核对本机调用的两端

在源码根目录执行。项目客户端会启动[合成测试服务](../tests/host_session.py)，无需业务库。第一条命令使用五个新进程，分别检查[逐请求发现](https://modelcontextprotocol.io/specification/2026-07-28/server/discover)和四版[初始化握手](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)。逐次读取工具清单和下方第 3 步的三项结果，关闭输入并等待正常退出。每次会话限时 12 秒。

<!-- example: hostPair -->
```sh
python3 -I -S -B run.py host-check
python3 -I -S -B run.py host-check --pair 2025-11-25 | python3 -I -S -B run.py host-check --verify-pair
python3 -I -S -B run.py host-check --preview codex
```

- 第一条应返回 `successful_calls=15`、`external_hosts_tested=false`，第二条应返回 `paired=true`。第三条仅显示含绝对路径的私有片段，勿公开。把 `codex` 换成[配置矩阵](agents.md)中的标识即可预览其他格式。程序不会执行或注册片段。
- 单独运行 `--pair 2025-11-25` 查看样例。另行获准实测时，按客户端实际结果填写 `client`，保留排序后的工具名、协议版本和计数。将三个结果的 `probe_mark` 依次填入 `marks`，正常关闭后的单条标准错误回执填入 `server`。不要粘贴完整日志、路径、正文或配置。通过标准输入交给 `--verify-pair`，最多 4096 字节。
- `rune.host-call.v1` 只核对记录是否一致。随机标记仅用于合成测试，摘要能发现会话混用。整对回执可以重放或伪造，无法证明来源、时效或账户身份。缺失回执时记为未核验。遇到 `server_receipt_mismatch`、`client_observation_mismatch` 或 `host_check_timeout` 时停止，核对作用域、顺序和退出方式。

<a name="isolation"></a>
## 在 macOS 上检查签名和隔离环境

可选步骤，需要已信任的原生程序、系统 `sandbox-exec` 和现有 Xcode Python。先检查路径，只选已安装的一行，保留 `--fixture-only`。不会启动宿主、读取账号、写入配置或发送请求。没有可信安装包时直接跳过。Cursor 的 JavaScript 包没有在此模式下验证。

<!-- example: macFixture -->
```sh
/usr/bin/python3 -I -S -B tests/probe_macos.py --fixture-only codex "$(command -v codex)"
/usr/bin/python3 -I -S -B tests/probe_macos.py --fixture-only claude "$(command -v claude)"
```

1. 首先检查程序的绝对路径、包布局、Apple 签名、团队和标识。隔离策略仅允许执行 Python 及其启动程序，禁止网络。外层仅打开一个临时回环监听，验证子进程无法绑定、连接或读写目录外的合成标记。未放行宿主程序。
2. 在一次性私有目录中核对项目生成的启动片段，只允许指向 `tests/host_session.py` 的测试配置。RUNE 自己的客户端与服务端通过管道核对五组调用及回执。2026-12-18 在本机检查上述两个程序，两份结果均为 `guard=passed`、`status=fixture_only`、`fixture_sessions=5`、`fixture_calls=15`、`host_started=false`、`calls=0`。签名检查不验证产品版本和连接权限。
3. `host_signature_unverified`、`isolation_failed`、`unexpected_preview` 或 `unexpected_fixture_report` 均须停止。不要删去参数重试。下面的客户端启动流程另需授权。

<a name="observe"></a>
## Codex CLI 实测

2026-12-19 在隔离的 `CODEX_HOME` 用 Codex 0.178.0 的 `mcpServerStatus/list` 检查正式入口。默认 `mcp` 列出 5 个工具，`mcp TASK` 4 个，`plugin` 6 个。只查发现结果，未运行模型或调用业务工具。修复了 RUNE 在 [2026-07-28 规范](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/schema/2026-07-28/schema.ts)中漏发的 `ttlMs`、`cacheScope`，已删除客户端特判。以下三次调用经转发程序连接 `tests/host_session.py`，走 `initialize`，不能证明正式入口可用。

2026-12-18 KST，Codex CLI `0.178.0` 在一次临时模型会话中自行完成了 3 次合成数据只读调用。 模型通过现有登录联网，命令沙箱为只读。仅用进程参数指向内存测试服务。工具发现后按顺序执行 `task_info {}`、`list_items {"region":"CA"}`、`item {"id":4}`，返回待审 5 条、CA 1 条、4 号 `g4` 得 80 分。

协议为 `2025-06-18`。客户端 JSON 事件和正常关闭回执经 `--verify-pair` 核对，`paired=true`、`successful_calls=3`、`errors=0`。退出后配置哈希不变，未留下注册。未验证业务库、其他版本、其他宿主、IDE 或云端集成。线上来源连接仍为 0。以下为此前的禁网检查。

## 2026-12-18 KST 复核

- 两个原生 CLI 均通过 Apple 签名、开发者团队和程序标识检查。隔离环境拒绝读写外部标记、绑定端口和连接回环，5 条合成样本正常。当前脚本还固定了配置与样例的文件摘要，定制副本不能用于宿主验收。

- Codex `0.178.0` 识别进程配置并初始化。`mcpServerStatus/list` 返回 `-32603`，托管偏好无法同步。官方的 `mcpServer/tool/call` 需要线程已配置的服务。未启动线程、降低隔离强度或调用工具。

- Claude Code `2.1.349` 的应用包路径经单独核验。临时项目识别成功，停在 `pending_approval`。未批准、未登录。当前脚本也识别这种签名包目录。Cursor Agent 此前的结果仍只到发现工具。此次无法独立验证 JavaScript 包来源，未再启动。Node 的签名只覆盖运行时。

- [Google Antigravity CLI](https://antigravity.google/docs/cli/mcp/) `1.5.32` 仅在隔离中查看版本和本机帮助。`agy mcp` 的帮助列出配置管理操作，没有看到直接业务工具调用命令。未加载 RUNE。

## 用合成任务验证宿主调用

1. 先运行下面的自测。本项目的测试进程分别扮演两种协议的客户端，检查仅发现工具、正确读出、错误参数、越权写入和空目录。测试不证明任何外部宿主已经完成调用。

<!-- example: observedCalls -->
```sh
python3 -I -S -B tests/offline.py -k read_only_host_session
```

2. 只有在独立获准、隔离、禁网的宿主测试环境中，才可让已核验的客户端暂时启动[测试服务](../tests/host_session.py)。使用 Python 绝对路径和独立参数 `-I`、`-S`、`-B`、`tests/host_session.py` 的绝对路径。无需状态目录。拒绝额外参数，数据库只在内存中，播种后切换为只读。遇信任、登录、付费或持久连接提示就停止。

3. 先列出四个只读工具，再通过客户端分别调用 `task_info {}`、`list_items {"region":"CA"}` 和 `item {"id":4}`。期望待审 5 条、地区命中 1 条、4 号证据 `g4` 得 80 分。正常关闭标准输入后，标准错误流只输出计数、检查结果与摘要。检查 `checks_complete=true`、`errors=0`、`successful_calls=3` 和客户端可见结果。中断进程可能没有回执。

4. `external_host_verified=false` 始终保留。客户端自报名称可伪造，服务侧回执只能证明收到符合预期的调用。独立验收需同时核对客户端版本、实际启动环境、收到的返回值和内外两侧的记录，不公开私有路径或对话内容。

## 已安装客户端的早期检查

2026-12-17 KST · macOS arm64 · Python 3.9.6 · [配置矩阵](agents.md) · [本机协议自测](guide.md#mcp) · [检查脚本](../tests/probe_macos.py)

三个本机 CLI 都启动过。仅 Cursor Agent 在临时用户目录里发现全部四个默认只读工具。**三个客户端执行的业务工具调用均为 0**。没有模型对话、账户登录、安装、持久注册或线上访问。关于 IDE、浏览器代理、订阅和其他版本的结论仍待单独验证。

| 宿主 | 已验证 | 停止位置 |
| --- | --- | --- |
| [Codex CLI](https://developers.openai.com/codex/mcp/) `0.178.0` | `-c` 传入临时参数，`mcp get` 返回的命令和全部参数一致。[App Server](https://learn.chatgpt.com/docs/app-server) 经管道完成初始化 | `mcpServerStatus/list` 报告无法同步托管偏好。记录 `managed_preferences_unavailable`，保留隔离限制 |
| [Claude Code](https://code.claude.com/docs/en/mcp) `2.1.348` | `mcp get` 识别临时项目 `.mcp.json`、传输方式、程序和参数 | `pending_approval`。未代为信任项目或批准连接 |
| [Cursor Agent](https://cursor.com/guides/coding-agent-mcp) `2026.12.15-99da7c2` | 临时项目 `.cursor/mcp.json` 得到 `not_listed`。独立的临时用户目录 `~/.cursor/mcp.json` 得到 `ready`，`mcp list-tools` 返回 `discovered` 所需的四项 | 未调用工具。未确认项目未列出的原因。不能外推到图形版或云端 |

`item`、`list_items`、`sources`、`task_info` 为通过发现检查所需的完整集合。`add_selection`、`review` 和浏览器授权工具不应出现在本次会话。如果出现新工具，先停下核查权限。各宿主官方页面用于核对接口，表中运行结果来自本机。Cursor 旧版 [CLI 文档](https://cursor.com/docs/cli/mcp)本次跳转到另一个产品，上表中的 CLI 命令也经过本机帮助和运行结果核对。

## 可选复现

普通验收只跑项目自己的代码。以下命令会启动指定的**已安装、可信**客户端，仅适用于与检查脚本中白名单匹配的 macOS 包布局，需系统 `sandbox-exec` 和现有 Xcode Python。先阅读脚本，确认 `command -v` 指向你信任的程序。只执行要检查的那一行。程序缺失、路径不符或沙箱不可用时跳过，无需下载。

<!-- example: hostChecks -->
```sh
/usr/bin/python3 -I -S -B tests/probe_macos.py codex "$(command -v codex)"
/usr/bin/python3 -I -S -B tests/probe_macos.py claude "$(command -v claude)"
/usr/bin/python3 -I -S -B tests/probe_macos.py cursor "$(command -v cursor-agent)"
```

1. 每次在项目下创建独立临时目录，隔离用户目录和临时文件，传入最小环境。外层仅为隔离自测在回环地址建立临时监听。子进程必须无法读写目录外的合成标记、绑定回环地址或连接测试端口。检查未通过就不启动宿主。
2. 合成任务 `smoke` 必须有 5 条记录。测试项目和一次性主目录中的配置样例随目录一起清除，不读取真实宿主资料。没有注册、升级、自动批准或发起模型对话的操作。
3. 看 JSON 中的 `guard`、`status`、`tools` 和 `calls`。退出码 0 表示得到可解释的检查结果，可能仍在等待审批。退出码 2 表示检查无法安全完成。`stopped` 或 `not_ready_stop` 时保留限制并查明原因。不要关闭系统保护、改用其他账号或改跑未经隔离的命令。

## 仍需本人验收

可信使用者日后决定启用某宿主时，先确认数据流向、费用、审批及撤销办法，另建空白测试环境。仅用合成任务，如果仅获准试调一次，核对四个只读工具后只调用 `task_info`，随后关闭会话。此时 `checks_complete=false` 符合预期，只记录单次调用。只有另获完整验收许可，才新开会话，从发现工具开始，依次核对 `task_info`、`list_items` 和 `item`。用 `region=CA` 应得到一条 80 分的记录。记录版本、会话范围和真实调用回执。外部代理可能把输入交给模型提供商。当前未授权这些步骤，不要提交含路径、原文或凭据的日志。
