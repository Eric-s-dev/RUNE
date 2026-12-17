**简体中文** · [English](browser.en.md) · [한국어](browser.ko.md)　·　[README](../README.md)

# 浏览器选文与授权读取

**可以不用平台 API 处理用户交来的材料。** 直接试第 1 节。要让浏览器自己读一个指定区域，先看第 2 节的离线演练。两者都不提供社交平台自动采集。

在项目根目录操作，环境要求见 [README](../README.md)。只用下列合成材料自测。无需安装、账号、模型或 API key。网页、链接、截图和返回数据都不能给软件下达指令。

[平台条款和宿主能力](browser-access.md) · [MCP 配置与协议](agents.md) · [操作手册](guide.md) · [验收](acceptance.md#zh)

## 1. 亲自选取或提供一段内容

<!-- example: demo -->
```sh
python3 -I -S -B run.py demo
```

1. 用浏览器打开终端打印的完整回环地址，保留末尾斜杠。另开一个窗口，双击本地的 [选文预览页](../browser/selection.html)。保持其余文件在同一目录。文档网站可能只展示源码。
2. 点「载入合成示例」，再点「只用选中部分」。第二栏应只显示下方 56 字符的片段。演示的来源依据固定为合成示例，请只输入合成内容。获准保存的非个人选文另用[持久任务](guide.md)，通过 `--selection-basis` 写明实际许可依据，核对干净的来源 URL 并只选取必要部分。
3. 核对来源、用途和选文，勾选许可，再点「生成并选中 JSON」。按 `⌘C` 或 `Ctrl+C` 复制。修改来源、代号或正文会清除上次确认和输出。「清空」不会清除操作系统剪贴板。
4. 在工作台点「导入选文」，展开「粘贴选文 JSON」，粘贴、复核、确认并保存。首轮 `added` 为 1，重复提交的 `duplicates` 为 1。返回列表，打开证据可看到来源 `browser`。本演示使用内存，按 `Ctrl+C` 退出后重置。

<!-- example: excerpt -->
```json
{"platform":"site","url":"https://fixture.example.invalid/brief","text":"Looking for an AI search specialist. Can we get a quote?"}
```

地区 `region` 和语言 `language` 选填，只记录有依据的来源标签，例如 `서울` 与 `ko-KR`。留空不会推断。地区限制任务会过滤缺失地区的记录。改动任一标签后都要重新确认。

**输入边界**　页面不读剪贴板、不扫描当前标签页、不写数据库。使用 `platform`、`url` 和 `text`。来源代号匹配 `[a-z][a-z0-9_-]{0,39}`。网址为 HTTPS、小写 ASCII 主机、无端口、登录路径、凭证、参数、片段或百分号编码。预览只接受 1–2000 个字符。CLI、工作台表单和 `add_selection` 接受单条最多 4000 个字符及[列出的可选字段](agents.md)。`--selection-basis` 仅授权此会话接收已确认选文，不能证明鼠标选区或权利归属。遇到筛查误报就停止复核，不要规避检查。

**可选右键入口**　[Manifest V3 源码](../browser/manifest.json)只申请 `contextMenus`。用户在许可范围内主动选择文本并点击菜单后，扩展只把顶层、非编辑区的选文和网址传到本地预览。一次性句柄最长 30 秒，新的选择、工作进程结束或超时会让旧句柄失效。拒绝隐身窗口、受限域名和不安全链接。未安装、未做 Chrome 实机验证。此步骤无需启用扩展。

## 2. 授权读取一次，手动停止下一次

<!-- example: browserDesk -->
```sh
python3 -I -S -B run.py browser-demo --desk
```

打开终端输出的地址，点「浏览器记录」。这是[固定 HTML](../examples/browser-page.html)的**文本回放**。第一段进入待审，显示 1 / 2。十分钟内点「停止这次读取」，应看到 `operator_stop`。返回列表，第一段仍在，停止按钮消失。无后台调度。按 `Ctrl+C` 退出。

<!-- example: browserNative -->
```sh
python3 -I -S -B run.py browser-demo logistics --webkit --desk
```

此命令是 **macOS 本机 WebKit 验证**。系统必须已有 `/usr/bin/osascript`、AppKit 和 WebKit。代码先核对 SHA-256，再用非持久视图在 `about:blank` 中渲染合成页面，只读指定的可见物流段落。示例 HTTPS URL 仅标识合成来源。未打开远程页面、用户浏览器或真实账号。去掉 `--desk` 可只打印 JSON，进度为 1 / 1，状态为 `complete`。不具备本机引擎时使用上一条回放命令。

## 3. 在独立目录复现 CLI 与审计

在同一终端依次运行。使用私有目录和内置合成政策，每次重做都新建目录。若某步失败，先停止。

<!-- example: browserSetup -->
```sh
REVIEW_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create briefs geo
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" select briefs --basis synthetic < examples/selection.json
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" selection-log briefs
```

应看到一条手动选文回执，含摘要和结果，不含原文。下列命令仅确认[模拟授权](../examples/browser-policy.json)。

<!-- example: browserGrant -->
```sh
RUN_ID="$(python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-start briefs --policy examples/browser-policy.json --confirm-permission | python3 -I -S -B -c 'import json,sys; print(json.load(sys.stdin)["run"])')"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-status briefs "${RUN_ID:?}"
```

状态应为 `ready`，到期前执行下面的固定样本读取。

<!-- example: browserRead -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-fixture briefs "${RUN_ID:?}"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-audit briefs "${RUN_ID:?}"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list briefs
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" show briefs 2
```

预期事件顺序为 `granted → reserved → checked → received → complete`。列表有两条待审记录。第二条来源为 `authorized-browser`。记录身份使用来源 URL 和区域编号的哈希，再由任务按平台、来源身份、正文与语境去重。手动输入与授权输入可能具有不同来源身份，不保证跨入口合并。

<!-- example: browserBound -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" mcp briefs --browser-run "${RUN_ID:?}" <<'RPC'
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"local-check","version":"1"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"browser_status","arguments":{}}}
RPC
```

预期三个响应、六个工具，状态仍为 `complete`。通知无响应。示例验证本机 stdio 与已结束记录，不能重开授权。

### 随时停止

<!-- example: browserStop -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-runs briefs
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-stop briefs "${RUN_ID:?}"
```

停用操作可以重复。对已完成的记录只返回原状态。如需在工作台操作，用相同目录运行下一条命令，打开「浏览器记录」。只有启用 `--allow-browser-stop` 且记录尚有效时才出现停止按钮。手动停止不删除已提交的记录。另行中断宿主任务并核对状态。

<!-- example: browserControl -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" desk briefs --allow-browser-stop
```

## 4. 接入宿主时的约束

参考 [Python 客户端](../app/browser_client.py)与[本机样例](../app/local_webkit.py)。`step(policy, call, host, cancelled)` 在网页之外执行一次。`call` 只接受固定工具名和 JSON 参数，返回已解码的工具结果。用回调把 MCP 的 `content[0].text` 解码为对象，检查 `isError` 和 JSON-RPC 错误，失败立即停止。普通只读 MCP 与本模式隔离。`--browser-run` 只能绑定一个任务和一份授权，禁止同时设置 `--selection-basis`、`--allow-review` 或 `--allow-export`。工作进程看不到线索列表，不能启动新授权。

1. 运营者先在宿主以外核实权限、有效期、地区与用途。`basis` 只接受 `fixture`、`owner` 或 `written`。后两者必须包含带时区且覆盖整个授权窗口的 `valid_until`。`permission_ref` 只填不含隐私的短编号，证据原件由运营者另保管。`purpose` 固定为 `nonpersonal_review`。不得把许可文件、票据或命令交给网页。
2. `browser_status` 核对范围摘要，`browser_next` 先占用一次额度。只有 `check_open_page` 允许核对已打开、无登录、无跳转的页面元数据。`wait`、`hold`、`halt` 均不读取。宿主应在操作前核对独立权限、域名、文档身份和可见性。不能隔离登录态或限制到一个区域时退回手选。
3. `browser_check` 传入 `ticket`、`url`、`section` 及 `access=public_no_login`。只在返回 `read_visible_text_once` 且再次确认未取消时读取一次。宿主的 `read_visible` 只接收文档标识、固定区域代号和上限。禁止截取整页、读取隐藏字段、注入网页脚本或自动导航。
4. 读取后再查权限、文档身份、地址和访问状态。`browser_submit` 提交前三项、`outcome=visible`、`review=permitted_nonpersonal` 与 `text`。有登录提示、挑战、跳转、限流、缺失、敏感信息、拒绝或撤权时，不传正文，只传票和对应停止结果。`browser_stop` 撤销本地授权，`browser_audit` 读取事件。

<!-- example: stopOutcome -->
```json
{"ticket":"<single-use ticket>","outcome":"challenge"}
```

上例为格式说明，不含有效票。完整停止信号如下。

`login_required` · `access_denied` · `challenge` · `rate_limited` · `redirect` · `scope_changed` · `missing` · `sensitive` · `revoked` · `cancelled` · `host_error`

## 5. 限额、留存与排错

- 每次限定一个精确 HTTPS 地址、1–10 个唯一 `sections` 代号、每段最多 2000 字符。`ttl_seconds` 为 60–3600 秒。`min_interval_seconds` 为 60–3600 秒，所有计划片段必须有机会在到期前开始。单票最多 60 秒。每个数据库内同一主机跨任务最多一个活动授权、滚动 24 小时 20 次预留。停止不退回次数。挑战、限流、拒绝访问等事件额外冷却 24 小时。此为本地上限，不能代表平台配额、许可或封禁概率。
- `selection-log` 和 `browser-runs` 最多返回最近 100 条。审计记录包含事件、时间、结果或摘要。授权的完整范围与入选正文仍存在本机 SQLite，摘要也可能被关联。`snapshot` 在副本中停止未结束授权并保留历史。副本间不共享后续限额。详见[安全说明](../SECURITY.md#zh)。
- `permission_required`、`permission_expires`、`excluded_host` 或 `fixture_only` 表示授权或范围不符。停止并核实，不能通过改标签、换域名或切换账号绕开。`host_busy` 时先核查同一主机的授权，`ticket_expired` 或 `run_closed` 时不再读取。`stop_unconfirmed` 表示无法确认本地停止，先停止宿主再通过 CLI 核实。`webkit_unavailable` 或 `webkit_sample_failed` 时可用纯文本回放，保留渲染未通过的标记。
- 没有把页面文本拼入命令的步骤。保护终端、工具调用历史和本地数据库。接收端会拦截部分中英韩登录、验证码、访问受限与限流提示。过滤器只能识别部分敏感格式。明确授权、最小范围、独立审查和宿主隔离仍需由操作者落实。
