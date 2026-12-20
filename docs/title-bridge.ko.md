[简体中文](title-bridge.md) · [English](title-bridge.en.md) · **한국어**　·　[README](../README.ko.md)

# 이미 아는 조달 공고 제목 한 건 확인하기

Windows 검증 대기 중입니다. 기본 제목 읽기, WebKit 데모, 키체인은 macOS 전용입니다. Windows에서는 POSIX 전체 시간 제한을 적용할 수 없어 계정 연결과 TED 실시간 검색이 비활성화됩니다. `python3 -I -S -B browser/ted_search.py --demo`로 오프라인 연습을 하세요.

운영자가 재사용이 가능하고 개인정보가 없는 영문 제목과 EU 출판청 영구 링크를 선택합니다. 별도 [확인 프로그램](../browser/eu_title.py)은 해당 페이지에 같은 제목이 표시되는지만 확인합니다. 새 고객을 찾거나 연락 권한을 부여하지 않습니다. 기본 CLI, MCP, 작업대에서 이 프로그램을 호출하지 않습니다.

**2026-12-18 KST 검증 기록**　macOS 26.5.2의 시스템 WebKit 21624.2.5.11.8에서 이미 마감된 과거 공고 한 건의 익명 조회를 한 번 시도했습니다. 초기 버전에서 `access_denied`가 반환되어 가져온 항목 없이 중지했습니다. HTTP 거부, 탐색 실패, 응답 검증 실패 중 어느 이유인지 구분할 수 없습니다. 개선한 오류 분류는 루프백에서만 시험했습니다. 실제 공고, 주소와 해시는 저장소에 넣지 않았습니다.

## 오프라인 재현

소스 루트에서 시작하세요. 네이티브 검사 두 건은 macOS, 그래픽 세션과 `/Applications/Xcode.app`에 설치된 Apple Xcode가 필요합니다. 컴파일러 서명을 확인하고 [프로젝트 Swift 파일](../browser/one_title.swift)을 비공개 임시 디렉터리에서 빌드합니다. 도구가 없으면 해당 검사를 건너뛰며 서명이 다르면 중단합니다. 계정과 외부 인터넷은 필요 없습니다.

<!-- example: titleScope -->
```sh
python3 -I -S -B tests/titlehost.py -v
python3 -I -S -B - <<'PY' | python3 -I -S -B browser/eu_title.py
import datetime, json
until = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=10)
print(json.dumps(dict(
    url="https://op.europa.eu/en/web/public-procurement/procurement-details/-/procurement/11111111-1111-1111-1111-111111111111",
    title="Synthetic freight quote", profile="logistics", permission_ref="fixture",
    valid_until=until.isoformat())))
PY
```

테스트에서는 루프백의 가상 제목을 읽고 자체 클라이언트로 MCP stdio 하위 프로세스를 실행합니다. `add_selection`, `task_info`, `list_items`, `item` 및 원문 근거를 확인합니다. 8건 중 네이티브 검사는 건너뛸 수 있습니다. 두 번째 명령은 DNS 조회 없이 `preview`, `network: false`와 `scope_digest`만 출력합니다. **가상 예시는 절대 승인하지 마세요.**

`mcp TASK --ephemeral geo` 또는 `mcp TASK --ephemeral logistics`는 `--state`를 무시하고 해당 프로세스의 메모리에 빈 작업을 만듭니다. 발췌문을 추가하려면 `--selection-basis`가 필요합니다. `--browser-run`과 함께 사용할 수 없습니다. 종료하면 작업이 사라집니다. 외부 호스트에는 입력과 결과가 남을 수 있습니다. 이 검사에서는 외부 모델을 실행하지 않습니다. 단일 제목 도구는 `--discard-unmatched`를 명시하여 키워드가 없는 제목을 이전처럼 제외합니다.

## 온라인 확인 전

