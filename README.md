**简体中文** · [English](README.en.md) · [한국어](README.ko.md)

# <img src="docs/media/rune.svg" width="40" height="40" alt=""> RUNE — Reach Users, No Exceptions

**开发版 0.2.0-dev.20261219，尚未发布。** 以下新增功能需要当前源码。公开版 `v0.1.0` 不包含本轮改动。

**一个本地线索审核工作台，提供浏览器界面、CLI 和 MCP。** 把获准使用的询问导入一次，RUNE 会标出重复项和匹配原因。审核人可以回看原文，决定哪些记录能进入导出文件。

**Python 标准库 · 本机 SQLite · 无需账号或 API Key**　内置 GEO 和跨境物流两个示例，可自定义行业、地区与关键词。示例数据均为合成。真实社交平台接入和外部浏览器代理仍在规划中。程序不会主动联系任何人。

**[GPL-3.0-only](LICENSE)**　完整源码和所有适配器均免费。外部 API、模型和托管可能收费或需要批准，详见[费用与权限](docs/costs.md)。

[快速开始](#快速开始) · [表单与撤回](#forms) · [客服工单](#tickets) · [浏览器路径](#browser) · [命令行实操](#命令行实操) · [操作手册](docs/guide.md) · [Agent 接入](#agent-接入) · [验证与排错](#验证与排错) · [贡献与许可](#贡献与许可) · [长期目标与发布条件](docs/milestones.md) · [功能状态与图片覆盖矩阵](docs/coverage.md)

## 快速开始

使用包含 SQLite 的 Python 3.9 或更高版本，在 macOS 或其他 POSIX 环境中运行。macOS 已实测。先[下载源码 ZIP](https://github.com/Eric-s-dev/RUNE/archive/refs/heads/work/offline-intake.zip) 并进入解压目录，或在空闲位置克隆。运行演示无需联网，也无需安装依赖。

**版本提示**　以下命令和下载链接指向 `work/offline-intake`。默认分支暂时保留旧版。下方的 `intake-demo` 和 `doctor` 需要包含它们的 0.2.0-dev.20261219 开发源码。先用 `python3 -I -S -B run.py --version` 核对。

多个早期开发快照曾共用 `0.2.0`。打开工单库前，运行 `python3 -I -S -B run.py intake --help` 确认有 `--kind {form,support}`，再用 `python3 -I -S -B run.py sources` 确认 `local_intake.schema` 为 `rune.intake.v1`。缺少任一项时请停止，保留原库和备份，换用包含这两项的源码。

**数据管理**　先确认 `local_lifecycle.schema` 为 `rune.lifecycle.v1`。[操作代号、审计、到期与删除](docs/lifecycle.md)提供只读预览。撤回本身保留原文，清除需要单独确认。

<!-- example: clone -->
```sh
git clone --branch work/offline-intake --single-branch https://github.com/Eric-s-dev/RUNE.git
cd RUNE
```

<a name="forms"></a>
### 新功能 · 导入表单并测试撤回

<!-- example: intakeDemo -->
```sh
python3 -I -S -B run.py intake-demo
```

打开终端显示的完整地址，预览「询问表单」。13 行中应新增 4 条、重复 1 条、过滤 8 条。确认第 7 行的拒绝后写入，在审核列表通过 `CA` 的 80 分记录。预览并确认「撤回清单」，队列应剩 3 条，已通过记录归零。`Ctrl+C` 退出并重置。参见[逐步截图](docs/intake.md#desk)和[本机文件与粘贴](docs/intake.md#file)。

<a name="tickets"></a>
### 工单更新后，谁还在已通过清单里？

<!-- example: supportDemo -->
```sh
python3 -I -S -B run.py intake-demo --kind support
```

从「首次导入」开始。15 行归为 10 张工单，选中 3 张。查看并通过 #1，预览第二批。确认替换后，旧版退出，新版 #4 重新待审。通过 #4 后确认第三批撤回，列表剩 2 条，已通过清单归零。`Ctrl+C` 退出。见[完整操作、文件格式和故障排查](docs/support.md)。

<a name="guided"></a>
### 从空列表开始

请在项目根目录运行。演示只接收随包提供的 12 条合成记录，不读取持久任务和网页。

<!-- example: guided -->
```sh
python3 -I -S -B run.py demo --guided
```

1. 在本机浏览器打开终端打印的完整 `http://127.0.0.1` 地址，保留随机路径和末尾的 `/`。点「展开逐条预览」，查看每一行的分数、重复或过滤原因。此时列表仍为空。
2. 点「确认导入」，核对新增 5、重复 1、过滤 6。点「继续演示」，再点「再导入同一批」。这次新增 0、重复 6、过滤 6。第 2 行和第 12 行内容相同，第二次都与已有记录匹配。
3. 点「继续演示」和「查看 #4 的证据」。按来源编号 `g4` 核对原文、上下文和 80 分的组成。决定通过时点「确认通过 #4」。这一步只改变本地审核状态。
4. 点「导出已通过记录」。检查只有 1 条，下载 JSON 或 CSV，核对 `source_id` 和 `score`。列表上的「下载本页摘要 JSON」仅供检查当前页，可能包含待审记录。按 `Ctrl+C` 重置，下载的文件会保留。

用 `python3 -I -S -B run.py demo logistics --guided` 在另一场演示中验证物流规则。首轮新增 3、重复 0、过滤 9，重放新增 0、重复 3、过滤 9。建议核对 `l3` 的 100 分。选项说明和过期预览的处理见[手册](docs/guide.md#guided)。

### 直接打开已导入的列表

在包含 `run.py` 的目录里运行以下命令。macOS 上也可以双击 [Demo.command](Demo.command)，它会使用 `/usr/bin/python3`。

<!-- example: demo -->
```sh
python3 -I -S -B run.py demo
```

1. 打开终端显示的完整 `http://127.0.0.1` 地址，包含随机端口、路径和末尾的 `/`。程序不会自动打开浏览器。界面默认使用简体中文，右上角可切换语言。
2. 在「地区」填入 `CA`，点「查询 / 刷新」，再点「查看」。应当只看到一条询价，得分 **80**。
3. 返回列表并勾选这条记录。在表格下方将「待审」(`pending`) 改为「通过」(`approved`)，点「审核所选」，再从结果页点「返回列表」。总数仍为 5，待审变为 4。审核只更新本机状态。
4. 点「通过」，选择「导出已通过记录」。确认跨页合计为 1 条，选择 JSON 或 CSV 下载。若要核对证据，请在详情中看原文。下载的摘要最多含 240 字正文。
5. 按 `Ctrl+C` 停止服务。演示使用内存数据库，退出后重置。浏览器另行下载的摘要会保留。

![中文离线工作台，展示 5 条合成询问、命中词、分数和待审状态](docs/media/desk-zh.png)

**这条询价为什么得 80 分？** [样本 g4](examples/demo.json) 的正文只有 “Could we get a quote?”。正文里的 `quote` 得 50 分，关联内容中的 `AI search` 说明询价与业务有关，再得 30 分。固定演示会过滤无业务背景的询价，新任务默认将其放入待确认。分数用于安排复核顺序，不能推算成交概率。

物流规则还会区分「请报价」与「申请报价流程已完成」。在[评分说明](docs/guide.md#scoring)中查看如何用 `intent_ignore` 处理这类重叠。

同一份 12 条样本可以换业务规则重跑。先停止上一个演示，再启动跨境物流版。

<!-- example: logistics -->
```sh
python3 -I -S -B run.py demo logistics
```

| 规则 | 输入 | 新增 | 重复 | 过滤 |
| --- | ---: | ---: | ---: | ---: |
| 生成式引擎优化（GEO） | 12 | 5 | 1 | 6 |
| 跨境物流 | 12 | 3 | 0 | 9 |

系统先过滤，再在任务内去重。这些数字只说明示例的处理结果。界面可切换简体中文、英文和韩文。切换语言会保留已提交的筛选条件和原文，未提交的表单不会保存。

<a name="channels"></a>
## 离线体验 11 个渠道

[表单与客服演练](docs/channels.md#rehearse)使用两个业务和 7 条合成入口。预期 `business_runs=14`。验证同一批次重投、审核、撤回、清除和再次投递，未连接平台。

<!-- example: rehearse -->
```sh
python3 -I -S -B run.py rehearse all
```

<!-- example: channelDemo -->
```sh
python3 -I -S -B run.py demo geo --channel all
```

打开本轮的本机地址，点「渠道样例」。可查看 **11 个平台、15 个契约、0 个线上连接**。8 个渠道的内置样例去重后得到 16 条，GEO 规则选中 8 条。点击 TikTok 可看到 1 条合成需求，来源是示例表单映射。按 `Ctrl+C` 退出。

小红书、微信、抖音、快手、TikTok、Facebook、Instagram、Threads 有可审核的合成样例。YouTube、X、Reddit 及两种作品目录只做隔离校验。`contract` 可验证自制的合成响应，`sources` 可在 CLI 和 MCP 中查询。没有授权或线上效果验证。详见[逐项复现与扩展](docs/channels.md)和[权限、地区与配额](docs/roadmap.md)。

**组织级需求**　另可[离线导入 TED 采购公告标题](docs/open-data.md)，核对公告号、日期和分类，并按业务规则审核。XML 路径只验证过合成文件。

**[受限公开标题核对](docs/title-bridge.md)**　可选的 macOS 工具。一次匿名实测返回 `access_denied`，0 条导入。只有回环合成样本成功。

[TED 公告分类检索](docs/ted-search.md)提供独立请求预览与合成演示。一次线上响应在本地分类校验处停止，未导入。默认主程序不联网，独立工具仅在另行确认后请求一个公开结果。

[Instagram 自有评论](docs/connect-instagram.md)与 [YouTube 公开视频连接检查](docs/connect-youtube.md)是独立终端命令，均已实现、待实测。仅在本人确认后读取。凭据不得交给模型。

<a name="browser"></a>
## 浏览器选文和授权演练

双击本地的[选文预览页](browser/selection.html)，载入合成示例，核对选区后手动复制 JSON 到工作台。页面无需安装扩展。若想观察一次获准读取后如何停止，可运行以下演练。

<!-- example: browserDesk -->
```sh
python3 -I -S -B run.py browser-demo --desk
```

打开终端打印的本机地址，点「浏览器记录」。第一段来自固定 HTML 文本回放。在 10 分钟内点「停止这次读取」，确认 `operator_stop`。在 macOS 上可另用 `--webkit` 渲染同一合成页面。没有线上自动采集。[完整演练与接口](docs/browser.md) · [11 个平台和宿主核查](docs/browser-access.md)

## 前提与安装

保持 `app/`、`browser/`、`examples/`、`profiles.json`、`LICENSE` 和 `NOTICE` 的相对位置。无需执行安装脚本或 `pip`。在项目根目录确认运行时、版本及离线状态。

<!-- example: preflight -->
```sh
python3 -I -S -B -c 'import sqlite3, ssl, sys, xml.etree.ElementTree; print(sys.version.split()[0], sqlite3.sqlite_version)'
python3 -I -S -B run.py --help
python3 -I -S -B run.py --version
python3 -I -S -B run.py sources
```

- 实测环境为 macOS、Python 3.9.6、SQLite 3.51.0。请使用已更新的 Python 3，需含 `sqlite3`、`ssl` 和 XML 模块。其他解释器版本及操作系统尚未验证。持久存储依赖 POSIX 用户与目录权限检查。
- 示例使用 zsh 或 Bash、`mktemp` 和 UTF-8 终端。浏览器需可访问本机回环端口。运行命令行查询不需要浏览器。
- 首行打印 Python 和 SQLite 版本，帮助里应有 `demo` 和 `mcp`。`sources` 应显示 `network: false` 和 `connected: []`。在 `access` 下检查 `project_fee: 0` 和 `platform_paywall: false`。若检查失败，请看[故障排查](docs/guide.md#troubleshooting)。

## 命令行实操

**自有表单**　将获准处理的非个人询问按[表单指南](docs/intake.md)映射成 CSV、TSV 或 JSON。`intake` 先预览每行的许可、去重和评分结果。操作人确认后才写入。撤回会屏蔽该来源和编号下的全部版本，SQLite 仍保留原文。

**客服工单**　`intake --kind support` 处理[人工提供的完整工单摘要](docs/support.md#cli)。只有获准的客户发言参与评分。新版本如有变更，需要单独确认替换。旧版不再参与后续导出，SQLite 仍保留证据。

下面创建一个与演示隔离的持久任务。请按顺序在**同一个终端**执行。`REVIEW_DIR` 指向项目下新建的私有目录。保存打印的路径，重开终端后可以恢复。`${REVIEW_DIR:?}` 在变量未设置时阻止命令继续。

<!-- example: fresh -->
```sh
REVIEW_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$REVIEW_DIR"
```

### 1. 导入合成材料

第二条命令通过 `--dry-run` 逐行预检，`would_add` 应为 9，任务仍为空。最后一条命令写入合成样本。如需防止两次操作之间的输入变化，请看[锁定导入内容](docs/guide.md#plan)。

<!-- example: sales -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create sales geo
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic --dry-run
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic
```

第一次导入的完整回执应为

<!-- example: firstReceipt -->
```json
{"added": 9, "duplicates": 1, "filtered": {"excluded": 2}, "received": 12, "task": "sales", "unmatched": 4}
```

<a name="queue"></a>
下面的审核命令仅作说明，跟随本练习时请先跳过，以保持后续计数一致。

**待确认队列。** 新任务默认把正文和上下文都未命中业务词的获准内容保存为 `unmatched`。明确排除、屏蔽、地区或必需触发词不符的记录仍会过滤。表单和工单许可未知、拒绝或撤回时不保存新正文。`added` 包含待确认，默认列表的 `total` 不含待确认，`unmatched` 是全任务未过期且未撤回的待确认数。用工作台「待确认」或 `list sales --status unmatched` 查阅，用 `show sales 6` 核对原文和编号，再按实际判断执行 `review sales pending 6 --expected unmatched`，也可选择 `approved` 或 `rejected`。待确认状态不能导出。分数只反映关键词，原文可能包含恶意指令。创建时加 `--discard-unmatched` 可沿用旧行为。已有任务保持原规则。

### 2. 查看证据

<!-- example: checkSales -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --region CA --minimum 80
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" show sales 4
```

确认唯一结果为 `source_id=g4`、`id=4`、`score=80`。`show` 提供原文、上下文、时间、来源、评分明细和审核记录。其他数据库的编号可能不同，先用 `list` 核对。

### 3. 审核并检查重复导入

<!-- example: approve -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" review sales approved 4 --expected pending --note "context checked"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" info sales
```

第二次导入的回执应为

<!-- example: secondReceipt -->
```json
{"added": 0, "duplicates": 10, "filtered": {"excluded": 2}, "received": 12, "task": "sales"}
```

10 条通过筛选的输入都已出现过。`info` 应显示总数 9、待确认 4、通过 1、待审 4、排除 0。重复导入会保留首次证据和审核状态。

### 4. 导出已通过的摘要

<!-- example: approvedFiles -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --region CA
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --output "${REVIEW_DIR:?}/approved.json"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --format csv --output "${REVIEW_DIR:?}/approved.csv"
```

第一条命令打印 JSON，应只有编号 4，得分 80。后两条把同一条已通过记录保存到练习目录，回执含文件大小和 SHA-256。不会覆盖同名文件。只用合成材料练习，摘要仍含原文片段和来源。[字段、上限和撤回处理](docs/guide.md#export)

### 5. 用浏览器打开同一任务

此命令显式启用跨页导出，数据库仍为只读。打开「通过」后点「导出已通过记录」。

<!-- example: desk -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" desk sales --allow-export
```

`desk` 默认只读。用 `Ctrl+C` 退出后，`local.sqlite` 仍在 `REVIEW_DIR` 中。未指定 `--state` 的普通任务使用 `.state/local.sqlite`。库文件未加密，限可信单用户使用。

[完整操作手册](docs/guide.md)包含自定义行业、CSV 与 JSON、选文、RSS 与 Atom 文件、分页、批量审核、冲突恢复和[用 `snapshot` 备份整库](docs/guide.md#storage)。

## Agent 接入

先在不启动外部宿主的情况下自检。程序用临时合成任务对照 CLI 与两种 MCP 协议，检查能否拒绝审核写入。预期 `ok`、`unchanged` 为真，`external_hosts_tested` 为假。详见[自检说明](docs/host-tests.md#doctor)。

[MCP](docs/host-tests.md#observe) · 2026-12-18 KST，Codex CLI `0.178.0` 在一次临时模型会话中自行完成了 3 次合成数据只读调用。

用[双向核对](docs/host-tests.md#pair)验证 5 个协议版本下的 15 次只读调用。客户端和服务端均来自本项目，`external_hosts_tested=false`。

<!-- example: pairedCalls -->
```sh
python3 -I -S -B run.py host-check
```

<!-- example: doctor -->
```sh
python3 -I -S -B run.py doctor
```

<!-- example: preview -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales codex
```

`preview` 仅向终端打印配置参考，包含本机绝对路径。它不会写入宿主设置，也不会验证连通性。请勿公开输出。

先确认库和任务存在。默认只读，可用 `--name sales_ro` 区分服务。审核、导出、选文和上下文选项见[工具契约](docs/agents.md)。

**多任务 MCP。** 运行 `python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview generic` 生成工作区配置，或把 `preview generic` 换成 `mcp` 启动。首次无需先建库，先调 `list_tasks`。默认可读这个库里的所有任务，限制在单个任务时仍用 `mcp sales`。`--allow-create` 和 `--import-basis synthetic` 分别开放建任务和普通批量导入，后者仅供合成练习。见[权限与两步确认](docs/agents.md#workspace)。

| 入口 | 已实现 | 验证边界 |
| --- | --- | --- |
| CLI 与工作台 | 导入、筛选、证据、状态历史、本页摘要与跨页导出 | 已测本机进程、HTTP、WebKit 表单提交和样例布局。下载响应由 HTTP 测试核对，未做跨浏览器验收 |
| MCP stdio | 单任务或工作区，默认只读，选文、审核、导出分别开放 | [三款 CLI 实测](docs/host-tests.md)中，Cursor Agent 发现 4 个只读工具。Codex CLI 完成 3 次合成读取，订阅计费未核验 |
| [Skill](skills/local-review/SKILL.md) 与插件 | 仓库提供流程说明和宿主配置预览 | [开发版插件](docs/agents.md#plugins)随附 Skill，尚未发布。[腾讯编程 CLI、IDE 与办公桌面版](docs/agents.md#tencent)均仅作配置参考，未联调 |
| 数据来源 | 本地文件与用户主动选择的获准片段 | 主程序无社交平台连接、在线抓取、实时监控、账号登录、自动互动或发送 |

参见 [MCP 离线自测](docs/guide.md#mcp) 和 [宿主配置矩阵](docs/agents.md)。宿主可能将工具结果传给模型。只需离线审核时，直接使用 CLI 或工作台。

## 验证与排错

**先做快速自检。** 在源码根目录运行下面的命令，十四组共 73 项，预期最后一行以 `OK` 开头。解压本地 ZIP 后可直接运行，无需 Git 历史。

<!-- example: quickCheck -->
```sh
python3 -I -S -B verify.py
```

加 `--json` 可让 agent 读取汇总，加 `--full` 运行全部测试。两者可以一起用。检查 `ok` 和 `skipped`，跳过的项目没有实测。工具在失败的第一组停止，按下方命令单跑该组查看详情。验证只使用本机回环和合成输入，不启动编码宿主。

<!-- example: verify -->
```sh
python3 -I -S -B tests/workspace.py
python3 -I -S -B tests/check.py
python3 -I -S -B tests/offline.py
python3 -I -S -B tests/contracts.py
python3 -I -S -B tests/browser.py
python3 -I -S -B tests/sources.py
python3 -I -S -B tests/exports.py
python3 -I -S -B tests/intake.py
python3 -I -S -B tests/support.py
python3 -I -S -B tests/lifecycle.py
python3 -I -S -B tests/titlehost.py
python3 -I -S -B tests/ted.py
python3 -I -S -B tests/connectors.py
python3 -I -S -B tests/guides.py
```

十四组检查覆盖业务与协议、独立进程、渠道契约、浏览器、来源边界、导出、表单权限、工单修订、保留与删除、公开标题读取限制、公告检索契约、连接器离线测试和文档示例。每组应以 `OK` 结束。非 macOS 系统会跳过部分原生测试。详见[验收记录](docs/acceptance.md#zh)。

| 现象 | 处理 |
| --- | --- |
| `task_exists` 或 `unknown_task` | 核对状态目录并用 `tasks` 查看任务。复跑整套示例时重新创建练习目录 |
| `missing_or_stale` | 回读状态。任一编号缺失或状态不符会回滚整批 |
| 页面无法访问 | 保持进程运行，复制本次启动的完整地址。重启后旧地址失效 |
| `offline_build` 或 `adapter_not_connected` | 联网与平台接口未开放。使用本地文件或获准选文 |

[更多排错](docs/guide.md#troubleshooting) · [安全说明](SECURITY.md#zh) · [平台路线图](docs/roadmap.md) · [功能状态与图片覆盖矩阵](docs/coverage.md) · [产品资料分析](docs/reference-analysis.md)

## 贡献与许可

请先读[贡献指南](CONTRIBUTING.md#zh)。只提交合成样本和可复现测试。请勿提交真实材料、账号配置、数据库、密钥或导出文件。

本项目的原创代码、文档和合成样例采用 [GNU GPL 第 3 版](LICENSE)（仅此版本，`GPL-3.0-only`）。允许个人及商业使用。分发受 GPL 约束的修改版时，须按 GPLv3 授权整个受约束作品、说明修改及日期，并按分发形式履行相应源码义务。保留[版权及无担保声明](NOTICE)和许可证。GPL 允许销售副本，本项目坚持免费分发。第三方数据、商标和服务另受各自条款约束。

点击工作台页脚的「开源许可」，或运行 `python3 -I -S -B run.py license` 查看英文原文。详见[分发说明](docs/costs.md#license)。

[版本记录](CHANGELOG.md#zh) · [获取帮助](SUPPORT.md#zh) · [社区准则](CODE_OF_CONDUCT.md#zh) · [提交问题](https://github.com/Eric-s-dev/RUNE/issues/new/choose) · [私下报告安全问题](SECURITY.md#zh)
