[简体中文](#zh) · [English](#en) · [한국어](#ko)

<a name="zh"></a>
# RUNE 版本记录

## 0.2.0-dev.20261228 · 未发布

- 企业获客可拖入 XLSX、CSV 或 TSV。确认前核对非个人字段、来源行、重复和冲突。跨来源按校验过的统一社会信用代码识别档案。企业审核和导出有明确的范围。
- 每个任务可维护一份目标画像。确认前可预览影响和评分明细。企业匹配分与购买意向分分别展示。
- 新增 Windows 工作台和演示启动文件、私有目录访问检查、表格占用提示和 PowerShell 授权示例。安装提示和授权命令直接使用文件路径。Windows 不支持账号连接和 TED 实时检索。
- 修正 Windows 电话表路径和脚本误开浏览器的问题。启动文件会继续查找可用的 Python，缺文件时提示完整解压。私有目录被重定向时停止。电话表显示完整下载路径，运行中可读取锁文件。修复旧版 SQLite 在启动时无法恢复中断事务的问题。
- 导回电话表时能看懂“已经签了”“没人接电话”等说法。备注和状态里多检查几种联系方式，旧备注保持原样。
- 同一份电话表能接着填。看不懂的说法可以成组选，日期填错也能记下成交。即使保留工作台原值，也会处理客户拒绝。请从原表重新生成一次电话表。
- 双击打开真实工作台，不用重启就能换广告账号。多份表可逐一核对。把电话表里的跟进结果、备注和下次联系日期导回来，遇到冲突自己选。今天该联系谁、哪个账号有成交，打开工作台就能查。
- 每天可重导最多 5000 行的广告表。先看留言、备注和联系方式有哪些变化，再决定是否更新。原来的审核和跟进都保留。生成电话表时会再查拒绝记录，同一客户在别的广告账号拒绝过也会跳过。
- 客户留言、备注和标签都会检查。用 `list sales --possible-refusal` 筛出可能拒绝的线索，联系前在工作台详情核对原文。只有人能确认或纠正，原话不变就保留判断。未确认的疑似拒绝默认不写电话。详情页通过会确认并未拒绝，批量通过不会。
- 整页确认从标题开始，列表上下都能操作。来源汇总用“查看”提交。补充跨境目的地，区分客户询价和提问式推销。
- 每组可另加 100 个自定义词。提问和转述广告更少被当作推销。整页确认显示留言摘要。来源汇总可选日期，按已审数量计算通过率。
- 补充物流、AI 搜索和本地服务的常见说法。可预览整页审核、撤销上次操作或在详情里连续审核。按账号和计划比较当前结果，样本少时有提示。本人可预览并删除任务，丢失拒绝和撤回限制需另行确认。
- 把广告后台下载的 XLSX、CSV 或 TSV 拖进工作台即可预览。自己的广告按意向排队，没有留言也能审，命中排除词的留在待确认。没有线索编号时用本机密钥生成假名编号。
- 审完再选一次原表，就能得到一份带电话和审核结果的新表。仅由本人操作，默认只写已通过的行。通过审核不代表获准联系。
- 备注和计划名可以搜索。缺少身份或时间的行会单独列出，无法登记拒绝或撤回时整批停止。电话表可以只选待联系的人，改过标签也会写出，联系方式变化和当天表里缺少的已通过编号会提醒核对。

- 自定义行业跳过与业务词冲突的通用词，工作台保留输入并显示逐条试算。已有任务可用 `rescore` 预览单个词的增删。
- 插件和工作台可用虚构留言试算行业词，再确认建空任务。可复制词表，或通过 `rescore --from-task` 预览后更新。
- 混合状态的批量审核需要选择两项。行业提示识别中英韩常用名，缺少选项时给出命令，CSV 引号错误标出起始行。

- 按原始编号跨列表查找，审核栏跟随当前页的状态。通过后能记跟进结果，批量改状态会保留每条备注。可按通过顺序只导出新通过的线索，丢失的批次可重新下载。
- 运行 `leads sales` 打开广告线索表工作台。超过 500 行会说明实际行数和拆分方式。
- 旧任务可以用 `rescore` 预览行业词表和分数变化，再自行确认。审核决定、初判、跟进和原始证据都会保留。
- `list_items` 标明留言和上下文是否完整，短留言可以直接初判。页面过大时按返回的游标继续读取。

- 改进中英韩询价、外包需求和同行推销的排序与解释。可用 `assess` 记录未经核实的 AI 初判，支持筛选和综合排序。审核与导出仍独立。
- 新增[广告线索表](docs/intake.md#leads)的 CLI 与工作台预览。显式选择 `--lead-sheet`，识别编码与表头、忽略身份列、替换常见联系方式、核对时区和许可，按原始编号撤回。严格流程增加微信和 QQ 提醒，初判理由拒绝这些账号。未用真实平台导出验证。
- 修正许可列漏认，疑似许可列须明确选择。工作台改用三语下拉框，预览标出空行、无留言与省略时间的记录。保留预算与编号并扩充社交账号识别。
- 遇到退订等反向列会停下，忽略列含明确拒绝用语时须确认用途，另列是非列供复核。补充社交账号识别并保留标明的合同、SKU 和型号。

- [插件](docs/agents.md#plugins)支持 Claude Code、Codex 和 Antigravity 本地安装。新增独立用户数据目录、终端授权与撤回。补充模式错误提示和首尔座机检查，普通导入仍只警告。

- CLI 和 MCP 改用带日期的开发版本号。工具清单补充行为提示、枚举和数值范围。新增 Linux 和 macOS 全量 CI，日志列出跳过数，此前 ubuntu-24.04 的 Python 3.9、3.13 及 macos-15 的 3.13 均通过，Linux 跳过部分 macOS 原生检查。

- [MCP](docs/host-tests.md#observe) · 2026-12-18 KST，Codex CLI `0.178.0` 在临时模型会话中通过 `initialize` 2025-06-18 对内存测试服务完成 3 次合成读取。

- [macOS 隔离预检](docs/host-tests.md#isolation)用 `--fixture-only` 核对本机 Codex 和 Claude Code 的签名与对应的合成配置片段。两次各通过 15 次项目内调用，均未启动宿主。

- [入站演练](docs/channels.md#rehearse)用 3 条表单路径和 4 条客服路径分别跑 GEO 和物流。14 组内存演练均验证审批、导出、撤回、清除和重放。其余 8 条只检查契约。

- [请求范围与回调检查](docs/channels.md#callbacks)核对 9 条读取和 6 类事件，增加合成地址校验、时间窗口、重放与正文冲突测试。未开通线上回调。

- [调用回执核对](docs/host-tests.md#pair)覆盖 5 个协议版本的 15 次本机读取。`host-check` 检测混用回执、调用乱序、额外工具和超时。

- 新增仅存于进程内的 `mcp TASK --ephemeral geo`。 **[受限公开标题核对](docs/title-bridge.md)**　可选的 macOS 工具。一次匿名实测返回 `access_denied`，0 条导入。只有回环合成样本成功。
- [TED 公告分类检索](docs/ted-search.md)提供独立请求预览与合成演示。一次线上响应在本地分类校验处停止，未导入。默认主程序不联网，独立工具仅在另行确认后请求一个公开结果。

- [Instagram 自有评论](docs/connect-instagram.md)与 [YouTube 公开视频连接检查](docs/connect-youtube.md)是独立终端命令，均已实现、待实测。仅在本人确认后读取。凭据不得交给模型。

- 增加本地操作者审计、按任务设置保留期限、预览和确认删除，以及防重放记录。详见[生命周期](docs/lifecycle.md)。

- 新增[客服工单导入](docs/support.md)，`intake-demo --kind support` 可演练客户多轮询问、修订后重审、幂等重放和撤回。只处理本地资料，未新增平台连接。
- 详情、历史和列表在单次读取中保持一致，撤回时核验编号关联。物流新增明确的中文询价表达，已建任务的规则不变。
- 可选的 `intent_ignore` 支持逐处忽略需求词，保留同句中的新询问，详情说明例外短语。
- 新增[三语表单工作台](docs/intake.md#desk)和 `intake-demo`。支持文件与粘贴、逐编号核对、预览取消和过期。旧版无法执行撤回限制，请勿降级打开含表单的库。

- 支持自有表单的 CSV、TSV、JSON 映射，预览后确认，拒绝与撤回按来源和编号生效。

- 新增本机 `doctor`，对照 CLI 与两种 MCP 协议并检查默认只读权限。新协议回应补齐 `resultType`。

## 0.1.0 · 2026-12-17

首个公开源码版本，采用 [GPL-3.0-only](LICENSE)。在本机运行，不要求账户、API key 或外部服务。

- 从 CSV、JSON、授权选文和本地订阅文件导入，支持 GEO、物流和自定义地区及行业规则。
- 按任务去重并保留变更版本，查看原文、上下文、匹配词、评分依据和历次审核。
- 提供三语工作台、CLI、MCP stdio、引导演示和审核通过记录的 JSON / CSV 导出。
- 随附 11 个渠道的 15 项离线契约、合成演练、权限与错误测试。线上连接数为 0，无自动联系或后台采集。

[快速开始](docs/guide.md#guided) · [验收记录](docs/acceptance.md#zh) · [限制](docs/coverage.md)

<a name="en"></a>
# RUNE changelog

## 0.2.0-dev.20261228 · Unreleased

- Company prospecting accepts XLSX, CSV or TSV. Preview permitted company fields, source rows, duplicates and conflicts. Validated credit codes identify dossiers across sources. Company review and exports have a dedicated scope.
- Save one target profile per task after previewing impact and match explanations. Company fit and purchase intent are displayed separately.
- Added Windows desk and demo launchers, private storage checks, locked sheet messages and PowerShell grant examples. Setup prompts and grant commands now use file paths directly. Account connections and live TED searches remain disabled there.
- Fixed Windows call sheet paths and unintended browser launches from scripts. Launchers look for the next usable Python and prompt for full extraction if files are missing. Redirected private folders stop startup. Call sheets show the full Downloads path. The active lock file stays readable. Older SQLite versions can recover interrupted transactions at startup.
- Call sheets recognize more conversational outcomes. New notes and unfamiliar statuses get additional contact checks. Existing notes stay unchanged.
- Reuse the same call sheet. Choose an outcome for each unfamiliar phrase and keep a sale even when the date is invalid. Refusals still apply when keeping desk values. Regenerate older sheets once.
- Double-click to resume the desk, switch ad accounts and review multiple files in sequence. Bring back outcomes, notes and dates from a call sheet, choose how to handle conflicts and see who is due and which accounts won business.
- Reimport up to 5000 ad leads daily. Review message, note and contact changes before updating. Reviews and follow-up remain. Call sheets recheck refusals across linked advertising accounts.
- Messages, notes and tags are checked. Use `list sales --possible-refusal` and verify flagged wording in the desk before contact. Only a person can confirm or correct it. The decision holds for the same wording. Unconfirmed possible refusals are omitted from call sheets by default. Approval in details confirms no refusal. Bulk approval leaves warnings open.
- Page confirmation opens at the heading with controls at both ends. Choose View for the source summary. More destinations are recognized and sales pitches phrased as questions are distinguished from buyer inquiries.
- Add up to 100 custom terms per group. Questions and quoted ads are less likely to count as pitches. Page confirmations show excerpts. Pick dates in the summary and compare approval among reviewed leads.
- Recognize more shipping, AI discovery and local service phrases. Preview page reviews, undo the last review or advance from details. Compare current outcomes by account and campaign with small sample warnings. Operators can preview task removal and must separately accept loss of refusal and withdrawal holds.
- Drop XLSX, CSV or TSV into the desk. Own ads are ranked by intent. Empty messages remain reviewable and exclusions go to unmatched. A local key supplies pseudonymous IDs where needed.
- Select the original again to make a private workbook with phone numbers and reviews. Operator only, approved rows by default. Approval grants no contact permission.
- Search staff notes or campaigns and create a call sheet for leads still waiting. Changed contacts and missing approvals are flagged. Incomplete rows are listed separately. Unidentifiable refusals or withdrawals stop the import.

- Custom profiles skip defaults that conflict with topics. The desk retains drafts and shows sample text. Preview individual term edits with `rescore`.
- Try industry terms with synthetic messages in the plugin or desk, then confirm an empty task. Copy terms or preview an update with `rescore --from-task`.
- Mixed review pages require both choices. Industry prompts accept common names in three languages. Missing options show a command and CSV quoting errors show the starting line.

- Find original IDs across queues. Review controls reflect the displayed states. Record outcomes after approval and keep individual notes during bulk edits. Export new approvals in order and download a batch again if needed.
- Open the ad lead sheet desk with `leads sales`. Imports over 500 rows show the actual count and how to split the input.
- Use `rescore` to preview profile and score changes before confirming. Decisions, assessments, outcomes and original evidence are preserved.
- `list_items` marks complete messages and context so agents can assess short inquiries directly. Continue a shortened page with the returned cursor.

- Improves multilingual ranking and explanations for quotes, outsourcing and sales pitches. Use `assess` for unverified AI suggestions, filters and priority order. Review and export remain independent.
- Adds [lead sheets](docs/intake.en.md#leads) to the CLI and desk. Opt in with `--lead-sheet` for encoding and header detection, identity column removal, contact redaction, time and permission checks and exact-ID withdrawals. Strict imports warn about WeChat and QQ. Assessment reasons reject those handles. No real platform export verified.
- Now requires a decision on possible consent columns. The desk offers translated menus and reports blank rows, missing messages and omitted times. Improved handling of budgets, IDs and social handles.
- Blocks opt-out questions, asks about explicit refusals in discarded columns and lists ignored yes/no fields for review. More social handles are detected while labelled contract, SKU and model numbers are preserved.

- [Plugins](docs/agents.en.md#plugins) support local installation in Claude Code, Codex and Antigravity. Added per-user storage, terminal grants and revocation, mode hints and Seoul landline checks. Ordinary imports still only warn.

- The CLI and MCP now report a dated development version. Tool lists include hints, enums and numeric bounds. Full Linux and macOS CI reports skips. Earlier CI passed on ubuntu-24.04 with Python 3.9 and 3.13 and on macos-15 with 3.13. Linux skips some macOS native checks.

- [MCP](docs/host-tests.en.md#observe) · On 2026-12-18 KST, Codex CLI `0.178.0` made 3 synthetic reads from the in-memory test server via `initialize` 2025-06-18 in an ephemeral model session.

- The [macOS isolation check](docs/host-tests.en.md#isolation) used `--fixture-only` to check local Codex and Claude Code signatures and the corresponding synthetic launch previews. Each run passed 15 internal calls without launching a host.

- [Intake rehearsals](docs/channels.en.md#rehearse) cover three form routes and four support routes for both GEO and logistics. All 14 in-memory runs check approval, export, withdrawal, erasure and replay. Eight other routes stop at contract validation.

- [Request and callback checks](docs/channels.en.md#callbacks) cover nine reads and six event types with synthetic challenge, time-window, replay and payload conflict tests. No live callbacks are enabled.

- [Paired receipts](docs/host-tests.en.md#pair) cover 15 local reads across five protocol versions. `host-check` detects mixed receipts, calls out of order, extra tools and timeouts.

- Added process-local `mcp TASK --ephemeral geo`. **[Restricted public title check](docs/title-bridge.en.md)**　Optional macOS utility. One anonymous attempt returned `access_denied` with zero imports. Only synthetic loopback cases succeeded.
- The separate [TED category search](docs/ted-search.en.md) provides a request preview and synthetic demo. One live response failed local classification validation. Nothing was imported. The main program stays offline. The utility requires separate confirmation for a single public result.

- [Owned Instagram comments](docs/connect-instagram.en.md) and the [YouTube public video check](docs/connect-youtube.en.md) are standalone terminal commands awaiting live verification. Only the operator can confirm a read. Keep credentials away from models.

- Added local operator receipts, task retention periods, confirmed erasure previews and replay protection. See [data lifecycle](docs/lifecycle.en.md).

- Added [support ticket intake](docs/support.en.md). Use `intake-demo --kind support` for customer turns, fresh review after changes, idempotent replay and withdrawals. Local inputs only. No new platform connections.
- Kept each read consistent across details, history and lists. Check reference links on withdrawal. New logistics tasks recognize additional Chinese quote requests. Saved rules stay unchanged.
- Optional `intent_ignore` handles each occurrence separately. New questions still count in the same sentence. Details show the exception phrases.
- Added the [three-language forms desk](docs/intake.en.md#desk) and `intake-demo`. Choose a file or paste, inspect affected references, cancel or let a preview expire. Older versions cannot enforce holds. Do not downgrade a store with form data.

- Added CSV, TSV and JSON form mappings with preview, explicit confirmation and source-scoped refusals and withdrawals.

- Added a local `doctor` check comparing CLI and two MCP paths, including read-only enforcement. Modern responses now include `resultType`.

## 0.1.0 · 2026-12-17

First public source release under [GPL-3.0-only](LICENSE). Run locally without accounts, API keys or external services.

- Import CSV, JSON, permitted selections and local feeds. Use GEO, logistics or custom industry and region rules.
- Deduplicate per task, retain revisions and inspect evidence, context, matched terms, score components and review history.
- Use the three-language desk, CLI, MCP over stdio, guided demo and approved JSON / CSV exports.
- Try 15 offline contracts across 11 channels with synthetic exercises, permission checks and error cases. There are 0 live connections, no outreach and no background collection.

[Quick start](docs/guide.en.md#guided) · [Verification](docs/acceptance.md#en) · [Limitations](docs/coverage.en.md)

<a name="ko"></a>
# RUNE 변경 기록

## 0.2.0-dev.20261228 · 미배포

- 기업 발굴에서 XLSX, CSV 또는 TSV를 가져옵니다. 허용된 기업 필드, 출처 행, 중복과 충돌을 미리 확인합니다. 검증한 코드를 사용해 출처 간 기업 기록을 식별합니다. 기업 검토와 내보내기의 범위를 분리했습니다.
- 영향과 점수 이유를 확인한 후 작업별 목표 프로필을 저장합니다. 기업 적합도와 구매 의향 점수는 별도로 표시합니다.
- Windows 작업대와 연습용 실행 파일, 개인 폴더 접근 검사, 파일 잠금 안내와 PowerShell 권한 예시를 추가했습니다. 설치 안내와 권한 명령은 파일 경로를 직접 사용합니다. Windows에서는 계정 연결과 TED 실시간 검색을 지원하지 않습니다.
- Windows 전화 목록 경로와 스크립트에서 브라우저가 열리는 문제를 수정했습니다. 실행 파일은 다음 Python 후보를 찾고 파일이 없으면 전체 압축 해제를 안내합니다. 개인 폴더 리디렉션이 감지되면 중단합니다. 전화 목록에는 전체 다운로드 경로가 표시되고 실행 중에도 잠금 파일을 읽을 수 있습니다. 구형 SQLite의 시작 시 트랜잭션 복구 오류를 수정했습니다.
- 전화 목록을 가져올 때 더 많은 일상 표현을 인식합니다. 새 메모와 알 수 없는 상태에서 연락처를 더 꼼꼼히 검사하며 기존 메모는 그대로 유지합니다.
- 같은 전화 목록을 계속 사용하세요. 모르는 문구별로 상태를 고르고 날짜가 틀려도 계약을 기록합니다. 작업대 값을 유지해도 거부는 반영됩니다. 이전 파일은 한 번 다시 만드세요.
- 더블 클릭으로 작업대를 다시 열고 광고 계정을 바꾸며 여러 파일을 차례로 확인하세요. 전화 목록에서 결과, 메모, 날짜를 가져오고 충돌은 직접 선택합니다. 오늘 연락할 고객과 계정별 계약 현황을 볼 수 있습니다.
- 매일 광고 표를 최대 5000행까지 다시 가져옵니다. 메시지, 메모, 연락처 변경을 확인한 뒤 업데이트하세요. 검토와 후속 기록은 유지됩니다. 전화 목록을 만들 때 다른 광고 계정의 동일 고객 거부도 확인합니다.
- 문의·메모·태그를 확인합니다. `list sales --possible-refusal`로 거부 의심 건을 찾아 연락 전 작업대 상세에서 원문을 확인하세요. 사람만 판단을 확정하거나 수정할 수 있고 같은 문구에는 결정이 유지됩니다. 미확인 거부 의심 건은 기본적으로 전화 목록에서 빠집니다. 상세 승인은 거부 아님을 확정하지만 일괄 승인은 경고를 유지합니다.
- 페이지 확인 화면이 제목부터 열리고 목록 위아래에서 확인할 수 있습니다. 출처 요약은 조회를 누르세요. 해외 목적지를 추가하고 질문형 영업 문구와 고객 문의를 구분합니다.
- 그룹별로 표현 100개를 추가할 수 있습니다. 질문이나 광고 인용을 홍보와 구분하고 페이지 확인 시 문의 요약을 표시합니다. 집계 날짜를 고를 수 있고 검토 건수로 승인율을 계산합니다.
- 물류, AI 검색 및 지역 서비스 표현을 추가했습니다. 페이지 검토를 미리 보고 마지막 검토를 취소하거나 상세에서 다음 건으로 이동하세요. 계정과 캠페인별 결과를 비교하고 표본 부족 안내를 확인하세요. 작업 삭제 시 운영자가 범위를 미리 보고 거절 및 철회 차단 해제를 별도로 확인합니다.
- XLSX, CSV 또는 TSV를 작업대로 끌어 놓으세요. 자사 광고는 문의 의도순으로 표시합니다. 빈 문의도 검토할 수 있고 제외 단어가 있으면 확인 대기로 보냅니다. 번호가 없으면 로컬 키로 가명을 생성합니다.
- 운영자가 원본을 다시 선택하면 전화번호와 검토 결과를 담은 새 사본을 만들 수 있습니다. 기본은 승인 건만 포함합니다. 승인은 연락 허가가 아닙니다.
- 메모와 캠페인을 검색하고 연락 전 목록을 만들 수 있습니다. 변경된 연락처와 누락된 승인 번호를 알려 줍니다. 번호를 만들 수 없는 행은 별도로 표시하고 철회나 거절을 처리할 수 없으면 중단합니다.

- 맞춤 업종에서 충돌하는 기본 표현을 건너뜁니다. 작업대는 입력을 유지하고 예시 문장을 표시합니다. 기존 작업에서 `rescore`로 키워드 추가와 삭제를 미리 확인하세요.
- 플러그인과 작업대에서 가상 문의로 업종 키워드를 시험한 뒤 빈 작업을 만드세요. 키워드를 복사하거나 `rescore --from-task`로 변경 내역을 미리 볼 수 있습니다.
- 상태가 섞인 검토 화면에서 두 항목 모두 선택해야 합니다. 세 언어의 업종명을 인식하고 옵션이 빠지면 명령을, CSV 따옴표 오류에는 시작 줄을 표시합니다.

- 원래 번호로 모든 목록을 검색하고 화면의 상태에 맞춰 검토합니다. 승인 후 후속 결과를 기록하고 일괄 변경할 때 개별 메모를 유지합니다. 신규 승인 건만 승인 순서로 내보내고 같은 묶음을 다시 받을 수 있습니다.
- `leads sales`로 광고 리드 표 작업대를 엽니다. 500행을 넘으면 실제 행 수와 나누는 방법을 안내합니다.
- 기존 작업은 `rescore`로 업종 단어와 점수 변화를 미리 보고 적용합니다. 검토 결정, 예비 판단, 후속 결과와 원래 증거는 유지됩니다.
- `list_items`에서 본문과 맥락이 완전한지 표시해 짧은 문의를 바로 판단할 수 있습니다. 페이지가 짧아지면 반환된 커서로 이어서 읽습니다.

- 중·영·한 견적, 외주 문의와 영업 문구의 정렬과 설명을 개선했습니다. `assess`로 미검증 AI 예비 판단을 기록하고 필터와 우선순위 정렬에 활용합니다. 검토와 내보내기는 별도로 유지합니다.
- CLI와 작업대에 [광고 리드 표](docs/intake.ko.md#leads)를 추가했습니다. `--lead-sheet`로 인코딩과 열 이름을 감지하고 신원 열 제외, 연락처 대체, 시차와 허가 확인, 원래 번호로 철회를 처리합니다. 기존 가져오기에서는 위챗과 QQ를 경고하며 예비 판단 사유에는 허용하지 않습니다. 실제 플랫폼 파일은 검증하지 않았습니다.
- 허가 열 누락을 수정하고 후보마다 확인을 받습니다. 작업대의 세 언어 선택 목록과 미리보기에서 빈 행, 메시지 누락과 시각 생략을 확인합니다. 예산, 번호와 소셜 계정 처리를 개선했습니다.
- 수신 거부 여부를 묻는 열이 있으면 중지하고, 제외할 열에 명확한 거절 표현이 있으면 용도를 확인합니다. 제외한 예/아니요 열을 따로 표시합니다. 소셜 계정 탐지를 보완하고 표시된 계약 번호, SKU와 모델 번호를 보존합니다.

- Claude Code, Codex, Antigravity에서 [플러그인](docs/agents.ko.md#plugins)을 로컬로 설치할 수 있습니다. 사용자 저장소, 터미널 권한 설정과 철회, 모드 오류 안내 및 서울 전화번호 검사를 추가했습니다. 일반 가져오기는 경고만 표시합니다.

- CLI와 MCP에 날짜가 포함된 개발 버전을 표시합니다. 도구 목록에 동작 힌트, 선택값, 숫자 범위를 추가했습니다. Linux와 macOS 전체 CI에서 건너뛴 수를 표시합니다. 기존 CI에서 ubuntu-24.04는 Python 3.9와 3.13, macos-15는 3.13으로 통과했습니다. Linux에서는 macOS 전용 검사 일부를 건너뜁니다.

- [MCP](docs/host-tests.ko.md#observe) · 2026-12-18 KST에 Codex CLI `0.178.0`가 임시 모델 세션에서 `initialize` 2025-06-18로 메모리 시험 서버의 가상 자료를 3회 조회했습니다.

- [macOS 격리 사전 검사](docs/host-tests.ko.md#isolation)에서 `--fixture-only`로 로컬 Codex와 Claude Code의 서명과 합성 테스트용 설정 미리보기를 확인했습니다. 두 검사에서 각각 내부 호출 15건이 통과했고 호스트는 실행하지 않았습니다.

- [수신 실습](docs/channels.ko.md#rehearse)에서 양식 3개와 상담 4개 경로에 GEO와 물류를 각각 적용했습니다. 메모리 실습 14건 모두 승인, 내보내기, 철회, 삭제, 재전송을 검사했습니다. 나머지 8개는 계약만 확인합니다.

- [요청 범위와 콜백 검사](docs/channels.ko.md#callbacks)에서 읽기 9개와 이벤트 6개를 확인했습니다. 가상 주소 검증, 시간 범위, 재전송, 본문 충돌 테스트를 추가했습니다. 실제 콜백은 연결하지 않았습니다.

- [호출 기록 대조](docs/host-tests.ko.md#pair)로 프로토콜 5개 버전에서 로컬 읽기 15건을 확인했습니다. `host-check`는 기록 혼합, 순서 오류, 추가 도구, 시간 초과를 감지합니다.

- 프로세스 메모리만 사용하는 `mcp TASK --ephemeral geo`를 추가했습니다. **[제한된 공개 제목 확인](docs/title-bridge.ko.md)**　선택형 macOS 도구입니다. 익명 조회 한 번에서 `access_denied`가 반환되어 가져온 항목이 없었습니다. 루프백 가상 자료만 성공했습니다.
- 별도의 [TED 분류 검색](docs/ted-search.ko.md)에서 요청 미리보기와 가상 실습을 제공합니다. 실제 응답 한 건이 로컬 분류 검사에서 중단되어 가져오지 않았습니다. 기본 프로그램은 오프라인이며 별도 확인 후 공개 결과 한 건만 요청할 수 있습니다.

- [Instagram 소유 미디어 댓글](docs/connect-instagram.ko.md)과 [YouTube 공개 영상 확인](docs/connect-youtube.ko.md)은 별도 터미널 명령으로 구현했으며 실제 검증 전입니다. 본인 확인 후에만 읽습니다. 모델에 인증 정보를 제공하지 마세요.

- 로컬 작업자 감사, 작업별 보관 기간, 삭제 미리보기와 확인, 재입력 방지를 추가했습니다. [데이터 관리](docs/lifecycle.ko.md)를 참고하세요.

- [고객 문의 티켓 가져오기](docs/support.ko.md)를 추가했습니다. `intake-demo --kind support`로 고객 발화, 수정 후 재검토, 중복 없는 재입력과 철회를 실습하세요. 로컬 입력만 사용하며 새 플랫폼 연결은 없습니다.
- 한 번의 조회에서 상세 정보, 이력과 목록의 일관성을 유지하고 철회 시 번호 연결을 검사합니다. 새 물류 작업은 중국어 견적 요청 표현을 추가로 인식하며 기존 규칙은 유지합니다.
- 선택 항목 `intent_ignore`로 예외 문구에 포함된 수요 키워드만 점수에서 제외합니다. 같은 문장의 새 문의는 반영하고 상세 정보에 예외 문구를 표시합니다.
- [3개 언어 양식 화면](docs/intake.ko.md#desk)과 `intake-demo`를 추가했습니다. 파일 또는 붙여넣기, 차단 영향 확인, 미리보기 취소와 만료를 지원합니다. 구버전은 차단을 적용하지 못하므로 양식이 있는 저장소를 이전 버전으로 열지 마세요.

- CSV, TSV, JSON 양식 매핑과 미리보기, 확인, 출처별 거절 및 철회 처리를 추가했습니다.

- 로컬 `doctor`에서 CLI와 MCP 두 버전, 기본 읽기 전용 권한을 대조합니다. 새 규약 응답에 `resultType`을 추가했습니다.

## 0.1.0 · 2026-12-17

첫 공개 소스 버전입니다. [GPL-3.0-only](LICENSE)로 배포하며 계정, API 키, 외부 서비스 없이 로컬에서 실행됩니다.

- CSV, JSON, 허가된 선택문과 로컬 피드 파일을 가져옵니다. GEO, 물류 또는 사용자 지정 업종과 지역 규칙을 지원합니다.
- 작업별로 중복을 제거하고 변경 버전을 보존합니다. 원문, 문맥, 일치 단어, 점수 근거와 검토 이력을 확인합니다.
- 세 언어의 화면, CLI, MCP stdio, 단계별 데모와 승인 항목 JSON / CSV 내보내기를 제공합니다.
- 11개 채널의 오프라인 계약 15종, 가상 연습, 권한 및 오류 검사가 포함됩니다. 실제 연결은 0개이며 자동 연락이나 백그라운드 수집은 없습니다.

[빠른 시작](docs/guide.ko.md#guided) · [검증 기록](docs/acceptance.md#ko) · [제한 사항](docs/coverage.ko.md)
