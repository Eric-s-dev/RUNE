**简体中文** · [English](host-tests.en.md) · [한국어](host-tests.ko.md)　·　[README](../README.md)

# 宿主离线实测

<a name="doctor"></a>

## 先在本机检查 RUNE

使用项目的 `doctor` 启动 RUNE 自己的子进程。它在源码根目录创建一次性私有目录，固定导入 12 条合成数据，忽略外部 `--state`。只执行当前解释器与项目入口，读写范围是该合成任务。临时目录退出后清理。

<!-- example: doctor -->
```sh
python3 -I -S -B run.py doctor
```

成功时 `ok` 为真，`records` 为 5，`ca_score` 为 80。分别走[逐请求元数据](https://modelcontextprotocol.io/specification/2026-07-28/basic)和[旧版初始化](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)两套流程。新协议的每个结果都包含 `resultType` 为 `complete`。两路都核对 `task_info`、`list_items`、四项只读工具、审核调用被拒绝和数据库字节不变。

`--host workbuddy` 可只检查一个配置片段。`previews_only` 是静态配置检查，`external_hosts_tested` 始终为假。无宿主调用、注册、网络或模型调用。若遇 `doctor_write_boundary` 或 `doctor_mismatch`，暂停接入，检查源码版本、权限和测试结果。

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

可信使用者日后决定启用某宿主时，先确认数据流向、费用、审批及撤销办法，另建空白测试环境。仅用合成任务，核对四个只读工具后，再自行决定是否允许调用 `task_info` 和 `list_items`。用 `region=CA` 应得到一条 80 分的记录。记录版本、会话范围和真实调用回执。外部代理可能把输入交给模型提供商。当前未授权这些步骤，不要提交含路径、原文或凭据的日志。
