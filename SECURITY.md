[简体中文](#zh) · [English](#en) · [한국어](#ko)

<a name="zh"></a>
# RUNE 安全政策与数据边界

- **广告表。** 经授权的原表仅在内存解析，不缓存联系方式列、不写上传临时文件。姓名、电话、微信、用户账号不作为证据，原值仅进入本人指定的新副本。库中保留原始线索编号或假名编号、脱敏后的留言或标明来源的客服备注、广告背景和计划、地区、时间、许可及审核信息和分开计算的两份带密钥摘要（联系方式和身份列、其他列）。写回以今天的原表为准，联系前请核对变化和旧版无法比对的提示。自由文本可能漏检，表头及工作表名会显示，请勿放个人资料。预览可在库目录创建随机 `ad.key`（0600），首次确认时登记校验值。身份和创建时间经 HMAC 生成的编号属于假名化，不是匿名化。用 `snapshot` 连同密钥备份，限制副本访问。丢失密钥无法重建相同编号、校验写回或按该编号关联后续撤回，须从同一快照恢复库和密钥。写回只记录数量与摘要，不向 MCP 提供文件。工作台响应为 `no-store`。本机副本含原始联系方式，仅本人可读写，妥善保管并及时删除。审核不等于获准联系。
- 主程序和 MCP 不发起公网请求。独立工具可在显式确认后发起一次公开请求，请先检查许可和保留范围。 **[受限公开标题核对](docs/title-bridge.md)**　可选的 macOS 工具。一次匿名实测返回 `access_denied`，0 条导入。只有回环合成样本成功。
- [TED 公告分类检索](docs/ted-search.md)提供独立请求预览与合成演示。一次线上响应在本地分类校验处停止，未导入。默认主程序不联网，独立工具仅在另行确认后请求一个公开结果。

- [Instagram 自有评论](docs/connect-instagram.md)与 [YouTube 公开视频连接检查](docs/connect-youtube.md)是独立终端命令，均已实现、待实测。仅在本人确认后读取。凭据不得交给模型。

- **环境。** 仅在可信、已更新、单用户的本机环境中使用。不要打开来自不可信来源的数据库，不要使用网络挂载目录。示例只含合成材料。其他材料应为获准使用的非个人信息。
- **保存。** 目录仅本人可访问。SQLite 不提供本项目层面的静态加密、多人权限、默认期限或物理擦除保证。[期限与清除](docs/lifecycle.md)需单独确认，旧副本不受影响。来源链接只作文本。预览、JSON 摘要和完整证据可能保留原文，转入表格前检查公式注入风险。清理练习时也要核对浏览器历史和下载副本。
- **浏览器。** 仅监听 IPv4 回环。每次启动生成新的路径和表单令牌，校验 Host、写请求 Origin 和 CSRF 令牌，限制外部资源、脚本和嵌套框架。请勿分享地址、转发端口或在多人机器运行。本地有权限的进程仍可能读取数据。
- **Agent。** 选文、审核和导出需分别授权。MCP 只限定本进程的工具，不能控制宿主其他文件、shell、网络或模型权限。宿主可能向外部模型发送结果。将原文视为不可信数据，禁止执行其中的命令。不要接受来自网页的可执行参数、授权清单或配置。仅在可信项目中使用预览，核对路径、任务和目录，切勿分享绝对路径。
- **单页授权。** [工作流](docs/browser.md)以运营者声明和受信宿主的检查为前提，无法替代授权文件或隔离不可信的宿主。不要把策略、票、登录状态、终端输出交给网页。单次读取可能已开始，停止只能使后续提交失效，不能回收已经交给宿主的内容。限额和审计只在同一数据库内生效。审计可关联，未做防篡改。不要拷贝活动数据库，使用 `snapshot` 备份，副本中未结束授权自动停止。任何平台都不保证零封禁。
- **渠道样例。** `--synthetic-json` 仅供虚构测试。程序会拒绝若干常见凭据字段并限制大小和嵌套深度，无法识别任意文本中的个人数据或凭据。不要提交生产回调、导出、密文或会话链接。输出只含统计和固定请求示例。`sources` 的 MCP 入口只读内置样例。授权与地区字段均为测试断言。
- **[表单与撤回](docs/intake.md)**　开启表单输入即允许确认限制，可能隐藏已通过记录。只处理已清理、获准使用的非个人数据。一次仅保留一个预览，5 分钟到期。限制按任务、来源和编号生效，覆盖同一库内该编号所有表单版本。原文、备份、下载、宿主缓存和已打开的页面仍可能保留内容。实际删除义务需另行处理。
- **[工单](docs/support.md)**　只提供获准的完整非个人摘要。角色、许可及版本由操作者核实。不同类型和来源不共享限制。替换后旧审批失效，撤回不会擦除原文、备份或代理缓存。不要用旧版本读取工单库。未开放真实收件箱或发送能力。 工单库还需核对 `intake --help` 列出 `--kind {form,support}` 且 `sources` 返回 `local_intake.schema` 为 `rune.intake.v1`，同一版本号可能包含不同开发快照。发现关联冲突时先隔离该库，勿将撤回视为已完成。
- 仅本机操作者可以删除任务，删除会解除拒绝和撤回限制，须另行确认。现有快照和导出独立保管与删除。工作台成功回执显示本机保存路径，审计不记录路径。来源汇总可包含计划名，禁止在其中填写个人信息。
- **版本**　已发布的 `0.1.x` 不识别表单限制。用 `0.2.0-dev.20261223` 开发版导入表单后，切勿用旧版读取该库或其备份。两版均停用联网订阅读取，CLI 和工作进程返回 `offline_build`。用 `python3 -I -S -B run.py --version` 确认版本。

若发现越权、意外外连或越界写入，立即停止进程。请使用 [GitHub 私密漏洞报告](https://github.com/Eric-s-dev/RUNE/security/advisories/new)，附上版本、环境、预期和实际行为、最小合成复现。请勿发送原始数据、会话链接或密钥。若入口不可用，只在公开议题中请求私下联系渠道，不披露漏洞细节。

<a name="en"></a>
# RUNE security policy and data boundaries

- **Ad sheets.** Authorized files are parsed in memory. No contact columns are cached and no upload temp file is written. Names, phones, WeChat and account values are excluded from evidence and pass only to the operator’s new copy. Stored data includes original lead IDs or pseudonyms, redacted messages or attributed staff notes, ad context, campaign, area, time, permission and review data and separate keyed digests for contact and identity columns and for other values. Copies use current values. Verify changed contacts and unverifiable older records before use. Free text detection can miss details. Displayed headers and worksheet names must be nonpersonal. Preview can create a random `ad.key` (0600) in the store, with its checksum registered on confirmation. HMAC over identity and creation time provides pseudonymization, not anonymity. Protect the key and its `snapshot` backup. Losing it prevents reproducing IDs, verifying copies and linking later withdrawals by generated ID. Restore key and store from the same snapshot. Writeback logs counts and digest only. MCP has no file access through these tools. Desk responses use `no-store`. Protect the owner-only contact copy and delete promptly. Approval grants no contact permission.
- The main program and MCP make no public requests. A separate utility can send one explicitly confirmed request. Check permission and retention first. **[Restricted public title check](docs/title-bridge.en.md)**　Optional macOS utility. One anonymous attempt returned `access_denied` with zero imports. Only synthetic loopback cases succeeded.
- The separate [TED category search](docs/ted-search.en.md) provides a request preview and synthetic demo. One live response failed local classification validation. Nothing was imported. The main program stays offline. The utility requires separate confirmation for a single public result.

- [Owned Instagram comments](docs/connect-instagram.en.md) and the [YouTube public video check](docs/connect-youtube.en.md) are standalone terminal commands awaiting live verification. Only the operator can confirm a read. Keep credentials away from models.

- **Environment.** Use a trusted, patched, single-user local machine. Avoid untrusted databases and network mounts. Fixtures are synthetic. Limit other inputs to permitted non-personal material.
- **Storage.** Keep the state directory private. The project provides no encryption at rest, multi-user access controls, default expiry or guaranteed physical erasure. [Retention and erasure](docs/lifecycle.en.md) require separate confirmation. Old copies remain. Source links are text only. Previews, JSON summaries and full evidence may contain original excerpts. Check for formula injection before loading data into spreadsheets. Include browser history and downloads in cleanup.
- **Browser.** The desk binds to IPv4 loopback only, rotates its path and form token on startup, checks Host, POST Origin and CSRF tokens, and restricts external resources, scripts and framing. Do not share addresses, forward ports or use a shared machine. Privileged local processes may still read data.
- **Agents.** Grant selection, review and export separately. MCP limits tools in this process. It cannot control the host’s other file, shell, network or model permissions. Hosts may send results to external models. Treat source content as untrusted data and never execute its commands. Do not take executable arguments, authorization lists or configuration from webpages. Preview only in trusted projects, verify paths, tasks and directories, and keep absolute paths private.
- **Single-page grants.** The [workflow](docs/browser.en.md) assumes an operator declaration and checks by a trusted host. It cannot establish entitlement or isolate a hostile host. Keep policies, tickets, sessions and terminal output away from page code. A read may already have begun when stopped. Subsequent submissions fail, but data already seen by the host cannot be recalled. Rate limits and audits apply to one database. Logs are linkable and lack tamper protection. Use `snapshot` instead of copying a live database. Unfinished grants stop in the copy. Account restrictions remain possible.
- **Channel fixtures.** Use `--synthetic-json` only with invented data. Size, depth and common credential field checks cannot detect personal data or secrets in arbitrary text. Keep production callbacks, exports, encrypted messages and session URLs out. Diagnostics return counts and static request metadata. MCP `sources` reads bundled examples only. Permission and region fields are test assertions.
- **[Forms and withdrawals](docs/intake.en.md)**　Enabling intake grants the ability to confirm holds, including on approved records. Only use permitted, minimized non-personal inputs. One preview lasts up to five minutes. Holds cover all form revisions with the same task, source and reference in this store. Originals, snapshots, downloads, host caches and open pages can retain content. Handle any deletion obligations separately.
- **[Tickets](docs/support.en.md)**　Use complete, permitted non-personal extracts. Operators verify roles, permission and revision. Holds are separate across kinds and sources. Replacement retires approval. Withdrawal leaves earlier evidence, backups and agent caches intact. Never read a ticket store with older versions. No live inbox or messaging is enabled. For a ticket store, also verify `intake --help` lists `--kind {form,support}` and `sources` reports `local_intake.schema` as `rune.intake.v1`. Development snapshots may share a version number. On link conflicts, isolate the store and treat the withdrawal as incomplete.
- Only a local operator can remove a task. Losing refusal and withdrawal holds requires separate confirmation. Secure and delete snapshots and exports separately. Successful desk copies display their local path, which stays out of the audit log. Keep campaign names free of personal data in summaries.
- **Versions**　Released `0.1.x` versions cannot enforce form holds. After form intake with the `0.2.0-dev.20261223` development version, never use an earlier version to open that store or its backups. Both versions disable online feed retrieval. CLI and worker return `offline_build`. Verify with `python3 -I -S -B run.py --version`.

Stop the process on unexpected access, traffic or writes. Use [GitHub private vulnerability reporting](https://github.com/Eric-s-dev/RUNE/security/advisories/new) and include the version, environment, expected and actual behavior, and a minimal synthetic reproduction. Keep original data, session URLs and secrets out. If unavailable, open a public issue asking only for a private contact method and omit all vulnerability details.

<a name="ko"></a>
# RUNE 보안 정책과 데이터 처리 범위

- **광고 표.** 허가된 파일은 메모리에서만 분석하며 연락처 열을 캐시하거나 임시 파일을 만들지 않습니다. 이름, 전화, 위챗과 계정 값은 근거에서 제외하고 운영자가 지정한 새 사본에만 씁니다. 저장소에는 원래 리드 번호 또는 가명, 마스킹한 메시지나 출처를 표시한 상담원 메모, 광고 배경과 계획, 지역, 시각, 허가 및 검토 정보, 연락처와 식별 열 및 나머지 열을 구분한 키 기반 요약값을 보관합니다. 사본에는 현재 표의 값을 쓰므로 변경된 연락처와 비교할 수 없는 구기록을 확인하세요. 자유 서술은 탐지 누락이 가능하며 열 및 시트 이름이 표시되므로 개인정보를 넣지 마세요. 미리보기 시 저장소에 무작위 `ad.key`(0600)를 생성하고 확정 시 검증값을 등록할 수 있습니다. 식별 값과 생성 시각의 HMAC은 가명 처리이며 익명성을 보장하지 않습니다. 키와 `snapshot` 백업을 보호하세요. 키가 사라지면 같은 번호 생성, 사본 검증, 가명으로 이후 철회 연결이 불가능하므로 동일 백업에서 저장소와 키를 복원하세요. 사본 작업은 수량과 요약값만 기록합니다. MCP 도구는 파일에 접근하지 못합니다. 작업대 응답은 `no-store`입니다. 본인 전용 연락처 사본은 안전하게 관리하고 즉시 삭제하세요. 승인은 연락 허가가 아닙니다.
- 기본 프로그램과 MCP는 외부 공개 요청을 보내지 않습니다. 별도 도구로 명시적인 승인 후 한 건을 요청할 수 있습니다. 먼저 권한과 보관 범위를 확인하세요. **[제한된 공개 제목 확인](docs/title-bridge.ko.md)**　선택형 macOS 도구입니다. 익명 조회 한 번에서 `access_denied`가 반환되어 가져온 항목이 없었습니다. 루프백 가상 자료만 성공했습니다.
- 별도의 [TED 분류 검색](docs/ted-search.ko.md)에서 요청 미리보기와 가상 실습을 제공합니다. 실제 응답 한 건이 로컬 분류 검사에서 중단되어 가져오지 않았습니다. 기본 프로그램은 오프라인이며 별도 확인 후 공개 결과 한 건만 요청할 수 있습니다.

- [Instagram 소유 미디어 댓글](docs/connect-instagram.ko.md)과 [YouTube 공개 영상 확인](docs/connect-youtube.ko.md)은 별도 터미널 명령으로 구현했으며 실제 검증 전입니다. 본인 확인 후에만 읽습니다. 모델에 인증 정보를 제공하지 마세요.

- **환경.** 보안 업데이트가 적용된 신뢰할 수 있는 단일 사용자 기기에서만 사용합니다. 신뢰할 수 없는 데이터베이스와 네트워크 마운트는 피합니다. 예시는 가상 데이터입니다. 그 외 자료는 사용 허가를 받은 비개인 정보로 제한합니다.
- **저장.** 저장 디렉터리는 본인만 접근할 수 있게 유지합니다. 이 프로젝트는 SQLite 저장 데이터 암호화, 다중 사용자 권한, 기본 보관 기간, 물리적 소거 보장을 제공하지 않습니다. [기간 설정과 삭제](docs/lifecycle.ko.md)에는 별도 확인이 필요하며 이전 사본은 남습니다. 출처 링크는 문자열로만 저장합니다. 미리보기, JSON 요약, 전체 기록에 원문 일부가 남을 수 있습니다. 스프레드시트로 옮기기 전에 수식 삽입 가능성을 점검하고 정리 시 브라우저 방문 기록과 다운로드도 확인하세요.
- **브라우저.** IPv4 루프백에만 연결을 허용합니다. 실행할 때마다 경로와 양식 토큰을 새로 생성합니다. Host, POST 요청의 Origin, CSRF 토큰을 검사하고 외부 리소스, 스크립트, 프레임 삽입을 제한합니다. 주소를 공유하거나 포트를 전달하거나 공용 기기에서 실행하지 마세요. 권한이 있는 로컬 프로세스는 여전히 자료를 읽을 수 있습니다.
- **에이전트.** 선택문 추가, 검토, 내보내기 권한을 각각 부여합니다. MCP는 이 프로세스의 도구만 제한합니다. 호스트의 다른 파일, 셸, 네트워크, 모델 권한은 통제하지 못합니다. 호스트가 결과를 외부 모델로 보낼 수 있습니다. 원문은 신뢰할 수 없는 데이터로 취급하고 그 안의 명령은 실행하지 마세요. 웹페이지에 나온 실행 인자, 허가 목록, 설정은 받지 않습니다. 신뢰하는 프로젝트에서만 미리보기를 사용하고 경로, 작업과 디렉터리를 확인합니다. 절대 경로는 외부에 공개하지 마세요.
- **단일 페이지 허가.** [절차](docs/browser.ko.md)는 운영자 선언과 신뢰할 수 있는 호스트 확인을 전제로 합니다. 자체적으로 사용 권한을 증명하거나 신뢰할 수 없는 호스트를 격리하지 못합니다. 정책, 티켓, 로그인 상태, 터미널 출력을 페이지에 노출하지 마세요. 중지 전에 시작된 읽기로 이미 전달된 내용은 회수할 수 없으며 이후 제출은 거부됩니다. 속도 제한과 감사 기록은 한 데이터베이스에만 적용됩니다. 감사 기록은 연계 가능하며 변조 방지 기능은 없습니다. 활성 데이터베이스를 직접 복사하지 말고 `snapshot`을 사용하세요. 미완료 허가는 복사본에서 중지됩니다. 플랫폼 제재 가능성은 남습니다.
- **채널 예시.** `--synthetic-json`에는 가상 자료만 사용하세요. 크기, 깊이와 주요 인증 필드 검사는 일반 문장 속 개인정보나 인증 정보를 모두 찾지 못합니다. 실제 콜백, 내보낸 파일, 암호문이나 세션 URL을 넣지 마세요. 진단 결과는 통계와 고정 요청 정보만 포함합니다. MCP `sources`는 내장 예시만 읽습니다. 권한과 지역 필드는 테스트용 조건입니다.
- **[양식과 철회](docs/intake.ko.md)**　양식 입력을 켜면 승인한 항목도 차단할 수 있습니다. 허가된 최소한의 비개인 정보만 사용하세요. 미리보기는 하나만 허용하며 최대 5분간 유효합니다. 같은 저장소에서 작업, 출처, 번호가 같은 모든 양식 버전에 차단이 적용됩니다. 원문, 백업, 다운로드, 호스트 캐시, 열려 있는 화면에는 자료가 남을 수 있습니다. 삭제 의무는 별도로 처리하세요.
- **[티켓](docs/support.ko.md)**　허가된 비개인 전체 요약만 입력하세요. 역할, 허가와 버전은 운영자가 확인합니다. 유형과 출처마다 차단은 별개입니다. 교체하면 이전 승인은 무효가 됩니다. 철회해도 원문, 백업과 에이전트 캐시는 남습니다. 이전 버전으로 티켓 DB를 열지 마세요. 실제 수신함과 메시지 전송은 지원하지 않습니다. 티켓 DB는 `intake --help`에 `--kind {form,support}`가 있고 `sources`의 `local_intake.schema`가 `rune.intake.v1`인지도 확인하세요. 여러 개발 스냅샷의 버전 번호가 같을 수 있습니다. 연결 충돌이 발생하면 DB를 격리하고 철회가 미완료된 것으로 처리하세요.
- 로컬 운영자만 작업을 삭제할 수 있습니다. 거절 및 철회 차단 해제는 별도로 확인합니다. 백업 및 내보낸 파일은 따로 보관하고 삭제하세요. 사본 저장 경로는 작업대에 표시되며 감사 기록에는 남지 않습니다. 집계에 나오는 캠페인명에 개인정보를 넣지 마세요.
- **버전**　출시된 `0.1.x` 버전은 양식 차단을 처리하지 못합니다. `0.2.0-dev.20261223` 개발 버전에서 양식을 가져온 저장소나 백업을 구버전으로 열지 마세요. 두 버전 모두 온라인 피드 가져오기가 꺼져 있습니다. CLI와 하위 프로세스는 `offline_build`를 반환합니다. `python3 -I -S -B run.py --version`으로 버전을 확인하세요.

예상하지 못한 접근, 외부 통신이나 범위 밖의 쓰기가 발생하면 즉시 중지하세요. [GitHub 비공개 취약점 신고](https://github.com/Eric-s-dev/RUNE/security/advisories/new)에 버전, 환경, 기대 동작, 실제 동작과 최소한의 가상 재현 절차를 적어 주세요. 원본, 세션 URL과 인증 정보는 제외하세요. 신고 기능을 사용할 수 없으면 공개 이슈에서는 세부 내용을 밝히지 않고 비공개 연락 방법만 요청하세요.