1. [출판청 저작권](https://op.europa.eu/en/web/about-us/legal-notices/publications-office-of-the-european-union-copyright), [공고 재사용 조건](https://ted.europa.eu/en/legal-notice), [접근 지침](https://op.europa.eu/robots.txt)과 [공정 사용 정책](https://ted.europa.eu/en/news/fair-usage-policy-on-ted)을 확인하세요. 재사용 가능한 공고인지 검토하고 출처 표시, 변경, 예외와 허가 만료일을 기록하세요. 제삼자 저작물, 식별 가능한 개인 또는 자동 접근 권한이 불분명한 경우 중지하세요.

2. 예시의 다섯 필드만 포함하는 UTF-8 JSON 한 건을 표준 입력으로 전달합니다. 한도는 4096바이트입니다. `url`은 예시와 동일한 HTTPS 경로와 소문자 UUID 형식을 사용하며 쿼리나 조각을 붙일 수 없습니다. `title`에는 사이트 접미사를 뺀 개인정보 없는 정확한 제목을 200자 이내로 입력하세요. `profile`은 `geo` 또는 `logistics`입니다. `permission_ref`는 소문자로 시작하고 소문자, 숫자, 밑줄 및 하이픈만 포함하는 최대 40자의 로컬 허가 코드입니다. `valid_until`은 시간대를 포함하며 남은 시간은 30초에서 1시간 사이여야 합니다.

3. 오프라인 미리보기와 입력을 대조합니다. 허가가 확인되고 해결하지 못한 거부 기록이 없을 때만 동일한 입력과 명령에 `--confirm-public-read DIGEST --operator TAG --guard-dir ABSOLUTE_PATH`를 추가합니다. 개인을 식별하지 않는 운영자 코드와 같은 비공개 절대 디렉터리(권한 `0700`)를 사용하세요. 제한을 피하기 위해 변경하지 마세요. 해시는 입력을 고정할 뿐 권한을 부여하지 않습니다.

## 중지, 감사와 결과

- DNS 조회 전에 `eu-title.jsonl`을 잠그고 운영자 코드, 시간, 범위 해시와 단계를 기록합니다. 기록 간 연결이 가능합니다. 해시당 한 번만 허용합니다. 성공 후 최소 60초, 실패 후 최소 24시간 대기와 수동 검토가 필요합니다. 사용 중이거나 손상되었거나 가득 찼거나 미완료 기록이 있으면 중지합니다. 제한은 같은 로그에만 적용되며 로컬 조작을 막지 못합니다. `Ctrl+C`로 중지한 뒤 재시도하지 마세요. 이미 보낸 요청은 회수할 수 없습니다.

- 시스템 WebKit이 비영구 세션으로 백그라운드에서 문서 하나를 불러와 제목과 접근 제한 신호만 확인합니다. 사이트 스크립트, 쿠키, 하위 리소스 및 리디렉션을 차단합니다. 공개 주소 사전 검사와 WebKit의 DNS 조회는 별개이며 IP가 고정되지 않습니다. 명시된 크기가 2 MB를 넘으면 거부합니다. 크기가 없으면 강제 바이트 한도가 없습니다. 브라우저가 전체 HTML을 받을 수 있고 시스템 또는 네트워크 기록이 남을 수 있습니다. 인증, 검증, 거부, 속도 제한이나 제목 변경 시 중지하세요. 제재 가능성은 남습니다.

- `verified`는 메모리에 검토 대기 1건이 있음을, `filtered`는 일치 항목이 없음을 뜻합니다. 기본 출력에는 본문이 없으며 `--emit-selection`을 명시해야 검토용 JSON을 반환합니다. 허가를 확인하고 [선택문 가져오기](browser.ko.md)로 직접 전달하면 선택한 작업에 저장됩니다. 제한 페이지를 우회하지 마세요. 별도로 승인받은 용도라면 [TED 공식 검색 API](https://docs.ted.europa.eu/ODS/latest/reuse/search-api.html) 또는 [허가된 오프라인 XML](open-data.ko.md)을 따로 검토할 수 있습니다.
