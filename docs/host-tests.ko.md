[简体中文](host-tests.md) · [English](host-tests.en.md) · **한국어**　·　[README](../README.ko.md)

# 호스트 실측 및 오프라인 검사
격리된 가상 저장소에서 `plugin.py plugin`을 실행해 `2025-11-25`의 `tools/list` UTF-8 응답 한 줄을 줄바꿈까지 측정했습니다. 읽기 전용 `preview_profile` 추가로 기본 도구는 6개에서 7개로, 크기는 4820에서 7661바이트로 바뀌었습니다. 예비 판단만 추가하면 8개와 8822바이트, 모두 켜면 14개와 13835바이트입니다. 일반 작업 공간은 5개, 단일 작업은 4개로 동일합니다. 아래 호스트 설치 기록은 이전 버전의 결과입니다. 이번에는 실제 호스트를 실행하지 않았습니다.

<a name="doctor"></a>

## 먼저 로컬에서 RUNE 점검하기

`doctor`는 RUNE 하위 프로세스만 시작합니다. 소스 루트의 임시 전용 디렉터리에 고정된 가상 자료 12건을 가져옵니다. 외부 `--state`는 무시합니다. 현재 인터프리터와 프로젝트 진입점으로 가상 작업만 처리하고 종료 시 정리합니다.

<!-- example: doctor -->
```sh
python3 -I -S -B run.py doctor
```

