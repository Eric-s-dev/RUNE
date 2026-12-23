[简体中文](#zh) · [English](#en) · [한국어](#ko)

<a name="zh"></a>
# 贡献指南

欢迎用中文、英文或韩文参与。请先读[社区准则](CODE_OF_CONDUCT.md#zh)。较大的改动先在 [GitHub Issues](https://github.com/Eric-s-dev/RUNE/issues/new/choose) 讨论，复现只用虚构输入和 `example.invalid`。

1. 从独立、可信的本地副本开始。先按 [README](README.md) 运行演示和测试。项目只依赖 Python 标准库，保留离线默认值。
2. 修改业务规则时，记录输入总数、过滤原因、重复与实际入选。为新行业提供至少两个地区、明确意向、弱意向、反例和重复样本。修改接口时，说明授权范围、错误、撤回和停用方式，补充正常、拒绝、回滚测试。
3. 新命令或字段必须同步更新三版 README、操作手册、渠道指南和相关宿主文档。保留 `example` 注释标识、代码块顺序和技术标识符。给新步骤添加可验证的结果。测试不会代替人工翻译校对。
4. 运行下方[检查命令](#checks)。只暂存逐个确认过的源文件、文档和合成样本。检查差异和历史。禁止纳入原图、聊天内容、真实个人信息、授权记录、Cookie、密钥、个人路径、数据库、导出或宿主配置。
5. 在自己的分支里完成改动，从个人派生仓库向 `main` 提交拉取请求。说明问题、改动、验证命令、环境、结果及剩余风险。遇到凭据、外发或安装要求时，记录未测试的步骤。安全问题请按[安全政策](SECURITY.md#zh)私下报告。

**免费与开源**　只提交有权按 [GPL-3.0-only](LICENSE) 分发的内容。现有和新增适配器一律免费。不得增加项目注册、付费解锁、许可证密钥或强制付费服务。新增渠道须在三语[费用与权限](docs/costs.md)中列明外部服务的权限、地区、配额与可能费用，附官方依据，标注未知项。保留无需账户、密钥或外网即可运行的测试和本地路径。

每次合入 `main` 时若插件内容有变化，必须同步更新 `app/notice.py`、两份插件清单和全部版本引用，否则 Claude Code 用户收不到更新。

**维护者发布检查**　核实版权和来源，检查全部源文件、资源与 Git 历史中的敏感信息及第三方权利。独立复核后，从干净副本运行 `python3 -I -S -B verify.py --full --json`，核对[变更记录](CHANGELOG.md#zh)、版本号、归档内容和标签指向。

<a name="en"></a>
# Contributing

We welcome contributions in Chinese, English or Korean. Read the [code of conduct](CODE_OF_CONDUCT.md#en). Discuss larger changes in [GitHub Issues](https://github.com/Eric-s-dev/RUNE/issues/new/choose) first. Use invented inputs and `example.invalid` addresses.

1. Start from a separate trusted local copy. Run the [README](README.en.md) demo and tests first. Keep the standard-library dependency policy and offline defaults.
2. For rule changes, report total inputs, filter reasons, duplicates and records accepted. A new profile needs at least two regions, clear and weak intent, a counterexample and a duplicate. For interface changes, describe permission scope, errors, revocation and shutdown. Include success, denial and rollback tests.
3. Keep all three READMEs, operator guides, channel guides and relevant host documentation in sync when commands or fields change. Retain `example` comment IDs, code-block order and literal identifiers. Add verifiable checkpoints for new steps. Tests do not replace a language review.
4. Run the [checks below](#checks). Stage only individually reviewed source, docs and synthetic fixtures. Review the diff and history. Exclude original images, chat logs, personal data, authorization records, cookies, secrets, user paths, databases, exports and host settings.
5. Work on a branch in your fork and open a pull request against `main`. Describe the problem, change, commands, environment, results and remaining risks. Identify any untested steps requiring credentials, transmission or installation. Report security issues privately under the [security policy](SECURITY.md#en).

**Free and open source**　Contribute only material you can distribute under [GPL-3.0-only](LICENSE). Keep every existing and new adapter free. Do not add project registration, paid unlocks, license keys or mandatory paid services. Document third-party permissions, regions, quotas and potential costs in all three versions of [costs and permissions](docs/costs.en.md). Cite official evidence and mark unknowns. Preserve a local path and tests that need no account, key or public network.

For every merge to `main` that changes plugin contents, bump `app/notice.py`, both plugin manifests and all version references together. Otherwise Claude Code users miss the update.

**Maintainer release checks**　Verify ownership and notices. Check all sources, assets and the full Git history for sensitive material and third-party rights. After independent review, run `python3 -I -S -B verify.py --full --json` from a clean copy. Cross-check the [changelog](CHANGELOG.md#en), version, archive contents and tag target.

<a name="ko"></a>
# 기여 가이드

중국어, 영어, 한국어로 참여할 수 있습니다. 먼저 [행동 강령](CODE_OF_CONDUCT.md#ko)을 읽고 큰 변경 사항은 [GitHub Issues](https://github.com/Eric-s-dev/RUNE/issues/new/choose)에서 논의하세요. 가상 자료와 `example.invalid` 주소를 사용하세요.

1. 별도의 신뢰할 수 있는 로컬 사본에서 [README](README.ko.md)의 데모와 테스트부터 실행합니다. 표준 라이브러리만 사용하고 오프라인 기본 설정을 유지합니다.
2. 규칙 변경 시 총 입력 수, 제외 사유, 중복, 선정 건수를 기록합니다. 업종을 추가할 때는 최소 두 지역과 명확한 문의, 약한 관심, 반례, 중복 예시를 포함합니다. 인터페이스 변경 시 권한 범위, 오류, 권한 철회와 중지 방법을 설명하고 정상 처리, 거부, 롤백을 테스트합니다.
3. 명령이나 필드가 달라지면 세 언어의 README, 사용 설명서, 채널 안내, 관련 호스트 문서를 함께 수정합니다. `example` 주석 식별자, 코드 블록 순서, 기술 식별자를 유지하고 새 단계에 검증 가능한 결과를 추가합니다. 자동 테스트와 별개로 번역도 검토하세요.
4. 아래 [점검 명령](#checks)을 실행합니다. 개별 확인한 소스, 문서, 가상 샘플만 스테이징하고 변경 내용과 이력을 검토합니다. 원본 이미지, 대화 내용, 개인정보, 권한 기록, 쿠키, 비밀 정보, 개인 경로, 데이터베이스, 내보낸 파일과 호스트 설정은 포함하지 않습니다.
5. 포크한 저장소의 별도 브랜치에서 수정하고 `main`으로 풀 리퀘스트를 보냅니다. 문제, 변경, 명령, 환경, 결과와 남은 위험을 기록합니다. 인증 정보, 전송 또는 설치가 필요해 검사하지 못한 항목을 표시합니다. 보안 문제는 [보안 정책](SECURITY.md#ko)에 따라 비공개로 신고하세요.

**무료 오픈 소스**　[GPL-3.0-only](LICENSE)로 배포할 권한이 있는 자료만 기여하세요. 기존 및 새 어댑터는 모두 무료로 유지합니다. 프로젝트 가입, 유료 잠금 해제, 라이선스 키, 필수 유료 서비스를 추가하지 마세요. 새 채널은 세 언어의 [비용과 권한](docs/costs.ko.md)에 외부 서비스의 권한, 지역, 할당량, 예상 비용을 기록하고 공식 근거와 미확인 항목을 표시하세요. 계정, 키, 외부 인터넷 없이 실행할 수 있는 로컬 경로와 테스트를 유지하세요.

플러그인 변경을 `main`에 병합할 때마다 `app/notice.py`, 두 플러그인 매니페스트와 모든 버전 표기를 함께 올리세요. 그렇지 않으면 Claude Code 사용자가 업데이트를 받지 못합니다.

**관리자 배포 전 점검**　권리와 저작권 고지를 확인합니다. 모든 소스, 자료, 전체 Git 이력에서 민감 정보와 제삼자 권리를 확인하세요. 독립 검토 후 깨끗한 사본에서 `python3 -I -S -B verify.py --full --json`을 실행하고 [변경 기록](CHANGELOG.md#ko), 버전, 배포 파일과 태그 대상을 대조합니다.

<a name="checks"></a>
## 检查命令 · Checks · 점검 명령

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
git diff --check
git diff --cached --check
git status --short
```

| 路径 · Path · 경로 | 责任 · Responsibility · 역할 |
| --- | --- |
| `profiles.json` · `app/core.py` | 词表、数据与审核 · rules, storage and review · 규칙, 저장, 검토 |
| `app/exports.py` · `tests/exports.py` | 已通过记录导出与回放 · approved summaries and workflow checks · 승인 내역 내보내기 및 흐름 검증 |
| `app/intake.py` · `app/intake_desk.py` · `app/intake_views.py` · `tests/intake.py` | [表单权限与撤回](docs/intake.md) · [Forms and withdrawals](docs/intake.en.md) · [양식과 철회](docs/intake.ko.md) |
| `app/support.py` · `app/support_labels.py` · `tests/support.py` | [工单修订与重审](docs/support.md) · [Ticket revisions](docs/support.en.md) · [티켓 수정](docs/support.ko.md) |
| `tests/desk.js` · `tests/loopback.js` | 合成页面布局和本机表单 · synthetic WebKit layouts and loopback forms · 가상 WebKit 화면 및 로컬 양식 |
| `app/storage.py` | 私有目录与整库备份 · private storage and snapshots · 개인 디렉터리와 전체 백업 |
| `run.py` · `app/desk.py` | 命令行与本机 HTTP · CLI and loopback HTTP · CLI와 로컬 HTTP |
| `app/views.py` · `app/labels.py` · `app/desk.css` | 界面与多语言 · interface and translations · 화면과 번역 |
| `docs/media/` | 只用本地合成演示截图 · only synthetic desk captures · 가상 데이터로 만든 로컬 화면만 허용 |
| `app/mcp.py` · `app/hosts.py` | 工具协议与配置预览 · tools and previews · 도구와 설정 미리보기 |
| `app/doctor.py` · `tests/offline.py` | CLI 与 MCP 离线自检 · local CLI and MCP diagnostics · CLI 및 MCP 로컬 진단 |
| `app/adapters/` · `tests/contracts.py` | [渠道契约](docs/channels.md) · [platform contracts](docs/channels.en.md) · [채널 연동 규격](docs/channels.ko.md) |
| `browser/` · `app/selection.py` · `app/handoff.py` · `app/browser_client.py` | [选文和授权读取](docs/browser.md) · [Selections and grants](docs/browser.en.md) · [선택문과 권한](docs/browser.ko.md) |
| `app/feeds.py` · `app/ports.py` | 订阅文件、停用的网络路径与平台限制 · feed files, disabled network paths and platform limits · 피드 파일, 비활성 네트워크 경로, 플랫폼 제한 |
| `app/eforms.py` · `tests/sources.py` | [公告](docs/open-data.md) · [Notices](docs/open-data.en.md) · [조달 공고](docs/open-data.ko.md) |
| `tests/` · `examples/` · `docs/` | 回归、样本与手册 · regressions, fixtures and guides · 회귀 검사, 예시, 설명서 |

新增浏览器宿主适配时，只用无登录的自有合成页面。提交授权收窄、过期、撤销、重放、敏感内容、跨任务限速和页面改变的回归用例。文档必须区分能力说明、合成验证和实际接入。

For browser host adapters, use only an owned, signed-out synthetic page. Include regression tests for reduced scope, expiry, revocation, replay, sensitive input, cross-task limits and page changes. Document vendor claims, synthetic validation and actual integration separately.

브라우저 호스트 어댑터는 자체 제작한 비로그인 가상 페이지에서만 시험하세요. 범위 축소, 만료, 취소, 재전송, 민감 정보, 작업 간 속도 제한, 페이지 변경에 대한 회귀 테스트를 추가합니다. 공급사 설명, 가상 검증, 실제 연동을 문서에서 구분하세요.
