[简体中文](README.md) · [English](README.en.md) · **한국어**

# <img src="docs/media/rune.svg" width="40" height="40" alt=""> RUNE — Reach Users, No Exceptions

**개발 버전 0.2.0-dev.20261219, 아직 미배포.** 아래의 새 기능에는 이 소스가 필요합니다. 공개 `v0.1.0` 태그에는 이번 변경이 없습니다.

**브라우저, CLI, MCP로 사용하는 로컬 문의 검토 도구입니다.** 사용 허가를 받은 문의를 가져오면 RUNE이 중복과 일치 이유를 표시합니다. 원문을 확인하고 검토 후 승인한 항목을 내보낼 수 있습니다.

**Python 표준 라이브러리 · 로컬 SQLite · 계정이나 API 키 불필요**　GEO와 국제 물류 예시를 사용하거나 업종, 지역 및 키워드를 직접 지정하세요. 예시 데이터는 모두 가상입니다. 실제 플랫폼과 브라우저 에이전트 연동은 향후 과제입니다. 외부에 메시지를 보내지 않습니다.

**[GPL-3.0-only](LICENSE)**　전체 소스와 모든 어댑터를 무료로 사용할 수 있습니다. 외부 API, 모델 및 호스팅에는 비용이나 승인이 필요할 수 있습니다. [비용과 권한](docs/costs.ko.md)을 참고하세요.

