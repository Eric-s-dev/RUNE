[简体中文](host-tests.md) · [English](host-tests.en.md) · **한국어**　·　[README](../README.ko.md)

# 호스트 오프라인 검증

<a name="doctor"></a>

## 먼저 로컬에서 RUNE 점검하기

`doctor`는 RUNE 하위 프로세스만 시작합니다. 소스 루트의 임시 전용 디렉터리에 고정된 가상 자료 12건을 가져옵니다. 외부 `--state`는 무시합니다. 현재 인터프리터와 프로젝트 진입점으로 가상 작업만 처리하고 종료 시 정리합니다.

<!-- example: doctor -->
```sh
python3 -I -S -B run.py doctor
```

성공하면 `ok`는 참이고 `records`는 5, `ca_score`는 80입니다. [요청별 메타데이터](https://modelcontextprotocol.io/specification/2026-07-28/basic)와 [기존 초기화](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)에서 `task_info`, `list_items`, 읽기 전용 도구 4개, 검토 거부와 DB 바이트 불변을 확인합니다. 새 규약의 `resultType`은 `complete`입니다.

`--host workbuddy`로 설정 예시 하나를 검사할 수 있습니다. `previews_only`는 정적 설정 검사이며 `external_hosts_tested`는 항상 거짓입니다. 등록, 호스트, 네트워크 또는 모델 호출은 없습니다. `doctor_write_boundary` 또는 `doctor_mismatch`가 나타나면 연동을 멈추고 버전, 권한, 테스트 결과를 확인하세요.

## 기존 클라이언트의 이전 검사

2026-12-17 KST · macOS arm64 · Python 3.9.6 · [설정표](agents.ko.md) · [로컬 프로토콜 테스트](guide.ko.md#mcp) · [검사 스크립트](../tests/probe_macos.py)

설치되어 있던 CLI 세 가지를 실행했습니다. Cursor Agent가 임시 홈에서 기본 읽기 전용 도구 4개를 모두 발견했습니다. **세 호스트 모두 업무 도구 호출은 0회입니다.** 모델 대화, 로그인, 설치, 영구 등록, 온라인 접근은 하지 않았습니다. IDE, 브라우저 에이전트, 구독과 다른 버전은 별도 검증이 필요합니다.

| 호스트 | 확인한 단계 | 중지 지점 |
| --- | --- | --- |
| [Codex CLI](https://developers.openai.com/codex/mcp/) `0.178.0` | `-c` 로 전달한 일회용 인자와 `mcp get` 의 명령 및 인자가 모두 일치했습니다. [App Server](https://learn.chatgpt.com/docs/app-server) 초기화도 파이프로 확인했습니다 | `mcpServerStatus/list` 요청에서 관리 환경설정 동기화에 실패했습니다. `managed_preferences_unavailable` 로 기록하고 격리 상태를 유지했습니다 |
| [Claude Code](https://code.claude.com/docs/en/mcp) `2.1.348` | `mcp get` 이 임시 프로젝트의 `.mcp.json`, 전송 방식, 프로그램, 인자를 인식했습니다 | `pending_approval` 단계에서 중지했습니다. 사용자 대신 신뢰나 연결을 승인하지 않았습니다 |
| [Cursor Agent](https://cursor.com/guides/coding-agent-mcp) `2026.12.15-99da7c2` | 임시 프로젝트 `.cursor/mcp.json` 에서 `not_listed` 가 나왔습니다. 별도 임시 사용자 경로 `~/.cursor/mcp.json` 에서 `ready` 를 확인했습니다. `mcp list-tools` 결과가 `discovered` 의 기준인 4개와 일치했습니다 | 도구 호출은 없었습니다. 프로젝트가 표시되지 않은 원인은 확인하지 못했습니다. 데스크톱과 클라우드 결과는 다를 수 있습니다 |

정확히 `item`, `list_items`, `sources`, `task_info` 가 있어야 합니다. 이 세션에는 `add_selection`, `review` 와 브라우저 허가 도구가 없어야 합니다. 다른 도구가 보이면 중지하고 권한을 확인하세요. 공식 문서는 인터페이스 확인에 사용했고 위 실행 결과는 로컬에서 얻었습니다. 기존 Cursor [CLI 안내](https://cursor.com/docs/cli/mcp)는 확인 당시 다른 제품 페이지로 이동했습니다. 설치된 프로그램의 도움말과 실제 출력으로도 명령을 확인했습니다.

## 선택적 재현 방법

기본 테스트는 이 프로젝트의 코드만 실행합니다. 아래 선택 명령은 지정한 **기존의 신뢰할 수 있는** 클라이언트를 실행합니다. 스크립트에서 허용한 macOS 설치 경로, 시스템 `sandbox-exec`, 기존 Xcode Python이 필요합니다. 먼저 스크립트를 읽고 `command -v` 가 신뢰하는 프로그램을 가리키는지 확인하세요. 필요한 한 줄만 실행하세요. 프로그램이 없거나 경로가 다르거나 격리할 수 없다면 건너뛰세요. 내려받을 필요가 없습니다.

<!-- example: hostChecks -->
```sh
/usr/bin/python3 -I -S -B tests/probe_macos.py codex "$(command -v codex)"
/usr/bin/python3 -I -S -B tests/probe_macos.py claude "$(command -v claude)"
/usr/bin/python3 -I -S -B tests/probe_macos.py cursor "$(command -v cursor-agent)"
```

1. 매번 프로젝트 안에 별도 임시 디렉터리를 만들고 임시 홈, 작업 공간, 최소 환경을 사용합니다. 상위 프로세스가 격리 확인용 루프백 포트를 잠시 엽니다. 하위 프로세스의 바깥 가상 파일 읽기와 쓰기, 루프백 포트 열기와 검사 포트 연결이 모두 차단되어야 호스트를 실행합니다.
2. 가상 작업 `smoke` 에 5건이 있어야 합니다. 프로젝트와 임시 홈의 설정 예시는 함께 정리하며 실제 프로필은 읽지 않습니다. 등록, 업그레이드, 자동 승인, 모델 대화 단계가 없습니다.
3. JSON의 `guard`, `status`, `tools`, `calls` 를 확인하세요. 종료 코드 0은 결과를 관찰했다는 뜻이며 승인 대기도 포함됩니다. 2는 안전하게 종료하지 못한 경우입니다. `stopped` 또는 `not_ready_stop` 이면 제한을 유지하고 원인을 확인하세요. 보호 해제, 계정 변경, 격리 없는 재실행은 하지 마세요.

## 사용자가 직접 확인할 항목

나중에 호스트를 사용하기로 결정하면 데이터 흐름, 비용, 승인 및 해제 방법을 확인한 뒤 별도의 빈 테스트 환경에서 가상 작업만 사용하세요. 읽기 전용 도구 4개를 확인하고 `task_info` 와 `list_items` 호출 허용 여부를 직접 결정하세요. `region=CA` 로 필터링하면 80점 1건이 보여야 합니다. 버전, 범위, 실제 호출 결과를 기록하세요. 외부 에이전트는 모델 공급자에 입력을 보낼 수 있습니다. 이 단계는 현재 승인 범위 밖입니다. 경로, 원문, 인증 정보가 든 로그를 커밋하지 마세요.
