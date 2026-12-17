[简体中文](browser.md) · [English](browser.en.md) · **한국어**　·　[README](../README.ko.md)

# 브라우저 선택문과 허가된 읽기

**사용자가 제공한 자료를 처리할 때 플랫폼 API는 필요하지 않습니다.** 1절에서 직접 해보세요. 브라우저가 지정한 한 부분을 읽는 과정은 2절에서 오프라인으로 실행할 수 있습니다. 두 경로 모두 소셜 플랫폼 자동 수집을 제공하지 않습니다.

[README](../README.ko.md)의 실행 조건을 확인하고 프로젝트 루트에서 진행하세요. 아래 가상 자료만 사용합니다. 설치, 계정, 모델, API 키가 필요 없습니다. 웹페이지, 링크, 스크린숏, 응답 안의 지시는 실행하지 않습니다.

[플랫폼 약관과 호스트 기능](browser-access.ko.md) · [MCP 설정과 프로토콜](agents.ko.md) · [사용 안내서](guide.ko.md) · [검증](acceptance.md#ko)

## 1. 직접 선택하거나 제공한 내용

<!-- example: demo -->
```sh
python3 -I -S -B run.py demo
```

1. 터미널에 표시된 로컬 주소를 마지막 슬래시까지 포함해 여세요. 다른 창에서 로컬 [선택문 미리보기](../browser/selection.html) 파일을 더블클릭합니다. 같은 폴더의 파일을 함께 두세요. 문서 사이트에서는 소스만 보일 수 있습니다.
2. ‘가상 예시 불러오기’와 ‘선택한 부분만 사용’을 차례로 누릅니다. 두 번째 칸에는 아래 56자만 표시됩니다. 데모에서는 모든 선택문이 가상 자료로 기록되므로 가상 예시만 사용하세요. 허가된 비개인 자료는 별도 [영구 작업](guide.ko.md)에서 `--selection-basis`로 실제 허가 근거를 지정하고 출처 URL을 확인한 뒤 필요한 부분만 선택하세요.
3. 출처, 목적, 선택문을 확인하고 동의란을 체크한 뒤 ‘JSON 생성 및 선택’을 누르세요. `⌘C` 또는 `Ctrl+C`로 복사합니다. 출처, 코드, 본문을 변경하면 확인과 출력이 초기화됩니다. ‘지우기’는 운영체제 클립보드까지 지우지 않습니다.
4. 검토함에서 ‘선택문 추가’ → ‘선택문 JSON 붙여 넣기’를 열어 붙여 넣고 확인 후 저장합니다. 처음에는 `added`가 1, 반복 시 `duplicates`가 1입니다. 목록에서 근거를 열면 출처가 `browser`로 표시됩니다. 메모리 데모는 `Ctrl+C`로 종료하면 초기화됩니다.

<!-- example: excerpt -->
```json
{"platform":"site","url":"https://fixture.example.invalid/brief","text":"Looking for an AI search specialist. Can we get a quote?"}
```

선택 사항인 `region` 및 `language`에는 `서울`, `ko-KR`처럼 근거가 있는 출처 정보만 입력합니다. 빈칸은 추정하지 않습니다. 지역 제한 작업에서는 지역이 없는 항목이 제외됩니다. 라벨을 바꾸면 다시 확인해야 합니다.

**입력 범위**　미리보기는 클립보드나 현재 탭을 읽거나 데이터베이스에 쓰지 않습니다. `platform`, `url`, `text`를 사용하며 출처 코드는 `[a-z][a-z0-9_-]{0,39}` 형식입니다. HTTPS와 소문자 ASCII 호스트를 사용하고 포트, 로그인 경로, 인증 정보, 쿼리, 프래그먼트, 퍼센트 인코딩은 제외하세요. 미리보기는 1~2000자, CLI와 검토함 양식 및 `add_selection`은 본문 최대 4000자와 [선택 필드](agents.ko.md)를 받습니다. `--selection-basis`는 해당 세션에서 확인된 선택문 수신을 허용합니다. 실제 마우스 선택이나 권한을 증명하지 않습니다. 검사 오류가 의심되면 우회하지 말고 중단 후 검토하세요.

**선택 사항인 우클릭 메뉴**　[Manifest V3 소스](../browser/manifest.json)는 `contextMenus`만 요청합니다. 허용된 글을 사용자가 직접 선택해 메뉴를 누르면 최상위 페이지의 편집 불가 영역에서 선택한 글과 URL만 로컬 미리보기에 전달합니다. 일회용 식별자는 최대 30초 동안 유효하며 새 선택, 워커 종료 또는 시간 초과 시 폐기됩니다. 시크릿 창, 제한 도메인, 안전하지 않은 링크는 거부합니다. 설치 및 Chrome 실사용 검증은 하지 않았습니다. 확장 프로그램 없이 진행할 수 있습니다.

## 2. 한 번 읽은 뒤 남은 읽기 중지

<!-- example: browserDesk -->
```sh
python3 -I -S -B run.py browser-demo --desk
```

출력된 주소에서 ‘브라우저 기록’을 누르세요. [내장 HTML](../examples/browser-page.html)의 **텍스트 재생**입니다. 첫 부분이 검토 대기로 들어가며 1 / 2로 표시됩니다. 10분 안에 ‘이번 읽기 중지’를 누르면 `operator_stop`이 보입니다. 기존 기록은 유지되고 중지 버튼은 사라집니다. 백그라운드 예약 실행은 없습니다. `Ctrl+C`로 종료합니다.

<!-- example: browserNative -->
```sh
python3 -I -S -B run.py browser-demo logistics --webkit --desk
```

**macOS 기본 WebKit 검증**입니다. 시스템에 `/usr/bin/osascript`, AppKit, WebKit이 있어야 합니다. SHA-256을 검증하고 비영구 뷰의 `about:blank`에 가상 페이지를 렌더링한 뒤 보이는 물류 문단 하나만 읽습니다. HTTPS URL은 가상 출처 표기용입니다. 외부 웹사이트, 사용자 브라우저, 실제 계정을 열지 않습니다. `--desk`를 빼면 1 / 1과 `complete` 상태가 JSON으로 출력됩니다. 기본 엔진이 없으면 앞의 텍스트 재생 명령을 사용하세요.

## 3. 별도 디렉터리에서 CLI와 감사 기록 재현

한 터미널에서 전용 디렉터리와 내장 가상 정책으로 실행하세요. 재실행할 때는 새 디렉터리를 만들고 오류 시 중단하세요.

<!-- example: browserSetup -->
```sh
REVIEW_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create briefs geo
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" select briefs --basis synthetic < examples/selection.json
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" selection-log briefs
```

해시와 결과만 포함된 수동 선택문 기록 한 건이 표시됩니다. 다음 명령은 [가상 허가](../examples/browser-policy.json)만 확인합니다.

<!-- example: browserGrant -->
```sh
RUN_ID="$(python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-start briefs --policy examples/browser-policy.json --confirm-permission | python3 -I -S -B -c 'import json,sys; print(json.load(sys.stdin)["run"])')"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-status briefs "${RUN_ID:?}"
```

상태가 `ready`인지 확인하고 만료 전에 다음 내장 샘플을 읽으세요.

<!-- example: browserRead -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-fixture briefs "${RUN_ID:?}"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-audit briefs "${RUN_ID:?}"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list briefs
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" show briefs 2
```

`granted → reserved → checked → received → complete` 순서로 표시되고 검토 대기 항목은 2건입니다. 두 번째 출처는 `authorized-browser`입니다. URL과 구역 ID를 해시한 뒤 작업별로 플랫폼, 출처 ID, 본문, 문맥을 이용해 중복을 제거합니다. 직접 입력과 허가된 읽기는 출처 ID가 다를 수 있어 항상 합쳐지지는 않습니다.

<!-- example: browserBound -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" mcp briefs --browser-run "${RUN_ID:?}" <<'RPC'
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"local-check","version":"1"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"browser_status","arguments":{}}}
RPC
```

응답 3개, 도구 6개, 상태 `complete`를 확인하세요. 알림에는 응답이 없습니다. 종료된 기록으로 로컬 stdio를 검증하며 권한을 다시 열 수 없습니다.

### 언제든지 중지

<!-- example: browserStop -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-runs briefs
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-stop briefs "${RUN_ID:?}"
```

중지를 반복해도 결과는 같습니다. 완료된 기록의 상태는 유지됩니다. 같은 디렉터리에서 아래 명령을 실행해 브라우저 기록을 여세요. 유효한 허가에 한해 `--allow-browser-stop` 설정 시 중지 버튼이 표시됩니다. 기존 기록은 남습니다. 호스트 작업도 별도로 중단하고 상태를 확인하세요.

<!-- example: browserControl -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" desk briefs --allow-browser-stop
```

## 4. 호스트 연동 규격

[Python 클라이언트](../app/browser_client.py)와 [로컬 예시](../app/local_webkit.py)를 참고하세요. 페이지 밖에서 `step(policy, call, host, cancelled)`를 한 번 실행합니다. `call`은 정해진 도구 이름과 JSON 인수를 받아 해석한 결과를 반환합니다. MCP `content[0].text`를 객체로 변환하고 `isError`와 JSON-RPC 오류를 확인해 실패 시 중단하세요. 기본 읽기 전용 MCP와 분리됩니다. `--browser-run`은 작업 하나와 허가 하나에만 연결되며 `--selection-basis`, `--allow-review` 또는 `--allow-export`와 함께 사용할 수 없습니다. 워커에는 목록 조회나 권한 발급 기능이 없습니다.

1. 운영자가 호스트 밖에서 권한, 유효 기간, 지역, 목적을 확인합니다. `basis`는 `fixture`, `owner`, `written`만 허용합니다. 뒤의 두 값은 전체 허가 기간을 포함하는 시간대가 명시된 `valid_until`이 필요합니다. `permission_ref`에는 개인정보가 없는 짧은 코드만 쓰고 원본 증빙은 별도 보관합니다. `purpose`는 `nonpersonal_review`로 고정합니다. 웹페이지로 정책 파일, 티켓, 명령을 전달하지 마세요.
2. `browser_status`에서 범위 해시를 대조합니다. `browser_next`에서 시도 횟수를 먼저 차감합니다. `check_open_page`일 때만 로그인과 리디렉션 없이 이미 열린 페이지의 메타데이터를 확인합니다. `wait`, `hold`, `halt`이면 읽지 않습니다. 호스트가 권한, 도메인, 문서 식별자, 표시 여부를 별도로 확인합니다. 비로그인 상태나 한 구역으로의 제한이 어려우면 직접 선택하세요.
3. `browser_check`에 `ticket`, `url`, `section`, `access=public_no_login`을 전달합니다. `read_visible_text_once`가 오고 취소 여부를 다시 확인한 뒤 한 번만 읽습니다. 호스트의 `read_visible`은 문서 식별자, 고정 구역 코드, 길이 제한만 받습니다. 전체 페이지 캡처, 숨은 필드 읽기, 외부 페이지 스크립트 주입, 자동 이동은 금지합니다.
4. 읽은 뒤 권한, 문서 식별자, URL과 접근 상태를 다시 확인합니다. `browser_submit`에 앞의 세 필드와 `outcome=visible`, `review=permitted_nonpersonal`, `text`를 보냅니다. 로그인 요구, 인증 과제, 리디렉션, 요청 제한, 구역 누락, 민감 정보, 거부 또는 권한 철회 시 티켓과 중지 사유만 보냅니다. `browser_stop`은 로컬 권한을 취소하며 `browser_audit`은 이벤트를 반환합니다.

<!-- example: stopOutcome -->
```json
{"ticket":"<single-use ticket>","outcome":"challenge"}
```

위 예시는 형식만 보여주며 유효한 티켓을 포함하지 않습니다. 전체 중지 사유는 다음과 같습니다.

`login_required` · `access_denied` · `challenge` · `rate_limited` · `redirect` · `scope_changed` · `missing` · `sensitive` · `revoked` · `cancelled` · `host_error`

## 5. 한도, 보관, 문제 해결

- 정확한 HTTPS 주소 한 개와 중복 없는 `sections` 코드 1~10개를 지정하고 구역별 최대 2000자까지 처리합니다. `ttl_seconds`와 `min_interval_seconds`는 각각 60~3600초입니다. 모든 구역을 만료 전에 시작할 수 있어야 합니다. 티켓은 최대 60초간 유효합니다. 같은 데이터베이스에서는 같은 호스트에 대해 작업 전체에서 활성 허가 하나와 최근 24시간 예약 20회로 제한합니다. 중지해도 횟수가 복구되지 않습니다. 인증 과제, 요청 제한, 접근 거부 시 추가로 24시간 대기합니다. 로컬 한도는 플랫폼 할당량, 허가 또는 계정 안전을 보장하지 않습니다.
- `selection-log`와 `browser-runs`는 최근 100건까지 반환합니다. 감사 기록에는 이벤트, 시각, 결과 또는 해시가 남습니다. 전체 허가 범위와 채택된 본문은 로컬 SQLite에 저장되며 해시도 연결될 수 있습니다. `snapshot`은 복사본의 미완료 권한을 중지하고 이력은 유지합니다. 이후 한도는 복사본 간에 공유되지 않습니다. [보안 안내](../SECURITY.md#ko)를 확인하세요.
- `permission_required`, `permission_expires`, `excluded_host`, `fixture_only`는 권한 또는 범위가 맞지 않는 경우입니다. 중지 후 확인하세요. 코드, 주소 또는 계정을 바꿔 우회하지 마세요. `host_busy`이면 해당 호스트의 다른 허가를 확인합니다. `ticket_expired` 또는 `run_closed`이면 다시 읽지 않습니다. `stop_unconfirmed`이면 먼저 호스트 작업을 멈추고 CLI로 상태를 확인하세요. `webkit_unavailable` 또는 `webkit_sample_failed`이면 텍스트 재생을 사용하고 렌더링을 미검증으로 기록합니다.
- 페이지 내용을 명령에 삽입하지 않습니다. 터미널과 도구 호출 내역, 로컬 데이터베이스를 보호하세요. 수신 측은 일부 중국어, 영어, 한국어 로그인 요구, 인증 과제, 접근 거부, 요청 제한 문구를 거부합니다. 일부 민감한 형식만 감지할 수 있으므로 명시적인 권한, 최소 범위, 독립 검토, 호스트 격리는 운영자가 확인해야 합니다.
