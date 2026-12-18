[简体中文](open-data.md) · [English](open-data.en.md) · **한국어**　·　[README](../README.ko.md)

# TED 공고로 기관 구매 수요 검토

[로컬 파서](../app/eforms.py) · [가상 예시](../examples/notice.xml) · [검증](../tests/sources.py) · [일반 가져오기](guide.ko.md#setup)

`notice-file` 은 운영자가 사용 권한과 내용을 확인한 eForms 파일 한 개의 사업 제목을 작업 기준과 대조합니다. 직접 만든 가상 발췌문으로만 검증했습니다. 입찰 자료를 내려받지 않았습니다. 공고는 기관의 구매 수요입니다. 진행 여부, 참여 자격, 담당자와 연락 허가는 별도로 확인해야 합니다.

**[제한된 공개 제목 확인](title-bridge.ko.md)**　선택형 macOS 도구입니다. 익명 조회 한 번에서 `access_denied`가 반환되어 가져온 항목이 없었습니다. 루프백 가상 자료만 성공했습니다.

별도의 [TED 분류 검색](ted-search.ko.md)에서 요청 미리보기와 가상 실습을 제공합니다. 실제 응답 한 건이 로컬 분류 검사에서 중단되어 가져오지 않았습니다. 기본 프로그램은 오프라인이며 별도 확인 후 공개 결과 한 건만 요청할 수 있습니다.

## 로컬에서 재현하기

소스 루트에서 새 터미널을 여세요. 아래 명령은 별도의 영구 로컬 저장 공간을 만듭니다.

<!-- example: notice -->
```sh
NOTICE_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$NOTICE_DIR"
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" create rfq logistics
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" notice-file rfq examples/notice.xml --language ENG --synthetic
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" notice-file rfq examples/notice.xml --language ENG --synthetic
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" show rfq 1
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" desk rfq --allow-review
```

첫 번째 결과는 `added=1`, 두 번째는 `duplicates=1` 입니다. `freight` 와 `quote` 가 각각 50점입니다. 터미널의 로컬 주소에서 플랫폼 `ted` 로 필터링하고 제목, 날짜, 식별자, 상태를 확인하세요. 재입력해도 검토 상태는 유지됩니다. `Ctrl+C` 로 종료합니다. 다시 시작할 때는 첫 줄부터 새 디렉터리를 만드세요. `ENG` 를 `FRA` 로 바꾸면 프랑스어 제목을 선택합니다. 기본 물류 어휘로는 해당 프랑스어 예시가 제외됩니다. 규칙 변경에는 새 작업이 필요합니다.

## 데이터 범위

- [사용 조건](https://ted.europa.eu/en/legal-notice)에 따르면 별도 표시가 없는 한 해당 EU 관보 부록의 조달 공고를 상업적 및 비상업적으로 재사용할 수 있습니다. 개인정보, 제3자 자료, 기타 권리는 별도로 확인하세요. 필요한 경우 출처와 변경 내역을 표시하세요. 편집 콘텐츠, 로고, 공고, 메타데이터에는 별도 조건이 있습니다.
- `--synthetic` 은 연도 앞의 번호가 모두 0인 경우만 허용하고 출처에 `.invalid` 를 사용합니다. 추후 사용 허가와 사전 비식별 처리를 확인한 파일은 `--permission-ref` 에 로컬 허가 기록 이름을 넣어 사용하세요. 영문 소문자로 시작하고 영문 소문자, 숫자, 밑줄, 하이픈으로 40자 이내입니다. 두 옵션은 동시에 쓸 수 없습니다. 이름은 확인 기록이며 프로그램에서 실제 허가 여부를 검증할 수 없습니다. 비밀값을 넣지 마세요.
- 한 언어의 사업 제목, 공고 번호, 원래 발행 날짜, 선택적인 주 분류 코드만 추출합니다. [링크 형식](https://docs.ted.europa.eu/ODS/latest/reuse/download-direct.html)에 따라 출처를 표시하며 링크에 접속하지 않습니다. 연락처와 세부 입찰 단위 본문은 추출하지 않습니다. 민감 정보가 탐지되지 않을 수 있으니 파일과 제목을 먼저 확인하세요. 날짜는 `context` 에 원래 정밀도로 두고 `published` 나 지역은 추정하지 않습니다. 시각이나 지역으로 필터링하면 보이지 않을 수 있습니다.

## 호환 범위와 문제 해결

[eForms 네임스페이스와 사업 필드](https://docs.ted.europa.eu/eforms/1.15/schema/all-in-one.html), [발행 정보](https://docs.ted.europa.eu/eforms/latest/schema/notice-information.html), [경쟁 공고 코드](https://docs.ted.europa.eu/eforms/latest/reference/code-lists/competition.html)에 따라 필드 일부를 구현했습니다. UTF-8 최대 512 KiB, UBL `2.3`, `ContractNotice`, `competition` 의 `cn-standard` 만 허용합니다. 발행 정보가 있는 단일 사업이 필요합니다. 예시는 관련 없는 필드를 생략했습니다. 전체 XSD, 서명, 진위, 과거 버전, 지역 범위는 검증하지 않았습니다.

`notice_language_unavailable_or_ambiguous` 는 제목이 없거나 중복되었음을 나타냅니다. `synthetic_id_mismatch` 는 입력 모드와 번호의 불일치를 나타냅니다. `unsafe_xml` 또는 `xml_limit` 이 발생하면 중지하세요. 검사를 우회하지 마세요. [공식 검색 안내](https://docs.ted.europa.eu/api/latest/search.html)는 인증 없이 발행된 공고를 조회할 수 있다고 설명합니다. [페이지 안내](https://docs.ted.europa.eu/ODS/latest/reuse/search-api.html)에 따르면 한 페이지당 공고 최대 250건, 필드 10,000개입니다. 대화형 문서에서 사람 확인 요청이 나타나 중단했습니다. 온라인 검색 연결, 호출 빈도, 서비스 가용성은 검증하지 않았습니다.