성공하면 `ok`는 참이고 `records`는 5, `ca_score`는 80입니다. [요청별 메타데이터](https://modelcontextprotocol.io/specification/2026-07-28/basic)와 [기존 초기화](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle)에서 `task_info`, `list_items`, 읽기 전용 도구 4개, 검토 거부와 DB 바이트 불변을 확인합니다. 새 규약의 `resultType`은 `complete`입니다. `records`는 기본 목록 건수입니다. 별도로 `unmatched` 4건이 있어 `total`은 9건입니다.

`--host workbuddy`로 설정 예시 하나를 검사할 수 있습니다. `previews_only`는 정적 설정 검사이며 `external_hosts_tested`는 항상 거짓입니다. 등록, 호스트, 네트워크 또는 모델 호출은 없습니다. `doctor_write_boundary` 또는 `doctor_mismatch`가 나타나면 연동을 멈추고 버전, 권한, 테스트 결과를 확인하세요.

<a name="pair"></a>
## 로컬 호출 양쪽의 기록 대조

소스 루트에서 실행합니다. 내장 클라이언트가 업무 DB 없이 [가상 서버](../tests/host_session.py)를 시작합니다. 첫 명령은 [요청별 탐색](https://modelcontextprotocol.io/specification/2026-07-28/server/discover) 한 버전과 [초기화 협상](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) 네 버전을 새 프로세스 다섯 개로 확인합니다. 도구 목록을 확인하고 아래 3단계의 세 요청을 하나씩 보내 응답을 받습니다. 입력을 닫고 정상 종료를 기다립니다. 세션마다 제한 시간은 12초입니다.

<!-- example: hostPair -->
```sh
python3 -I -S -B run.py host-check
python3 -I -S -B run.py host-check --pair 2025-11-25 | python3 -I -S -B run.py host-check --verify-pair
python3 -I -S -B run.py host-check --preview codex
```

- 첫 명령은 `successful_calls=15`, `external_hosts_tested=false`를, 두 번째는 `paired=true`를 반환합니다. 세 번째는 절대 경로가 담긴 개인용 설정 예시를 출력합니다. `codex`를 다른 [호스트 식별자](agents.ko.md)로 바꾸어 해당 형식을 확인할 수 있습니다. 설정 실행이나 등록은 하지 않습니다.
- `--pair 2025-11-25`를 따로 실행하면 예시를 볼 수 있습니다. 별도 승인을 받은 시험에서는 클라이언트가 실제로 받은 결과로만 `client`를 채우세요. 도구 이름을 정렬하고 협상한 버전과 관찰한 수치를 적습니다. 각 결과의 `probe_mark`를 호출 순서대로 `marks`에 넣고 정상 종료 시 표준 오류에 나온 단일 기록을 `server`에 넣습니다. 로그, 경로, 원문, 설정은 제외합니다. 표준 입력으로 `--verify-pair`에 최대 4096바이트를 전달합니다.
- `rune.host-call.v1`은 두 기록의 일치 여부만 검사합니다. 가상 서버만 임의 표식을 추가하며 요약값으로 세션 혼합을 감지합니다. 기록 쌍 전체는 재사용하거나 위조할 수 있어 출처, 최신성, 신원을 입증하지 못합니다. 기록이 없으면 미검증으로 표시합니다. `server_receipt_mismatch`, `client_observation_mismatch`, `host_check_timeout` 발생 시 중단하고 범위, 순서, 종료 방식을 확인하세요.

<a name="isolation"></a>
## macOS에서 서명과 격리 환경 확인

선택 사항입니다. 신뢰하는 네이티브 실행 파일, 시스템 `sandbox-exec`, 이미 설치된 Xcode Python이 필요합니다. 경로를 먼저 확인하고 설치된 프로그램에 해당하는 한 줄만 `--fixture-only` 옵션과 함께 실행하세요. 호스트 실행, 계정 읽기, 설정 쓰기, 요청 전송은 하지 않습니다. 신뢰할 수 있는 설치본이 없으면 건너뛰세요. 이 모드에서는 Cursor의 JavaScript 패키지를 검증하지 않습니다.

<!-- example: macFixture -->
```sh
/usr/bin/python3 -I -S -B tests/probe_macos.py --fixture-only codex "$(command -v codex)"
/usr/bin/python3 -I -S -B tests/probe_macos.py --fixture-only claude "$(command -v claude)"
```

1. 절대 경로, 패키지 구조, Apple 서명, 팀과 식별자를 확인합니다. 격리 정책은 Python과 해당 실행기만 실행할 수 있도록 하고 네트워크를 차단합니다. 부모 프로세스는 임시 루프백 수신 포트를 열어 자식 프로세스가 포트 바인딩, 연결 및 작업 디렉터리 밖 합성 표식의 읽기와 쓰기를 할 수 없는지 확인합니다. 호스트 실행은 허용하지 않습니다.
2. 임시 비공개 디렉터리에서 프로젝트의 실행 설정 미리보기가 테스트 대상 `tests/host_session.py`만 가리키는지 확인합니다. RUNE 자체 클라이언트와 서버가 파이프로 5개 세션과 확인 기록을 대조합니다. 2026-12-18 로컬에서 두 프로그램 모두 `guard=passed`, `status=fixture_only`, `fixture_sessions=5`, `fixture_calls=15`, `host_started=false`, `calls=0`을 확인했습니다. 서명 검사만으로 제품 버전이나 연결 권한을 확인할 수 없습니다.
3. `host_signature_unverified`, `isolation_failed`, `unexpected_preview`, `unexpected_fixture_report` 중 하나라도 나오면 중단하세요. 옵션을 빼고 재시도하지 마세요. 아래 클라이언트 실행 절차는 별도 승인이 필요합니다.

<a name="observe"></a>
## Codex CLI 실행 검증

2026-12-19에 별도 `CODEX_HOME`에서 Codex 0.178.0의 `mcpServerStatus/list`로 실제 실행 경로를 확인했습니다. 기본 `mcp`에서 도구 5개, `mcp TASK`에서 4개, `plugin`에서 6개가 보였습니다. 모델 실행이나 업무 도구 호출은 없었습니다. RUNE이 [2026-07-28 규격](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/schema/2026-07-28/schema.ts)의 필수 값 `ttlMs`와 `cacheScope`를 보내도록 수정하고 클라이언트별 예외를 없앴습니다. 아래 3회 호출은 중계 프로그램을 거쳐 `tests/host_session.py`에 `initialize`로 연결한 별도 시험입니다.

2026-12-18 KST에 Codex CLI `0.178.0`가 임시 모델 세션 한 번에서 합성 데이터만으로 읽기 전용 도구를 직접 3회 호출했습니다. 기존 로그인으로 모델에 연결했고 명령 샌드박스는 읽기 전용이었습니다. 프로세스 인자로 메모리 테스트 서버를 지정했습니다. 도구 검색 후 `task_info {}`, `list_items {"region":"CA"}`, `item {"id":4}` 순으로 호출해 대기 5건, CA 1건, 4번 `g4` 80점을 확인했습니다.

프로토콜은 `2025-06-18`입니다. 클라이언트 JSON 이벤트와 종료 기록을 `--verify-pair`로 대조해 `paired=true`, `successful_calls=3`, `errors=0`을 확인했습니다. 설정 해시가 같았고 등록도 남지 않았습니다. 업무 저장소, 다른 버전과 호스트, IDE 및 클라우드 연동은 미검증입니다. 실제 자료원 연결은 0건입니다. 아래는 앞서 진행한 네트워크 차단 검사입니다.

## 2026-12-18 KST 재검증

- 두 네이티브 CLI의 Apple 서명, 개발자 팀과 프로그램 식별자를 확인했습니다. 격리 환경에서 외부 표식 파일 읽기와 쓰기, 포트 바인딩 및 루프백 연결은 거부됐습니다. 가상 작업에 5건이 들어갔습니다. 현재 도구는 설정과 예시 파일의 해시도 고정해 사용자가 수정한 파일을 제외합니다.

- Codex `0.178.0`이 프로세스 설정을 인식하고 초기화했습니다. `mcpServerStatus/list`가 관리 환경설정 동기화 중 `-32603`을 반환했습니다. 공식 `mcpServer/tool/call`에는 스레드에 설정된 서버가 필요합니다. 스레드를 시작하거나 격리를 완화하거나 도구를 호출하지 않았습니다.

- Claude Code `2.1.349` 앱 번들 경로를 별도로 확인했습니다. 임시 프로젝트를 인식하고 `pending_approval`에서 중지했습니다. 승인 및 로그인은 하지 않았습니다. 현재 스크립트는 이 서명 번들 경로도 인식합니다. Cursor Agent는 이전 도구 발견 기록만 있습니다. JavaScript 번들 출처를 독립적으로 확인하지 못해 이번에는 실행하지 않았습니다. Node 서명은 런타임만 보증합니다.

- [Google Antigravity CLI](https://antigravity.google/docs/cli/mcp/) `1.5.32`는 격리 환경에서 버전과 로컬 도움말만 확인했습니다. `agy mcp`에 설정 관리 기능은 표시됐지만 업무 도구를 직접 호출하는 명령은 보이지 않았습니다. RUNE은 로드하지 않았습니다.

## 가상 작업으로 호스트 호출 검증

1. 우선 아래 자체 검사를 실행합니다. 자체 테스트가 두 프로토콜의 클라이언트 역할을 하며 호출 없는 도구 발견, 정상 읽기, 잘못된 입력, 권한 없는 쓰기와 빈 작업 폴더를 확인합니다. 이 결과로 외부 호스트의 실제 호출을 입증할 수 없습니다.

<!-- example: observedCalls -->
```sh
python3 -I -S -B tests/offline.py -k read_only_host_session
```

2. 별도로 승인된 네트워크 차단 격리 환경에서만 검증한 클라이언트로 [테스트 서버](../tests/host_session.py)를 임시 실행하세요. Python 절대 경로와 개별 인자 `-I`, `-S`, `-B` 및 `tests/host_session.py`의 절대 경로를 사용합니다. 상태 폴더는 필요 없고 추가 인자는 거부합니다. 메모리 데이터베이스는 예시 입력 후 읽기 전용이 됩니다. 신뢰, 로그인, 결제나 영구 연결 요청이 뜨면 중단하세요.

3. 읽기 전용 도구 네 개를 확인한 후 클라이언트에서 `task_info {}`, `list_items {"region":"CA"}`, `item {"id":4}`를 호출합니다. 대기 5건, 지역 일치 1건, 4번 근거 `g4`의 점수 80을 확인하세요. 표준 입력을 정상 종료하면 표준 오류로 집계, 검증 결과와 요약값만 출력합니다. `checks_complete=true`, `errors=0`, `successful_calls=3`과 클라이언트 화면을 대조하세요. 강제 종료하면 결과가 남지 않을 수 있습니다.

4. `external_host_verified=false`는 고정됩니다. 클라이언트 이름은 자체 신고 값입니다. 수신 기록은 서버가 예상한 호출을 처리했음만 보여 줍니다. 독립 검증에서는 클라이언트 버전, 격리 환경, 반환값과 양쪽 기록을 함께 확인하세요. 로컬 경로나 대화 내용은 공개하지 마세요.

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

나중에 호스트를 사용하기로 결정하면 데이터 흐름, 비용, 승인 및 해제 방법을 확인한 뒤 별도의 빈 테스트 환경에서 가상 작업만 사용하세요. 한 번만 허용된 경우 읽기 전용 도구 4개를 확인하고 `task_info`를 한 번만 호출한 후 세션을 종료하세요. 이때 `checks_complete=false`가 정상이며 단일 호출만 기록하세요. 전체 검증은 별도 승인 후 새 세션에서 도구 목록 확인부터 시작해 `task_info`, `list_items`, `item` 순으로 호출합니다. `region=CA`로 필터링하면 80점 1건이 보여야 합니다. 버전, 범위, 실제 호출 결과를 기록하세요. 외부 에이전트는 모델 공급자에 입력을 보낼 수 있습니다. 이 단계는 현재 승인 범위 밖입니다. 경로, 원문, 인증 정보가 든 로그를 커밋하지 마세요.
