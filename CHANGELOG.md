[简体中文](#zh) · [English](#en) · [한국어](#ko)

<a name="zh"></a>
# RUNE 版本记录

## 0.2.0 · 未发布

- 支持自有表单的 CSV、TSV、JSON 映射，预览后确认，拒绝与撤回按来源和编号生效。

- 新增本机 `doctor`，对照 CLI 与两种 MCP 协议并检查默认只读权限。新协议回应补齐 `resultType`。

## 0.1.0 · 2026-12-17

首个公开源码版本，采用 [GPL-3.0-only](LICENSE)。在本机运行，不要求账户、API key 或外部服务。

- 从 CSV、JSON、授权选文和本地订阅文件导入，支持 GEO、物流和自定义地区及行业规则。
- 按任务去重并保留变更版本，查看原文、上下文、匹配词、评分依据和历次审核。
- 提供三语工作台、CLI、MCP stdio、引导演示和审核通过记录的 JSON / CSV 导出。
- 随附 11 个渠道的 15 项离线契约、合成演练、权限与错误测试。线上连接数为 0，无自动联系或后台采集。

[快速开始](README.md#guided) · [验收记录](docs/acceptance.md#zh) · [限制](docs/coverage.md)

<a name="en"></a>
# RUNE changelog

## 0.2.0 · Unreleased

- Added CSV, TSV and JSON form mappings with preview, explicit confirmation and source-scoped refusals and withdrawals.

- Added a local `doctor` check comparing CLI and two MCP paths, including read-only enforcement. Modern responses now include `resultType`.

## 0.1.0 · 2026-12-17

First public source release under [GPL-3.0-only](LICENSE). Run locally without accounts, API keys or external services.

- Import CSV, JSON, permitted selections and local feeds. Use GEO, logistics or custom industry and region rules.
- Deduplicate per task, retain revisions and inspect evidence, context, matched terms, score components and review history.
- Use the three-language desk, CLI, MCP over stdio, guided demo and approved JSON / CSV exports.
- Try 15 offline contracts across 11 channels with synthetic exercises, permission checks and error cases. There are 0 live connections, no outreach and no background collection.

[Quick start](README.en.md#guided) · [Verification](docs/acceptance.md#en) · [Limitations](docs/coverage.en.md)

<a name="ko"></a>
# RUNE 변경 기록

## 0.2.0 · 미배포

- CSV, TSV, JSON 양식 매핑과 미리보기, 확인, 출처별 거절 및 철회 처리를 추가했습니다.

- 로컬 `doctor`에서 CLI와 MCP 두 버전, 기본 읽기 전용 권한을 대조합니다. 새 규약 응답에 `resultType`을 추가했습니다.

## 0.1.0 · 2026-12-17

첫 공개 소스 버전입니다. [GPL-3.0-only](LICENSE)로 배포하며 계정, API 키, 외부 서비스 없이 로컬에서 실행됩니다.

- CSV, JSON, 허가된 선택문과 로컬 피드 파일을 가져옵니다. GEO, 물류 또는 사용자 지정 업종과 지역 규칙을 지원합니다.
- 작업별로 중복을 제거하고 변경 버전을 보존합니다. 원문, 문맥, 일치 단어, 점수 근거와 검토 이력을 확인합니다.
- 세 언어의 화면, CLI, MCP stdio, 단계별 데모와 승인 항목 JSON / CSV 내보내기를 제공합니다.
- 11개 채널의 오프라인 계약 15종, 가상 연습, 권한 및 오류 검사가 포함됩니다. 실제 연결은 0개이며 자동 연락이나 백그라운드 수집은 없습니다.

[빠른 시작](README.ko.md#guided) · [검증 기록](docs/acceptance.md#ko) · [제한 사항](docs/coverage.ko.md)
