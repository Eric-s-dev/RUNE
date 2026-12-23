[简体中文](#zh) · [English](#en) · [한국어](#ko)

# 离线验收 · Offline checks · 오프라인 검증

2026-12-23 KST · macOS · Python 3.9.6 / SQLite 3.51.0 · Python 3.12.13 / SQLite 3.50.4 · 0.2.0-dev.20261228 development

Company coverage includes the real loopback HTTP desk, CLI and MCP stdio with synthetic sheets, as well as file retention through confirmation and a narrow target form in system WebKit. Company intake has no Windows, Linux or external host run in this batch. Earlier dated checks below remain historical.

<!-- example: verify -->
```sh
python3 -I -S -B tests/business.py
python3 -I -S -B tests/ads.py
python3 -I -S -B tests/follow.py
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
python3 -I -S -B tests/windows.py
```

| Suite | Tests | Result |
| --- | ---: | --- |
| [business.py](../tests/business.py) | 18 | OK |
| [ads.py](../tests/ads.py) | 48 | OK |
| [follow.py](../tests/follow.py) | 16 | OK |
| [workspace.py](../tests/workspace.py) | 35 | OK |
| [check.py](../tests/check.py) | 80 | OK |
| [offline.py](../tests/offline.py) | 27 | OK |
| [contracts.py](../tests/contracts.py) | 35 | OK |
| [browser.py](../tests/browser.py) | 40 | OK |
| [sources.py](../tests/sources.py) | 20 | OK |
| [exports.py](../tests/exports.py) | 29 | OK |
| [intake.py](../tests/intake.py) | 84 | OK |
| [support.py](../tests/support.py) | 34 | OK |
| [lifecycle.py](../tests/lifecycle.py) | 21 | OK |
| [titlehost.py](../tests/titlehost.py) | 8 | OK |
| [ted.py](../tests/ted.py) | 11 | OK |
| [connectors.py](../tests/connectors.py) | 15 | OK |
| [guides.py](../tests/guides.py) | 34 | OK |
| [windows.py](../tests/windows.py) | 20 | OK |
| **Total** | **575** | **OK** |

<a name="zh"></a>
## 中文记录

- [MCP](host-tests.md#observe) · 2026-12-18 KST，Codex CLI `0.178.0` 在临时模型会话中通过 `initialize` 2025-06-18 对内存测试服务完成 3 次合成读取。

- [macOS 隔离预检](host-tests.md#isolation)用 `--fixture-only` 核对本机 Codex 和 Claude Code 的签名与对应的合成配置片段。两次各通过 15 次项目内调用，均未启动宿主。

- [入站演练](channels.md#rehearse)用 3 条表单路径和 4 条客服路径分别跑 GEO 和物流。14 组内存演练均验证审批、导出、撤回、清除和重放。其余 8 条只检查契约。

- [请求范围与回调检查](channels.md#callbacks)核对 9 条读取和 6 类事件，增加合成地址校验、时间窗口、重放与正文冲突测试。未开通线上回调。

- [调用回执核对](host-tests.md#pair)覆盖 5 个协议版本的 15 次本机读取。`host-check` 检测混用回执、调用乱序、额外工具和超时。

- **[标题读取](title-bridge.md)**　限定回环合成页面和临时日志，验证导航限制、限速、重放、错误分类与内存 MCP。单次公网试验单独报告，不计入通过项。
- [TED 公告分类检索](ted-search.md)提供独立请求预览与合成演示。一次线上响应在本地分类校验处停止，未导入。默认主程序不联网，独立工具仅在另行确认后请求一个公开结果。

- **容量和并发**　独立构造 500 条合成记录完成导入、重放、审核、撤回和再次重放。地区筛选的 207 条分页为 50、50、50、50、7。确认写入前在事务内再查预览版本和期限。两条持续连接的本机 MCP 会话在撤回后均无法再次读取该条目。旧版同名未关联来源报 `source_conflict`。

- **[表单导入与撤回](intake.md#desk)**　使用独立的 13 行合成表单。GEO 新增 4、重复 1、过滤 8，物流新增 3、重复 1、过滤 9。通过后按编号撤回，列表、证据、MCP 和后续下载不再返回原记录。验证两个进程争用、旧页面、重复提交、整批回滚和回环上传校验。系统 WebKit 在内存中构造测试文件，实际上传 CSV、粘贴 TSV 并提交表单。另有 138 项布局检查，包括广告线索导入、审核列表和电话表在三语、1260 / 390 / 320 像素下的显示。未调用系统文件选择器。
- **[客服工单与修订](support.md#demo)**　15 行合成资料合并为 10 张工单，GEO 与物流分别选中 3 张。覆盖版本冲突、审批失效、两种确认、撤回后的重放和旧下载拦截。两个独立 MCP 进程读取更改。本机 WebKit 点击完成首批导入、查看客户证据、审批、替换和撤回。另检查 8 个页面状态 × 3 种语言 × 3 个宽度，共 72 个组合。未接入真实客服、平台或外部宿主。 韩语工作台使用内存 CSV 和粘贴的 JSON 修订，关闭服务后经 CLI 重读，核对新版本、待审状态和导出计数。
- **意向例外。** 验证旧词表保持原分、物流申请流程描述得 50 分、另有独立请求时得 100 分。重叠片段、输入边界、列表正向词和三语详情由本地合成样例覆盖。
- **一致性与损坏检测**　临时 WAL 库中让另一个连接在两次读取之间修改审批、替换或撤回，核对单个响应的状态、历史、行数与列表。模拟错位的编号关联和不一致的撤回状态。另将 500 条已通过记录各半替换和撤回，核实已通过清单为空，重放无新增。
- **[本机自检](host-tests.md#doctor)**　仅启动 RUNE 自己的 CLI 和 MCP 子进程。比较 5 条记录和 80 分样本，确认拒绝审核写入并复核数据库字节。12 份宿主预览为静态检查，本轮没有启动外部客户端。

- **[本机浏览器实测](../tests/loopback.js)**　系统 WebKit 的非持久会话实际加载两个合成任务的本机地址，点击确认导入、重放、地区筛选、证据、审核、导出预览和选文提交。只在 HTTP 测试里核对下载字节，不写浏览器下载目录。复现并修正同源表单 403 与空闲预连接阻塞，仍拒绝 `Origin: null`。验证产生的测试数据库在独立临时目录中，结束后清理。
- **[从空库开始](guide.md#guided)**　两个业务分别运行三种语言的 HTTP 表单。先预览并确认，再重复导入，按页面实际链接打开证据、确认审核和下载 JSON、CSV。检查退出重置、导入前后数量、错误的摘要、跨来源请求、非法字段和旧预览返回 409。另用系统 WebKit 的非持久会话检查 72 个组合，涵盖 8 个界面、3 种语言、1260 / 390 / 320 三种像素宽度，核对布局、表单和按钮是否被遮挡。无页面联网，未做真机或外部浏览器自动化验证。

在仓库根目录依次运行以上命令。使用合成输入、临时数据库和本机回环服务。测试结束后临时目录自动释放。测试不需要账号、API key、安装包、真实客户或公网。

- **核心与协议。** 检查筛选、去重、审核回滚、时间区间、作者和作品、增量游标、权限与错误。覆盖实际 stdio 子进程、旧版握手和新协议元数据。早期选文允许链接为空但有编号，现已统一在入库层拒绝并加入回归。
- **界面与持久化。** 分别启动 GEO 和物流演示，经 HTTP 检查详情、批审、导入、重复和导出，确认关闭演示不会创建指定状态目录。另从不同目录启动 Demo.command，验证跨进程持久化和离线错误。
- **[从导入到导出](guide.md#export)。** 同一任务经 CLI 预检、写入与重放，通过本地 MCP 确认 80 分证据并审核。工作台、CLI、MCP 的已通过 JSON 数据相同，工作台与 CLI 的 CSV 字节一致。另一进程撤回审核后，旧的下载表单返回 409。205 条中导出 203 条已通过记录，隔离其他任务，核对文件不覆盖、公式前缀防护和超限拒绝。
- **数据。** 同一批 12 条合成输入，GEO 新增 5 条、重复 1 条、过滤 6 条。物流新增 3 条、重复 0 条、过滤 9 条。先过滤后去重。这些数字不能证明实际获客效果。
- **[写入前预检](guide.md#plan)。** 核对只读连接、文件和标准输入的一致性、行号、过滤、分值和去重。数据库字节保持不变。两个进程并发确认同一份包含新记录的预检，只有一次成功，另一次返回 `plan_changed`。修改过滤行、顺序、任务或许可说明也会停止。
- **采购公告。** [合成 eForms](open-data.md)验证标题、发布字段、语言过滤、联系人排除、权限模式、XML 限制、重复提交与审核保留。没有读取线上公告。
- **宿主实测。** [单独的本机检查](host-tests.md)使用三个已安装的 CLI，不计入默认测试数。Cursor Agent 在临时用户目录发现四个工具。Claude Code 识别项目后等待审批。Codex 读取进程配置并完成 App Server 初始化，工具发现受阻。这次禁网检查中三者均未调用业务工具。
- **腾讯宿主。** [版本对照](agents.md#tencent)依据公开文档。空白用户目录下只运行本项目的三种参数预览，检查本地参数、禁写默认值、变量占位符拒绝和无配置副作用。未启动宿主、验证首次审批、观察加载状态或执行外部工具调用。真实验收需分别记录审批决定、服务启动、工具发现和合成查询结果。
- **免费范围与许可。** 在空白用户目录及无凭据环境里运行所有渠道的 `sources`，核对 CLI 和 MCP 返回的项目收费、平台限制与外部费用说明。校验 GPLv3 原文摘要，逐字节对照命令行和三语工作台的版权声明与许可全文，检查文件缺失、过大、空白、编码错误和软链接。参见[费用与权限](costs.md)。
- **逐页请求。** 9 条读取路径、17 页合成响应只在本机回环验证，另有 6 条事件路径。按域名、参数、分页字段、方法、内容类型、体积和权限拒绝越界。所有平台浏览器自动化维持关闭。未验证第三方网络与授权。
- **渠道契约。** 11 个平台共 15 项，线上连接 0。8 项默认审核样例输入 19 条，事件去重后 16 条，两个业务各选中 8 条。测过表单字段、回复方向、资源约束、分页、配额、冲突、800 多次字段变形、标准输入、MCP 子进程及渠道抽屉。WebKit 复核了桌面与窄屏样例。外部合成输入不会写入任务。[操作说明](channels.md)
- **浏览器输入。** [选文与授权演练](browser.md)在本机 WebKit 用合成数据复现，另有文本回放。手动输入、跨进程限速、并发预留、票据过期、跳转、限流提示、读取中撤销、审计回滚、备份失效、工作台停止和 MCP 子进程均已验证。可选右键扩展仅用 JavaScriptCore 测试合成事件，未安装或验证 Chrome。外部宿主和社交平台真实读取均为 0。
- **整库备份。** 验证 4 个任务、14 条记录与 4 次审核。从副本回读证据和历史。另存一条选文后，再次备份包含 15 条记录。覆盖并发占位、超时、无效外键、硬链接和非空目录，核实修改副本不会影响原库。
- **文档。** 核对三种语言的命令块、固定标识符、链接与样本。选取一致的命令参数，在新目录中以受限子进程复跑两套练习，检查回执、读写权限、回滚和 MCP 响应。测试不会将 Markdown 当成 shell 脚本。
- **界面语言与截图。** 同一条合成记录在中、英、韩界面都显示 80 分，切换后原文和 JSON 一致。测试跨语言审核、回执和不可信备注转义。用本机非持久 WebKit 离线查看三种语言 1260 × 840 的列表及部分窄屏、详情、选文和高级筛选页面。三张 README 图片只含应用生成的合成演示，没有地址栏。自动测试检查 PNG 结构、校验值和元数据，未做像素级自动比对。
- **网络与限制。** CLI 和工作进程拒绝联网。只在测试内替换禁用标记，结合本地 HTTP、模拟 DNS、模拟 TLS 和超时测试。未验证真实平台、外网 TLS、跨浏览器与真机交互、各宿主注册、第三方商业用途授权或转化率。

[首页](../README.md) · [操作手册](guide.md) · [安全与历史版本](../SECURITY.md#zh)

<a name="en"></a>
## English record

- [MCP](host-tests.en.md#observe) · On 2026-12-18 KST, Codex CLI `0.178.0` made 3 synthetic reads from the in-memory test server via `initialize` 2025-06-18 in an ephemeral model session.

- The [macOS isolation check](host-tests.en.md#isolation) used `--fixture-only` to check local Codex and Claude Code signatures and the corresponding synthetic launch previews. Each run passed 15 internal calls without launching a host.

- [Intake rehearsals](channels.en.md#rehearse) cover three form routes and four support routes for both GEO and logistics. All 14 in-memory runs check approval, export, withdrawal, erasure and replay. Eight other routes stop at contract validation.

- [Request and callback checks](channels.en.md#callbacks) cover nine reads and six event types with synthetic challenge, time-window, replay and payload conflict tests. No live callbacks are enabled.

- [Paired receipts](host-tests.en.md#pair) cover 15 local reads across five protocol versions. `host-check` detects mixed receipts, calls out of order, extra tools and timeouts.

- **[Title reader](title-bridge.en.md)**　Synthetic loopback pages and temporary journals cover navigation, rate limits, replay, failure classes and in-memory MCP. The separate public attempt is outside the passing tests.
- The separate [TED category search](ted-search.en.md) provides a request preview and synthetic demo. One live response failed local classification validation. Nothing was imported. The main program stays offline. The utility requires separate confirmation for a single public result.

- **Capacity and concurrency**　A separate synthetic batch of 500 is imported, replayed, approved, withdrawn and replayed again. Region filtering returns 207 items across pages of 50, 50, 50, 50 and 7. The desk checks the scoped source version and expiry again inside the write transaction. Two persistent local MCP sessions lose access to a withdrawn item. An untracked legacy source name collision returns `source_conflict`.

- **[Form intake and withdrawals](intake.en.md#desk)**　Separate 13-row fixture. GEO adds 4, with 1 duplicate and 8 filtered. Logistics adds 3, with 1 duplicate and 9 filtered. Withdrawing an approved reference excludes it from lists, evidence, MCP and future downloads. Tests cover concurrent writers, stale forms, replay, atomic rollback and loopback validation. System WebKit constructs a file in memory, uploads CSV, pastes TSV and submits the forms. The 138 layout checks include ad intake, queue and call sheet in three languages at 1260 / 390 / 320 pixels. The OS file picker was not exercised.
- **[Support tickets and revisions](support.en.md#demo)**　15 synthetic rows yield 10 tickets. GEO and logistics each select 3. Checks cover revision conflicts, invalidated approval, two confirmation gates, replay after withdrawal and stale download rejection. Two independent MCP processes read updates. System WebKit completed import, evidence inspection, approval, replacement and withdrawal. Another 72 checks cover 8 states, 3 languages and 3 widths. No live support system, platform or external host was connected for this workflow. The Korean desk accepted an in-memory CSV and a pasted JSON revision. A separate CLI reopened the store after shutdown and checked revision, pending status and export count.
- **Intent exceptions.** Saved rules retain their score. The logistics example scores 50 for a past request and 100 with a separate new request. Synthetic checks cover overlapping phrases, input limits, positive match lists and details in all three languages.
- **Consistency and damaged links**　A second connection changes status, replaces or withdraws between reads in a temporary WAL store. Each response is checked for consistent status, history, count and rows. Tests also inject mismatched references and inconsistent holds. Of 500 approvals, 250 are replaced and 250 withdrawn, leaving no approvals or additions on replay.
- **[Local diagnostics](host-tests.en.md#doctor)**　Only RUNE CLI and MCP processes run. Checks compare the five records and 80-point example, require review writes to fail and compare database bytes. Twelve host fragments are static previews. No external client started in this run.

- **[Native loopback forms](../tests/loopback.js)**　Nonpersistent system WebKit visits two local demo sessions and clicks import, replay, region filter, evidence, review, export preview and selection submission. HTTP tests check download bytes without writing the browser's download folder. Fixed same-origin form failures and idle preconnection stalls. `Origin: null` stays blocked. Test databases live in separate temporary directories and are cleaned up.
- **[Start empty](guide.en.md#guided)**　Real loopback submissions for both profiles in three languages follow the rendered links from preview and confirmation through replay, evidence and approval to JSON and CSV downloads. Checks include restart, counts, bad digests, cross-origin submissions, extra fields and HTTP 409 for stale previews. A separate nonpersistent system WebKit run checks 72 combinations of 8 screens, 3 languages and widths of 1260 / 390 / 320 pixels for layout, form fields and unobstructed buttons. No page network access, physical device or external browser automation.

Run the commands above from the project root. The suites use synthetic inputs, temporary databases and local loopback servers. Temporary workspaces are cleaned up after the tests. No account, API key, package installation, real customer data or public network is required.

- **Core and protocol.** Filters, deduplication, review rollback, time windows, author and post lookup, cursors, grants and errors. Tests include a real stdio subprocess, legacy initialization and modern metadata. An earlier selection bug allowed a source ID with a blank URL. The ingestion layer now rejects that case and has regression coverage.
- **Interface and storage.** Start both demos and exercise detail views, bulk review, input, replay and export over HTTP. Confirm that the specified state directory is not created by the demo. Other checks launch Demo.command from a different directory and cover persistent storage across processes and offline errors.
- **[Import to export](guide.en.md#export).** Preview, load and replay one task via CLI. Check 80-point evidence and approve via local MCP. Compare approved JSON across the desk, CLI and MCP and compare CSV bytes between desk and CLI. A second process revoked approval and the stale form returned 409. A separate 205-row case returned 203 approved records. Checks cover task isolation, exclusive writes, formula prefixes and overflow.
- **Data.** For the same 12 synthetic inputs, GEO adds 5, finds 1 duplicate and filters 6. Logistics adds 3, finds 0 duplicates and filters 9. Filtering comes first. These numbers cannot establish acquisition performance.
- **[Guarded import](guide.en.md#plan).** Check a read-only connection, file and stdin equivalence, row numbers, filters, points and duplicates. Database bytes stay unchanged. When two processes confirm a plan with new entries, one succeeds and the other returns `plan_changed`. Changing a filtered row, order, task or permission statement also stops the import.
- **Procurement.** [Synthetic eForms](open-data.en.md) cover title, publication fields, language selection, contact exclusion, rights modes, XML limits, deduplication and review retention. No live notice was read.
- **Installed hosts.** [Optional local checks](host-tests.en.md) used three CLIs and are excluded from the suite count. Cursor Agent discovered four tools in a temporary home. Claude Code detected the project and awaited approval. Codex loaded process overrides and initialized App Server, then discovery was blocked. Zero business tool calls in those isolated probes.
- **Tencent references.** The [version guide](agents.en.md#tencent) uses public sources. We ran only this project’s three previews with an empty home and checked arguments, read-only defaults, placeholder rejection and no config changes. No host launch, first approval, loading event or external tool call was tested. Future checks must record approval, launch, discovery and synthetic results separately.
- **Free access and licensing.** Run `sources` for every contract with a clean home and no credentials. Compare CLI and MCP policy, isolation and vendor costs. Verify the GPLv3 digest, compare the complete notices byte for byte in CLI and all three desk languages, and test missing, oversized, empty, invalid and symlinked files. See [costs and permissions](costs.en.md).
- **Request checks.** Nine reads and 17 synthetic response pages on loopback only, plus six event paths. Checks cover origin, parameters, pagination, method, type, size and permissions. All platform browser automation remains off. No vendor connection or grant was tested.
- **Channel contracts.** 15 contracts across 11 platforms, 0 live connections. Eight active contracts produce 19 entries, 16 after event deduplication and 8 matches per business. Checks cover form fields, message direction, resource binding, pagination, quotas, conflicts, over 800 input mutations, stdin, MCP subprocesses and the channel panel. Desktop and narrow samples were inspected in WebKit. Custom synthetic inputs never enter a task. [Walkthrough](channels.en.md)
- **Browser input.** [Manual selection and scoped reads](browser.en.md) used local WebKit and synthetic data. Text replay is separate. Checks cover manual input, shared rate limits, concurrent reservations, ticket expiry, redirects, throttling, revocation during a read, atomic audit, snapshot invalidation, desk stop and MCP subprocesses. Optional context menu tests used synthetic JavaScriptCore events only. No Chrome installation or validation. Zero reads from real social platforms or external agent hosts.
- **Snapshots.** Verify 4 tasks, 14 items and 4 review transitions, including evidence and history read back from the copy. A second snapshot includes 15 items after one extra selection. Test a competing file, timeout, bad foreign key, hard link and nonempty directory. Editing the copy leaves the original intact.
- **Documentation.** Compare code blocks, literal identifiers, links and fixtures across three languages. Replay the shared command arguments for both walkthroughs in clean directories using constrained subprocesses. Verify receipts, read and write grants, rollback and MCP replies. The tests never run Markdown as shell code.
- **Languages and screenshots.** A synthetic record scores 80 across Chinese, English and Korean views. Original text and exported JSON stay the same. Tests cover cross-language reviews, receipts and escaping untrusted notes. We inspected all three 1260 × 840 lists and selected narrow, evidence, selection and filter views using local nonpersistent WebKit. The README screenshots show only the app’s synthetic demo and exclude browser chrome. Tests check PNG structure, checksums and metadata. There is no automated pixel comparison.
- **Network and limitations.** Both CLI and worker reject online access. Only tests override the disabled flag, using local HTTP responses, simulated DNS and TLS, and timeout checks. Live platforms, public TLS, cross-browser and physical device interaction, real host registration, third-party commercial permissions and conversion rates remain unverified.

[README](../README.en.md) · [Operator guide](guide.en.md) · [Security and older builds](../SECURITY.md#en)

<a name="ko"></a>
## 한국어 검증 기록

- [MCP](host-tests.ko.md#observe) · 2026-12-18 KST에 Codex CLI `0.178.0`가 임시 모델 세션에서 `initialize` 2025-06-18로 메모리 시험 서버의 가상 자료를 3회 조회했습니다.

- [macOS 격리 사전 검사](host-tests.ko.md#isolation)에서 `--fixture-only`로 로컬 Codex와 Claude Code의 서명과 합성 테스트용 설정 미리보기를 확인했습니다. 두 검사에서 각각 내부 호출 15건이 통과했고 호스트는 실행하지 않았습니다.

- [수신 실습](channels.ko.md#rehearse)에서 양식 3개와 상담 4개 경로에 GEO와 물류를 각각 적용했습니다. 메모리 실습 14건 모두 승인, 내보내기, 철회, 삭제, 재전송을 검사했습니다. 나머지 8개는 계약만 확인합니다.

- [요청 범위와 콜백 검사](channels.ko.md#callbacks)에서 읽기 9개와 이벤트 6개를 확인했습니다. 가상 주소 검증, 시간 범위, 재전송, 본문 충돌 테스트를 추가했습니다. 실제 콜백은 연결하지 않았습니다.

- [호출 기록 대조](host-tests.ko.md#pair)로 프로토콜 5개 버전에서 로컬 읽기 15건을 확인했습니다. `host-check`는 기록 혼합, 순서 오류, 추가 도구, 시간 초과를 감지합니다.

- **[제목 확인](title-bridge.ko.md)**　루프백 가상 페이지와 임시 로그로 탐색 제한, 속도 제한, 재실행, 오류 분류 및 메모리 MCP를 확인합니다. 별도 공개 조회는 통과 수에 포함하지 않습니다.
- 별도의 [TED 분류 검색](ted-search.ko.md)에서 요청 미리보기와 가상 실습을 제공합니다. 실제 응답 한 건이 로컬 분류 검사에서 중단되어 가져오지 않았습니다. 기본 프로그램은 오프라인이며 별도 확인 후 공개 결과 한 건만 요청할 수 있습니다.

- **용량과 동시성**　별도 가상 자료 500건을 가져와 재입력, 승인, 철회, 재입력했습니다. 지역 필터의 207건은 50, 50, 50, 50, 7건으로 나뉩니다. 쓰기 트랜잭션 안에서 출처별 버전과 만료 시간을 다시 확인합니다. 열린 로컬 MCP 세션 두 개 모두 철회 후 해당 항목을 다시 읽을 수 없었습니다. 예전 미연결 출처와 이름이 같으면 `source_conflict`가 발생합니다.

- **[양식과 철회](intake.ko.md#desk)**　별도 가상 양식 13행을 사용했습니다. GEO는 추가 4건, 중복 1건, 제외 8건이고 물류는 추가 3건, 중복 1건, 제외 9건입니다. 승인 후 번호를 철회하면 목록, 근거, MCP와 이후 다운로드에서 제외됩니다. 동시 쓰기, 만료된 양식, 재전송, 전체 롤백과 루프백 입력 검사를 확인했습니다. 시스템 WebKit에서 메모리 파일로 CSV 업로드, TSV 붙여넣기와 제출을 수행했습니다. 레이아웃 검사 138건에는 세 언어와 1260 / 390 / 320픽셀 너비에서 확인한 광고 가져오기, 검토 목록, 전화 목록이 포함됩니다. 운영체제 파일 선택 창은 사용하지 않았습니다.
- **[고객 문의 티켓과 수정](support.ko.md#demo)**　가상 자료 15행이 티켓 10건이 되며 GEO와 물류에서 각각 3건을 선택합니다. 버전 충돌, 승인 무효화, 별도 확인 두 종류, 철회 후 재입력과 이전 다운로드 차단을 확인했습니다. 독립된 MCP 프로세스 두 개에서 변경 사항을 조회했습니다. 시스템 WebKit에서 가져오기, 근거 확인, 승인, 교체와 철회를 완료했습니다. 상태 8개, 언어 3개와 너비 3개로 72개 조합을 추가 검사했습니다. 이 흐름에서는 실제 상담 시스템, 플랫폼이나 외부 호스트에 연결하지 않았습니다. 한국어 화면에서 메모리 CSV를 업로드하고 JSON 수정본을 붙여넣었습니다. 서비스 종료 후 CLI로 DB를 다시 열어 버전, 대기 상태와 내보내기 건수를 확인했습니다.
- **의도 예외.** 기존 규칙의 점수를 유지하고 물류 예시에서 과거 신청 설명은 50점, 별도의 새 요청이 있으면 100점임을 확인했습니다. 가상 자료로 겹치는 표현, 입력 한도, 긍정 일치 목록과 세 언어의 상세 정보를 점검했습니다.
- **일관성과 연결 손상 검사**　임시 WAL DB에서 두 읽기 사이에 다른 연결로 승인 상태 변경, 교체 또는 철회를 수행하고 한 응답의 상태, 이력, 개수와 목록을 확인했습니다. 번호 연결과 차단 상태 불일치도 시험했습니다. 승인 500건 중 250건을 교체하고 250건을 철회한 뒤 승인 0건, 재입력 추가 0건을 확인했습니다.
- **[로컬 진단](host-tests.ko.md#doctor)**　RUNE의 CLI와 MCP 프로세스만 시작해 5건의 자료와 80점 예시, 검토 쓰기 거절과 DB 바이트 일치를 확인했습니다. 호스트 12개의 설정 예시는 정적으로 검사했습니다. 이번 검사에서 외부 클라이언트를 실행하지 않았습니다.

- **[로컬 브라우저 실습](../tests/loopback.js)**　시스템 WebKit 비영구 세션에서 로컬 데모 두 개를 열고 가져오기, 재입력, 지역 필터, 근거, 검토, 내보내기 미리보기와 선택문 제출을 클릭했습니다. HTTP 테스트에서 다운로드 바이트를 확인했고 브라우저 다운로드 폴더에는 저장하지 않았습니다. 동일 출처 양식의 403 오류와 유휴 연결 지연을 고쳤고 `Origin: null`은 계속 차단합니다. 테스트 데이터베이스는 별도 임시 디렉터리에 만들고 종료 시 정리합니다.
- **[빈 목록에서 시작](guide.ko.md#guided)**　두 업종과 세 언어에서 로컬 HTTP 양식을 실제로 제출했습니다. 미리보기, 확인, 재입력, 근거, 승인, JSON과 CSV 다운로드 순으로 화면의 링크를 따라갔습니다. 재시작, 건수, 잘못된 해시, 다른 출처 요청, 추가 필드와 이전 미리보기의 HTTP 409를 확인했습니다. 시스템 WebKit의 비영구 세션에서도 화면 8개와 언어 3개, 너비 1260 / 390 / 320픽셀의 조합 72개를 검사해 배치와 양식, 버튼 가림 여부를 확인했습니다. 네트워크를 사용하지 않았으며 실제 모바일 기기와 외부 브라우저 자동화는 검증하지 않았습니다.

프로젝트 최상위 디렉터리에서 위 명령을 순서대로 실행합니다. 가상 입력, 임시 데이터베이스와 로컬 루프백 서버를 사용하며 테스트가 끝나면 임시 디렉터리를 정리합니다. 계정, API 키, 패키지 설치, 실제 고객 자료나 외부 인터넷 연결은 필요하지 않습니다.

- **핵심 기능과 프로토콜.** 필터, 중복 처리, 검토 롤백, 시간 구간, 작성자와 게시물, 커서, 권한, 오류를 확인합니다. 실제 stdio 하위 프로세스와 기존 초기화 방식, 새 메타데이터 처리를 검사합니다. 초기에는 출처 번호만 있으면 URL이 빈 선택문도 저장됐으나 현재는 입력 단계에서 거부하며 회귀 테스트에 포함했습니다.
- **화면과 저장.** GEO와 물류 데모를 각각 실행해 HTTP로 상세 내용, 일괄 검토, 가져오기, 중복, 내보내기를 검사합니다. 데모가 지정된 저장 디렉터리를 만들지 않는지 확인합니다. 다른 디렉터리에서 Demo.command 실행, 프로세스 간 데이터 유지와 오프라인 오류도 확인합니다.
- **[저장 전 확인](guide.ko.md#plan).** 읽기 전용 연결, 파일과 표준 입력의 일치 여부, 행 번호, 필터, 점수와 중복을 검사합니다. 데이터베이스 바이트는 바뀌지 않습니다. 두 프로세스가 새 항목이 있는 같은 결과로 저장을 요청하면 한 쪽만 성공하고 다른 쪽은 `plan_changed`를 반환합니다. 제외된 행, 순서, 작업, 허가 설명을 바꿔도 중단됩니다.
- **[입력부터 내보내기까지](guide.ko.md#export).** CLI에서 같은 작업을 미리 검사하고 가져온 뒤 다시 입력합니다. 로컬 MCP에서 80점의 근거를 확인하고 승인합니다. 작업 화면, CLI, MCP의 승인 JSON이 일치합니다. 작업 화면과 CLI의 CSV는 바이트가 같습니다. 다른 프로세스에서 승인을 철회한 후 이전 양식은 409를 반환했습니다. 별도 시험에서는 205건 중 승인 203건만 내보냈습니다. 작업 격리, 덮어쓰기 방지, 수식 접두어와 한도 초과도 검사했습니다.
- **데이터.** 가상 입력 12건 중 GEO는 신규 5건, 중복 1건, 제외 6건입니다. 물류는 신규 3건, 중복 0건, 제외 9건입니다. 필터를 먼저 적용합니다. 이 결과만으로 실제 고객 확보 성과를 판단할 수 없습니다.
- **조달 공고.** [가상 eForms](open-data.ko.md)로 제목, 발행 정보, 언어 선택, 연락처 제외, 허가 모드, XML 제한, 중복 제거 및 검토 상태 유지를 확인했습니다. 실제 공고는 읽지 않았습니다.
- **설치된 호스트.** [선택적 로컬 검사](host-tests.ko.md)는 기존 CLI 3개를 사용하며 기본 테스트 수에서 제외됩니다. Cursor Agent는 임시 홈에서 도구 4개를 발견했고 Claude Code는 프로젝트 확인 후 승인 대기 단계에서 중지했습니다. Codex는 임시 설정과 App Server 초기화를 확인했으나 도구 검색에 실패했습니다. 이 격리 검사에서 업무 도구 호출은 0회였습니다.
- **텐센트 호스트 참고 자료.** [버전 안내](agents.ko.md#tencent)는 공개 문서를 근거로 합니다. 빈 홈 디렉터리에서 프로젝트의 미리보기 세 가지로 인자, 읽기 전용 기본값, 변수 치환 문자열 거부, 설정 변경 없음을 확인했습니다. 실제 호스트 실행, 최초 승인, 로딩 상태, 외부 도구 호출은 시험하지 않았습니다. 추후 승인 결정, 실행, 도구 검색, 가상 조회 결과를 각각 기록합니다.
- **무료 이용 및 라이선스.** 빈 홈 디렉터리와 인증 정보가 없는 환경에서 모든 채널의 `sources`를 실행하고 CLI 및 MCP의 요금 정책, 격리, 외부 비용 안내를 대조합니다. GPLv3 원문의 해시와 CLI 및 세 언어 화면의 전체 고지를 바이트 단위로 비교합니다. 파일 누락, 용량 초과, 빈 내용, 인코딩 오류, 심볼릭 링크도 검사합니다. [비용과 권한](costs.ko.md)을 참고하세요.
- **페이지별 요청.** 조회 9개와 가상 응답 17페이지를 루프백으로만 확인했으며 이벤트 6개도 검사했습니다. 호스트, 인자, 페이지 정보, 메서드, 형식, 크기, 권한을 확인합니다. 모든 플랫폼 브라우저 자동화가 꺼져 있고 실제 연결과 허가는 검증하지 않았습니다.
- **채널 규격.** 플랫폼 11개, 연동 규격 15개, 실제 연결 0개입니다. 데모에서 활성화한 8개 규격의 19건 중 중복 제거 후 16건, 업종별 일치 항목은 8건입니다. 양식, 방향, 리소스 연결, 페이지, 할당량, 충돌, 800회 이상의 입력 변형, 표준 입력, MCP 하위 프로세스와 채널 화면을 검사했습니다. WebKit에서 일반 화면과 좁은 화면을 확인했습니다. 직접 만든 가상 입력은 작업에 저장되지 않습니다. [실습](channels.ko.md)
- **브라우저 입력.** [직접 선택과 허가된 읽기](browser.ko.md)를 로컬 WebKit과 가상 데이터로 검증하고 별도로 텍스트 재생을 확인했습니다. 직접 입력, 프로세스 간 속도 제한, 동시 예약, 티켓 만료, 리디렉션, 요청 제한, 읽기 중 취소, 감사 기록 롤백, 복사본 권한 중지, 화면 중지, MCP 하위 프로세스를 확인했습니다. 선택 메뉴 확장은 JavaScriptCore에서 가상 이벤트로만 시험했습니다. Chrome 설치 및 실사용 검증은 하지 않았습니다. 실제 소셜 플랫폼 및 외부 호스트에서 읽은 횟수는 0회입니다.
- **전체 백업.** 작업 4개, 기록 14건, 상태 변경 4회를 확인하고 복사본에서 원문과 이력을 다시 읽습니다. 선택한 글을 추가한 뒤 다시 백업하면 15건이 됩니다. 동시 파일 생성, 시간 초과, 잘못된 외래 키, 하드 링크와 비어 있지 않은 디렉터리를 검사하고 복사본 수정이 원본에 영향을 주지 않는지 확인합니다.
- **문서.** 세 언어의 코드 블록, 기술 식별자, 링크, 예시 자료를 대조합니다. 새 디렉터리에서 제한된 하위 프로세스로 두 실습의 공통 명령 인자를 재현하여 처리 결과, 읽기와 쓰기 권한, 롤백, MCP 응답을 확인합니다. Markdown을 셸 코드로 실행하지 않습니다.
- **언어와 화면.** 중국어, 영어, 한국어 화면에서 같은 예문의 점수는 모두 80점입니다. 원문과 내보낸 JSON도 동일합니다. 언어 전환 후의 검토, 처리 결과, 신뢰할 수 없는 메모의 이스케이프를 확인합니다. 로컬 WebKit의 비영구 세션에서 세 언어의 1260 × 840 목록과 일부 작은 화면, 근거, 선택문, 상세 필터 화면을 살펴봤습니다. README 화면은 앱의 가상 예시만 담고 주소 표시줄은 포함하지 않습니다. 자동 테스트로 PNG 구조, 체크섬, 메타데이터를 검사하며 픽셀 자동 비교는 하지 않습니다.
- **네트워크와 한계.** CLI와 하위 프로세스 모두 온라인 접근을 거부합니다. 테스트에서만 비활성 설정을 임시로 바꾸고 로컬 HTTP 응답, 모의 DNS와 TLS, 시간 초과를 확인합니다. 실제 플랫폼, 외부 TLS, 다른 브라우저 및 실기기에서의 조작, 실제 호스트 등록, 외부 플랫폼 상업적 이용 허가, 전환율은 미검증 상태입니다.

[README](../README.ko.md) · [사용 설명서](guide.ko.md) · [보안 및 이전 버전](../SECURITY.md#ko)