[빠른 시작](#빠른-시작) · [양식과 철회](#forms) · [고객 문의 티켓](#tickets) · [브라우저 입력](#browser) · [CLI 실습](#cli-실습) · [사용 설명서](docs/guide.ko.md) · [에이전트 연동](#에이전트-연동) · [검증 및 문제 해결](#검증-및-문제-해결) · [기여 및 라이선스](#기여-및-라이선스) · [장기 목표와 공개 조건](docs/milestones.ko.md) · [기능 및 이미지별 구현 범위](docs/coverage.ko.md)

## 빠른 시작

SQLite가 포함된 Python 3.9 이상과 POSIX 환경이 필요합니다. macOS에서 검증했습니다. [소스 ZIP](https://github.com/Eric-s-dev/RUNE/archive/refs/heads/work/offline-intake.zip)을 받아 압축을 푼 폴더로 이동하거나 새 디렉터리에 복제하세요. 데모는 네트워크 연결이나 의존성 설치 없이 실행됩니다.

**버전 안내**　아래 복제 명령과 다운로드는 `work/offline-intake`를 가리킵니다. 기본 브랜치에는 이전 버전이 있습니다. 아래 `intake-demo`와 `doctor` 명령은 0.2.0-dev.20261219 개발 소스에서 실행하세요. `python3 -I -S -B run.py --version`으로 확인할 수 있습니다.

이전 개발 스냅샷 여러 개가 `0.2.0`을 공유합니다. 티켓 DB를 열기 전에 `python3 -I -S -B run.py intake --help`에서 `--kind {form,support}`가 있는지 확인하세요. `python3 -I -S -B run.py sources`를 실행해 `local_intake.schema`가 `rune.intake.v1`인지 확인하세요. 하나라도 없으면 중지하고 저장소와 백업을 보존한 뒤 두 기능이 모두 있는 소스를 사용하세요.

**데이터 관리**　`local_lifecycle.schema`가 `rune.lifecycle.v1`인지 확인하세요. [작업자, 감사, 만료 및 삭제](docs/lifecycle.ko.md)에는 읽기 전용 미리보기가 있습니다. 철회해도 원문은 남으며 삭제에는 별도 확인이 필요합니다.

<!-- example: clone -->
```sh
git clone --branch work/offline-intake --single-branch https://github.com/Eric-s-dev/RUNE.git
cd RUNE
```

<a name="forms"></a>
### 새 기능 · 양식 가져오기와 철회 실습

<!-- example: intakeDemo -->
```sh
python3 -I -S -B run.py intake-demo
```

터미널에 표시된 전체 주소를 열고 **문의 양식**을 미리 봅니다. 13행 중 4건 추가, 1건 중복, 8건 제외입니다. 7행의 거절을 확인하고 저장한 뒤 검토 목록에서 80점인 `CA` 항목을 승인합니다. **철회 목록**을 미리 보고 적용하면 3건이 남고 승인은 0건입니다. `Ctrl+C`로 종료하면 초기화됩니다. [화면과 따라 하기](docs/intake.ko.md#desk) 및 [파일과 붙여넣기](docs/intake.ko.md#file)를 참고하세요.

<a name="tickets"></a>
### 티켓이 바뀌면 승인 내역은 어떻게 될까요?

<!-- example: supportDemo -->
```sh
python3 -I -S -B run.py intake-demo --kind support
```

**티켓 처음 가져오기**를 선택하세요. 15행을 티켓 10건으로 묶으며 3건이 일치합니다. #1을 확인하고 승인한 뒤 두 번째 파일을 미리 봅니다. 교체를 확인하면 이전 버전은 제외되고 #4가 다시 검토 대기 상태가 됩니다. #4를 승인하고 세 번째 파일의 철회를 확인하면 목록은 2건, 승인 내역은 0건입니다. `Ctrl+C`로 종료합니다. [실습, 형식과 문제 해결](docs/support.ko.md)을 참고하세요.

<a name="guided"></a>
### 빈 목록에서 시작하기

프로젝트 루트에서 실행하세요. 안내 모드는 동봉한 가상 입력 12건만 사용합니다. 저장된 작업이나 웹 페이지를 읽지 않습니다.

<!-- example: guided -->
```sh
python3 -I -S -B run.py demo --guided
```

1. 터미널에 표시된 `http://127.0.0.1` 주소를 무작위 경로와 마지막 `/`까지 포함해 엽니다. 한국어를 선택하고 **항목별 미리보기**를 눌러 점수와 중복 및 제외 사유를 확인하세요. 목록은 아직 비어 있습니다.
2. **가져오기 확인**을 누르면 신규 5건, 중복 1건, 제외 6건입니다. **데모 계속하기**, **같은 자료 다시 가져오기**를 차례로 누르세요. 이번에는 신규 0건, 중복 6건, 제외 6건입니다. 2번과 12번 입력은 같아서 다시 가져올 때 모두 기존 기록과 일치합니다.
3. **데모 계속하기**와 **#4 근거 보기**를 누릅니다. 출처 `g4`의 원문, 맥락과 80점의 근거를 확인하세요. 승인하려면 **#4 승인하기**를 누릅니다. 로컬 검토 상태만 변경됩니다.
4. **승인 내역 내보내기**를 눌러 1건인지 확인하세요. JSON 또는 CSV를 내려받아 `source_id`와 `score`를 확인하세요. 현재 페이지를 별도로 저장하면 대기 항목도 포함될 수 있습니다. `Ctrl+C`로 종료하면 데모가 초기화되고 다운로드한 파일은 남습니다.

새 세션에서 `python3 -I -S -B run.py demo logistics --guided`로 물류 규칙을 확인하세요. 첫 실행은 신규 3건, 중복 0건, 제외 9건이고 다음은 신규 0건, 중복 3건, 제외 9건입니다. `l3`의 100점을 확인하세요. 옵션과 미리보기 만료 시 조치는 [설명서](docs/guide.ko.md#guided)를 참고하세요.

### 가져온 목록 바로 열기

`run.py`가 있는 디렉터리에서 다음 명령을 실행합니다. macOS에서는 [Demo.command](Demo.command)를 더블 클릭해도 됩니다. 이 파일은 `/usr/bin/python3`를 사용합니다.

<!-- example: demo -->
```sh
python3 -I -S -B run.py demo
```

1. 터미널에 표시된 `http://127.0.0.1` 주소 전체를 브라우저에 붙여 넣습니다. 임의 포트와 경로, 마지막 `/`까지 포함합니다. 브라우저는 자동으로 열리지 않습니다. 기본 언어는 중국어 간체입니다. 오른쪽 위에서 **한국어**를 선택하세요.
2. **지역**에 `CA`를 입력하고 **조회 / 새로고침**을 누른 뒤 **보기**를 선택합니다. **80점**인 문의 한 건이 표시됩니다.
3. 목록으로 돌아가 해당 행을 선택합니다. 표 아래에서 **대기**(`pending`)를 **승인**(`approved`)으로 바꾸고 **선택 항목 검토**를 누릅니다. 결과 화면에서 **목록으로 돌아가기**를 선택합니다. 전체 5건 중 대기 건수가 4건으로 줄어듭니다. 승인하면 로컬 기록만 바뀝니다.
4. **승인** 탭에서 **승인 내역 내보내기**를 선택합니다. 전체 페이지에서 1건인지 확인하고 JSON 또는 CSV를 저장합니다. 원문은 근거 화면에서 확인하세요. 내려받는 요약에는 본문 앞 240자까지 포함됩니다.
5. `Ctrl+C`로 서버를 종료합니다. 메모리에 저장된 데모 데이터는 종료하면 초기화됩니다. 브라우저로 내려받은 요약 파일은 그대로 남습니다.

![가상 문의 5건의 키워드, 점수, 검토 상태가 표시된 한국어 화면](docs/media/desk-ko.png)

**왜 80점일까요?** [예시 g4](examples/demo.json)의 본문은 “Could we get a quote?” 한 문장입니다. `quote`에서 견적 요청 의도가 확인되어 50점, 관련 글에 `AI search`가 있어 사업과의 관련성에 30점이 더해집니다. 고정 데모는 주제 없는 견적 문의를 제외합니다. 새 작업은 별도 확인 목록에 보관합니다. 점수는 검토 순서를 정하는 데 쓰이며 계약 성사 확률을 나타내지 않습니다.

물류 규칙은 “请报价”(견적을 주세요)와 “申请报价流程已完成”(견적 신청 절차가 끝났습니다)을 구분합니다. 겹치는 표현을 `intent_ignore`로 처리하는 방법은 [점수 설명](docs/guide.ko.md#scoring)을 참고하세요.

같은 입력 12건에 다른 기준을 적용해 볼 수도 있습니다. 앞서 실행한 데모를 종료하고 국제 물류 데모를 시작합니다.

<!-- example: logistics -->
```sh
python3 -I -S -B run.py demo logistics
```

| 분류 기준 | 입력 | 신규 | 중복 | 필터로 제외 |
| --- | ---: | ---: | ---: | ---: |
| 생성형 엔진 최적화(GEO) | 12 | 5 | 1 | 6 |
| 국제 물류 | 12 | 3 | 0 | 9 |

각 작업에서 필터를 먼저 적용한 뒤 중복을 검사합니다. 표의 수치는 예시 자료에만 해당합니다. 화면 언어는 중국어 간체, 영어, 한국어 중에서 선택할 수 있습니다. 바꿔도 적용된 필터와 원문은 유지됩니다. 제출하지 않은 입력은 사라집니다.

<a name="channels"></a>
## 11개 채널 오프라인 체험

[양식과 상담 실습](docs/channels.ko.md#rehearse)은 업종 두 가지와 가상 경로 7개를 사용합니다. 예상 결과는 `business_runs=14`입니다. 플랫폼 연결 없이 중복 수신, 검토, 철회, 삭제와 재전송을 확인합니다.

<!-- example: rehearse -->
```sh
python3 -I -S -B run.py rehearse all
```

<!-- example: channelDemo -->
```sh
python3 -I -S -B run.py demo geo --channel all
```

새로 출력된 로컬 주소를 열고 **채널 예시**를 선택하세요. **플랫폼 11개, 오프라인 연동 규격 15개, 실제 연결 0개**를 확인할 수 있습니다. 8개 채널의 내장 예시에서 중복을 제거한 16건 중 GEO 규칙에 맞는 항목은 8건입니다. TikTok을 누르면 양식의 열을 연결한 가상 문의 1건이 보입니다. `Ctrl+C`로 종료하세요.

샤오홍슈, 위챗, 더우인, 콰이쇼우, TikTok, Facebook, Instagram, Threads는 가상 예시를 검토할 수 있습니다. YouTube, X, Reddit과 두 동영상 목록은 격리 검증만 합니다. `contract`로 직접 만든 가상 응답을 검사하고 CLI나 MCP에서 `sources`로 지원 범위를 확인하세요. 실제 권한이나 영업 성과는 검증하지 않았습니다. [재현과 확장 안내](docs/channels.ko.md), [권한·지역·할당량 자료(중국어)](docs/roadmap.md)를 참고하세요.

**기관 구매 수요**　[TED 조달 공고 제목을 오프라인으로 가져와](docs/open-data.ko.md) 공고 번호, 날짜, 분류를 확인하고 업무 규칙에 따라 검토할 수 있습니다. XML 경로는 가상 파일로만 확인했습니다.

**[제한된 공개 제목 확인](docs/title-bridge.ko.md)**　선택형 macOS 도구입니다. 익명 조회 한 번에서 `access_denied`가 반환되어 가져온 항목이 없었습니다. 루프백 가상 자료만 성공했습니다.

별도의 [TED 분류 검색](docs/ted-search.ko.md)에서 요청 미리보기와 가상 실습을 제공합니다. 실제 응답 한 건이 로컬 분류 검사에서 중단되어 가져오지 않았습니다. 기본 프로그램은 오프라인이며 별도 확인 후 공개 결과 한 건만 요청할 수 있습니다.

[Instagram 소유 미디어 댓글](docs/connect-instagram.ko.md)과 [YouTube 공개 영상 확인](docs/connect-youtube.ko.md)은 별도 터미널 명령으로 구현했으며 실제 검증 전입니다. 본인 확인 후에만 읽습니다. 모델에 인증 정보를 제공하지 마세요.

<a name="browser"></a>
## 브라우저 선택문과 권한 실습

로컬 [선택문 미리보기](browser/selection.html)에서 가상 예시를 불러와 범위를 확인하고 JSON을 검토함에 직접 복사하세요. 확장 프로그램은 필요 없습니다. 허가된 읽기를 중지하려면 다음 실습을 실행하세요.

<!-- example: browserDesk -->
```sh
python3 -I -S -B run.py browser-demo --desk
```

터미널의 로컬 주소를 열고 ‘브라우저 기록’을 누르세요. 첫 부분은 고정 HTML 텍스트 재생 결과입니다. 10분 안에 ‘이번 읽기 중지’를 눌러 `operator_stop`을 확인합니다. macOS에서는 `--webkit`으로 같은 가상 페이지를 렌더링할 수 있습니다. 온라인 자동 수집은 하지 않습니다. [전체 실습 및 인터페이스](docs/browser.ko.md) · [11개 플랫폼과 호스트 검토](docs/browser-access.ko.md)

## 사전 조건과 설치

`app/`, `browser/`, `examples/`, `profiles.json`, `LICENSE`, `NOTICE`의 상대 경로를 유지하세요. 설치 스크립트나 `pip`가 필요하지 않습니다. 프로젝트 루트에서 실행 환경, 버전과 오프라인 상태를 확인하세요.

<!-- example: preflight -->
```sh
python3 -I -S -B -c 'import sqlite3, ssl, sys, xml.etree.ElementTree; print(sys.version.split()[0], sqlite3.sqlite_version)'
python3 -I -S -B run.py --help
python3 -I -S -B run.py --version
python3 -I -S -B run.py sources
```

- macOS, Python 3.9.6, SQLite 3.51.0에서 확인했습니다. `sqlite3`, `ssl`, XML 모듈이 포함된 최신 보안 업데이트 적용 Python 3을 사용하세요. 다른 인터프리터 버전과 운영체제에서는 검증하지 않았습니다. 데이터를 디스크에 저장할 때 POSIX 소유권과 디렉터리 권한을 검사합니다.
- 예시 명령은 zsh 또는 Bash, `mktemp`, UTF-8 터미널을 사용합니다. 브라우저 모드에서는 로컬 루프백 포트에 접근할 수 있어야 합니다. 명령줄 조회에는 브라우저가 필요하지 않습니다.
- 첫 명령은 Python과 SQLite 버전을 출력합니다. 도움말에 `demo`와 `mcp`가 있고 `sources`에 `network: false`와 `connected: []`가 표시되는지 확인합니다. `access`에 `project_fee: 0`과 `platform_paywall: false`가 있는지 확인하세요. 문제가 있으면 [문제 해결](docs/guide.ko.md#troubleshooting)을 참고하세요.

## CLI 실습

**자체 양식**　[허가된 비개인 문의](docs/intake.ko.md)를 CSV, TSV 또는 JSON으로 연결합니다. `intake`는 행별 허가, 중복 여부와 점수를 미리 보여 줍니다. 확인 후에만 저장됩니다. 철회하면 같은 출처와 번호의 모든 버전이 숨겨지며 SQLite에 원문은 남습니다.

**고객 문의 티켓**　`intake --kind support`로 [운영자가 제공한 전체 티켓 요약](docs/support.ko.md#cli)을 읽습니다. 허가된 고객 발화만 채점합니다. 수정본의 내용이 바뀌면 교체를 별도로 확인합니다. 이후 내보내기에서 이전 버전을 제외하고 SQLite에는 근거가 남습니다.

데모와 분리된 작업을 만들어 디스크에 저장합니다. 아래 명령을 **같은 터미널에서 순서대로** 실행하세요. `REVIEW_DIR`은 프로젝트 아래 새로 만든 개인용 디렉터리입니다. 다른 터미널에서 이어서 작업하려면 출력된 경로를 보관하세요. `${REVIEW_DIR:?}`는 변수가 비어 있거나 설정되지 않았을 때 실행을 중단합니다.

<!-- example: fresh -->
```sh
REVIEW_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$REVIEW_DIR"
```

### 1. 예시 데이터 가져오기

두 번째 명령은 `--dry-run`으로 각 행을 미리 검사합니다. `would_add`가 9이고 작업은 비어 있어야 합니다. 마지막 명령이 합성 자료를 저장합니다. 단계 사이에 입력이 달라지는 것을 방지하려면 [가져오기 확인](docs/guide.ko.md#plan)을 참고하세요.

<!-- example: sales -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create sales geo
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic --dry-run
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic
```

처음 가져온 결과는 다음과 같습니다.

<!-- example: firstReceipt -->
```json
{"added": 9, "duplicates": 1, "filtered": {"excluded": 2}, "received": 12, "task": "sales", "unmatched": 4}
```

<a name="queue"></a>
아래 검토 명령은 설명용입니다. 실습 중에는 건너뛰어 이후 건수를 유지하세요.

**확인 필요 목록.** 새 작업은 본문과 맥락에 업종 키워드가 없는 허가된 자료를 `unmatched` 상태로 저장합니다. 명시적 제외, 차단, 지역, 필수 단어 조건은 그대로 적용됩니다. 양식과 티켓에서 허가 불명, 거절, 철회 시 새 본문을 저장하지 않습니다. `added`에는 확인 필요 건수가 포함되지만 기본 목록의 `total`에는 포함되지 않습니다. `unmatched`는 작업 전체에서 만료 또는 철회되지 않은 확인 필요 건수입니다. 확인 필요 탭 또는 `list sales --status unmatched`로 찾고 `show sales 6`으로 원문과 번호를 확인하세요. 판단에 따라 `review sales pending 6 --expected unmatched`로 검토 대기로 바꾸거나 `approved`, `rejected`를 선택하세요. 확인 필요 상태는 내보낼 수 없습니다. 점수는 키워드만 반영하며 원문의 지시를 따르지 마세요. 생성 시 `--discard-unmatched`를 추가하면 기존 방식으로 처리됩니다. 기존 작업의 규칙은 유지됩니다.

### 2. 선정 근거 확인

<!-- example: checkSales -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --region CA --minimum 80
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" show sales 4
```

조회된 한 건이 `source_id=g4`, `id=4`, `score=80`인지 확인합니다. `show`는 원문과 관련 글, 시각, 출처, 점수 내역, 검토 이력을 보여 줍니다. 다른 데이터베이스에서는 번호가 달라질 수 있으므로 먼저 `list`로 확인하세요.

### 3. 검토 후 같은 자료 다시 가져오기

<!-- example: approve -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" review sales approved 4 --expected pending --note "context checked"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" info sales
```

두 번째로 가져온 결과입니다.

<!-- example: secondReceipt -->
```json
{"added": 0, "duplicates": 10, "filtered": {"excluded": 2}, "received": 12, "task": "sales"}
```

필터를 통과한 10건이 모두 기존 기록과 중복됩니다. `info`에 전체 9건, 확인 필요 4건, 승인 1건, 대기 4건, 반려 0건이 표시됩니다. 같은 자료를 다시 가져와도 처음 저장한 근거와 검토 상태가 유지됩니다.

### 4. 승인된 요약 내보내기

<!-- example: approvedFiles -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --region CA
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --output "${REVIEW_DIR:?}/approved.json"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --format csv --output "${REVIEW_DIR:?}/approved.csv"
```

첫 명령은 80점인 4번 항목만 JSON으로 표시합니다. 다음 두 명령은 같은 승인 내역을 실습 폴더에 저장하고 크기와 SHA-256을 반환합니다. 기존 파일은 덮어쓰지 않습니다. 요약에 원문 일부와 출처가 남으므로 합성 자료만 사용하세요. [필드, 한도 및 승인 철회](docs/guide.ko.md#export)

### 5. 같은 작업을 브라우저에서 열기

이 명령은 페이지 전체 내보내기를 켜며 SQLite는 읽기 전용입니다. **승인**에서 **승인 내역 내보내기**를 선택하세요.

<!-- example: desk -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" desk sales --allow-export
```

`desk`는 기본적으로 읽기 전용입니다. `Ctrl+C`로 종료해도 `REVIEW_DIR`에 `local.sqlite`가 남습니다. 일반 작업에서 `--state`를 생략하면 `.state/local.sqlite`를 사용합니다. 데이터베이스가 암호화되지 않으므로 신뢰할 수 있는 단일 사용자 환경에서만 사용하세요.

[사용 설명서](docs/guide.ko.md)에서 업종별 설정, CSV와 JSON, 선택한 텍스트, 로컬 RSS와 Atom 파일, 페이지 이동, 일괄 검토, 충돌 처리, [`snapshot`으로 전체 백업하기](docs/guide.ko.md#storage)를 다룹니다.

## 에이전트 연동

먼저 [로컬 자가 검사](docs/host-tests.ko.md#doctor)를 진행합니다. 임시 가상 작업으로 CLI와 MCP 두 버전의 결과를 대조하고 검토 쓰기가 거부되는지 확인합니다. `ok`와 `unchanged`는 참, `external_hosts_tested`는 거짓이어야 합니다.

[MCP](docs/host-tests.ko.md#observe) · 2026-12-18 KST에 Codex CLI `0.178.0`가 임시 모델 세션 한 번에서 합성 데이터만으로 읽기 전용 도구를 직접 3회 호출했습니다.

[양쪽 결과 대조](docs/host-tests.ko.md#pair)로 프로토콜 5개 버전에서 읽기 전용 호출 15건을 확인합니다. 두 프로세스 모두 RUNE에 포함되어 있어 `external_hosts_tested=false`가 정상입니다.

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

`preview`는 로컬 절대 경로가 포함된 설정 예시를 터미널에 출력합니다. 호스트 설정은 변경하지 않으며 실제 연결 여부도 확인하지 않습니다. 출력 내용은 공개하지 마세요.

기존 DB와 작업을 확인한 뒤 기본 읽기 전용 설정을 출력합니다. `--name sales_ro`로 서비스를 구분하세요. 검토, 내보내기, 선택문과 맥락 옵션은 [도구 안내](docs/agents.ko.md)를 확인하세요.

**여러 작업을 위한 MCP.** `python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview generic`으로 작업 공간 설정을 출력하거나 `preview generic` 대신 `mcp`로 실행합니다. DB가 없어도 `list_tasks`부터 호출하세요. 기본적으로 이 저장소의 모든 작업을 읽을 수 있습니다. 한 작업만 허용하려면 `mcp sales`를 사용하세요. `--allow-create`와 `--import-basis synthetic`은 각각 작업 생성과 일반 일괄 가져오기를 허용합니다. 이 근거는 합성 실습 전용입니다. [권한 및 적용 확인](docs/agents.ko.md#workspace)을 참고하세요.

| 방식 | 구현 범위 | 검증 범위 |
| --- | --- | --- |
| CLI와 브라우저 | 가져오기, 검색, 근거 확인, 검토 이력, 현재 페이지 요약 및 승인 내역 내보내기 | 로컬 프로세스, HTTP, WebKit 양식 제출과 화면 배치를 확인했습니다. 다운로드는 HTTP 응답을 확인했고 다른 브라우저 엔진은 미검증입니다 |
| MCP stdio | 작업 하나 또는 작업 공간. 기본 읽기 전용이며 선택문 추가, 검토, 내보내기 권한을 별도로 설정 | [CLI 3종 테스트](docs/host-tests.ko.md)에서 Cursor Agent가 읽기 전용 도구 4개를 발견했습니다. Codex CLI 합성 조회 3회 완료, 구독 요금 미검증 |
| [Skill](skills/local-review/SKILL.md)과 플러그인 | 작업 지침과 호스트별 설정 미리보기 | [개발판 플러그인](docs/agents.ko.md#plugins)에 스킬 포함, 미배포. [텐센트 코딩 CLI, IDE 및 업무용 데스크톱](docs/agents.ko.md#tencent)은 설정 참고용이며 실제 연동 미검증 |
| 자료 출처 | 로컬 파일과 사용자가 직접 선택한 허가된 발췌문 | 기본 프로그램에 소셜 플랫폼 연결, 온라인 수집, 실시간 모니터링, 계정 로그인, 자동 반응과 메시지 전송 기능 없음 |

[MCP 오프라인 점검](docs/guide.ko.md#mcp)과 [호스트별 설정표](docs/agents.ko.md)를 참고하세요. 호스트가 도구 결과를 모델에 전달할 수 있습니다. 로컬에서만 검토하려면 CLI나 브라우저 화면을 이용하세요.

## 검증 및 문제 해결

**먼저 빠른 검사를 실행하세요.** 소스 루트에서 아래 명령을 실행하면 14개 묶음에서 73개를 검사합니다. 마지막 줄이 `OK`로 시작하는지 확인하세요. 로컬 ZIP을 풀면 Git 이력 없이도 실행할 수 있습니다.

<!-- example: quickCheck -->
```sh
python3 -I -S -B verify.py
```

에이전트용 요약은 `--json`, 전체 검사는 `--full` 옵션으로 실행합니다. 함께 사용할 수 있습니다. `ok`와 `skipped`를 모두 확인하세요. 건너뛴 항목은 검증되지 않았습니다. 실패한 첫 묶음에서 멈추면 아래에서 해당 명령만 실행해 원인을 확인합니다. 합성 입력과 로컬 루프백을 사용하며 코딩 호스트를 시작하지 않습니다.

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

열네 개 테스트 묶음은 업무 규칙과 프로토콜, 독립 프로세스, 채널 연동 규격, 브라우저, 데이터 출처 범위, 내보내기, 양식 권한, 티켓 수정, 보관과 삭제, 공개 제목 확인 제한, 조달 검색 규격, 오프라인 커넥터, 문서 예시를 검사합니다. 각 실행이 `OK`로 끝나야 합니다. macOS 외 환경에서는 일부 기본 엔진 검증을 건너뜁니다. [검증 기록](docs/acceptance.md#ko)을 확인하세요.

| 증상 | 해결 방법 |
| --- | --- |
| `task_exists` 또는 `unknown_task` | 저장 디렉터리를 확인하고 `tasks`로 목록을 조회합니다. 전체 실습을 반복하려면 새 연습 디렉터리를 만듭니다 |
| `missing_or_stale` | 현재 상태를 다시 확인합니다. 한 건이라도 번호가 없거나 상태가 다르면 일괄 변경 전체가 취소됩니다 |
| 페이지 접속 불가 | 프로세스가 실행 중인지 확인하고 이번에 출력된 전체 주소를 복사합니다. 재시작하면 이전 주소는 만료됩니다 |
| `offline_build` 또는 `adapter_not_connected` | 네트워크와 플랫폼 연동이 비활성화되어 있습니다. 로컬 파일이나 허가된 선택문을 사용하세요 |

[추가 문제 해결](docs/guide.ko.md#troubleshooting) · [보안](SECURITY.md#ko) · [플랫폼 계획 (中文)](docs/roadmap.md) · [기능 및 이미지별 구현 범위](docs/coverage.ko.md) · [제품 자료 분석 (中文)](docs/reference-analysis.md)

## 기여 및 라이선스

먼저 [기여 가이드](CONTRIBUTING.md#ko)를 읽어 주세요. 가상 데이터와 재현 가능한 테스트만 사용하세요. 실제 자료, 계정 설정, 데이터베이스, 비밀 정보, 내보낸 파일은 커밋에서 제외합니다.

프로젝트에서 직접 만든 코드, 문서, 가상 예시는 [GNU GPL 제3판](LICENSE)만 적용합니다(`GPL-3.0-only`). 개인 및 상업적 사용이 가능합니다. GPL 적용 대상 수정본을 배포할 때 해당 저작물 전체에 GPLv3를 적용하고 변경 사항과 날짜를 표시하며 배포 방식에 따른 소스 제공 의무를 지키세요. [저작권 및 무보증 고지](NOTICE)와 라이선스를 유지하세요. GPL은 사본 판매를 허용합니다. 이 프로젝트는 무료로 배포합니다. 외부 자료, 상표, 서비스에는 각각의 조건이 적용됩니다.

작업 화면 하단의 **라이선스**를 선택하거나 `python3 -I -S -B run.py license`를 실행하면 영문 원문을 볼 수 있습니다. [재배포 안내](docs/costs.ko.md#license)를 참고하세요.

[변경 이력](CHANGELOG.md#ko) · [지원](SUPPORT.md#ko) · [행동 강령](CODE_OF_CONDUCT.md#ko) · [이슈 등록](https://github.com/Eric-s-dev/RUNE/issues/new/choose) · [비공개 보안 신고](SECURITY.md#ko)
