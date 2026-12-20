[简体中文](ted-search.md) · [English](ted-search.en.md) · **한국어**　·　[README](../README.ko.md)

# 공개 조달 분류 한 건 확인하기

Windows 검증 대기 중입니다. 기본 제목 읽기, WebKit 데모, 키체인은 macOS 전용입니다. Windows에서는 POSIX 전체 시간 제한을 적용할 수 없어 계정 연결과 TED 실시간 검색이 비활성화됩니다. `python3 -I -S -B browser/ted_search.py --demo`로 오프라인 연습을 하세요.

**상태**　[별도 명령](../browser/ted_search.py)으로 요청을 구성하고 응답을 검증해 구조화된 후보 한 건을 출력할 수 있습니다. 실제 응답 한 건이 로컬 분류 검사에서 중단되어 가져오지 않았습니다. [CPV 트리](https://ted.europa.eu/en/simap/cpv)에 = 기호를 유지합니다. TED 예시에서 30000000과 30*은 같습니다. 해당 노드만 검색하는 전용 구문은 확인하지 못했습니다. 실제 일치한 여덟 자리 코드를 보존합니다. 기본 프로그램, 작업대와 MCP에서는 실행할 수 없습니다. [브라우저 제목 검사](title-bridge.ko.md)의 거부 기록은 여전히 유효합니다. 제한된 페이지를 다시 조회하는 데 사용하지 마세요.

## 오프라인 실습

소스 루트에서 Python 3.9 이상과 POSIX 셸을 사용합니다. 아래 명령은 가상 자료만 처리하며 새 비공개 디렉터리에 작업을 저장하고 터미널로 내보냅니다. 단계별로 결과를 확인하세요.

<!-- example: tenderReview -->
```sh
umask 077
TENDER_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$TENDER_DIR"
python3 -I -S -B browser/ted_search.py --demo
python3 -I -S -B run.py --operator demo-a --state "${TENDER_DIR:?}" create rfq tenders --profiles examples/tenders.json
python3 -I -S -B browser/ted_search.py --demo --emit-selection | python3 -I -S -B run.py --operator demo-a --state "${TENDER_DIR:?}" import rfq - --format json --basis synthetic
python3 -I -S -B browser/ted_search.py --demo --emit-selection | python3 -I -S -B run.py --operator demo-a --state "${TENDER_DIR:?}" import rfq - --format json --basis synthetic
python3 -I -S -B run.py --state "${TENDER_DIR:?}" show rfq 1
python3 -I -S -B run.py --state "${TENDER_DIR:?}" export rfq
python3 -I -S -B run.py --operator demo-a --state "${TENDER_DIR:?}" review rfq approved 1 --expected pending
python3 -I -S -B run.py --state "${TENDER_DIR:?}" export rfq
python3 -I -S -B run.py --state "${TENDER_DIR:?}" audit rfq
```

`network=false`, `added=1`, `duplicates=1`과 `score=50`을 확인하세요. 처음에는 내보낼 항목이 없고 승인 후 한 건이 됩니다. 감사 결과에는 작업 메타데이터만 표시됩니다. 새 디렉터리로 반복할 수 있습니다. 이전 상태는 남습니다. [예시 설정](../examples/tenders.json)은 조달 분류 `63521000`과 `79340000`을 사용합니다. 두 번째 코드는 범위가 넓습니다. 일치하면 주제 점수만 부여하며 직접 문의나 GEO 수요를 입증하지 않습니다.

## 검증 범위

- [공식 검색 API](https://docs.ted.europa.eu/api/latest/search.html)에서 게시된 공고를 인증 없이 조회할 수 있습니다. 2026-12-18 KST 검토는 [API 명세](https://api.ted.europa.eu/api-v3.yaml), [검색 구문](https://ted.europa.eu/en/help/search-browse), [분류](https://eur-lex.europa.eu/eli/reg/2002/2195/2022-07-10/eng), [공고 유형](https://docs.ted.europa.eu/eforms/1.15/reference/code-lists/competition.html)과 [페이지 제한](https://docs.ted.europa.eu/ODS/latest/reuse/search-api.html) 등 문서를 포함했습니다.

- `POST /v3/notices/search`는 읽기 전용입니다. `ACTIVE` 범위의 최신 버전과 `cn-standard` 유형에 한정하며 첫 페이지 한 건만 요청합니다. 요청 필드는 `publication-number`, `publication-date`, `notice-type`, `classification-cpv`입니다. 응답 링크는 버리고 검증한 공고 번호로 근거 URL을 만듭니다. 이행 지역은 검색에만 사용하며 구매자의 위치를 추정하지 않습니다. 제목을 요청하지 않고 분류와 유형으로 요약합니다.

- [가상 테스트](../tests/ted.py)은 루프백 HTTP로 전송 내용을 확인합니다. 인증서, 네트워크 및 시간 초과를 모의 처리하고 추가 필드, 리디렉션, 크기 제한, 재실행, 승인과 내보내기를 검증합니다. 운영 환경의 결과 순서, 최신성, 지역 적용 범위, 포괄성, 공급자 자격, 담당자와 전환은 미검증입니다.

## 별도 승인과 중지 조건

1. [재사용 약관](https://ted.europa.eu/en/legal-notice)과 [공정 사용 정책](https://ted.europa.eu/en/news/fair-usage-policy-on-ted)에 따라 목적, 출처 표시, 예외, 기간과 현지 요건을 확인하세요. 별도의 새로운 용도만 검토하세요. 해결하지 않은 접근 제한이 있으면 중지합니다. 제한 대상에 접근하거나 이 결과를 근거로 개인에게 연락하지 마세요.

2. `python3 -I -S -B browser/ted_search.py`는 표준 입력에서 4096바이트 이내의 UTF-8 JSON 한 건을 받습니다. 필드는 네 개만 허용됩니다. `cpv`는 0으로만 구성되지 않은 8자리 숫자 문자열이며 코드 유효성은 별도로 확인합니다. `country`는 EU 회원국 27개국 중 하나의 대문자 세 글자 코드입니다. `permission_ref`는 영문 소문자로 시작하는 최대 40자의 소문자, 숫자, 밑줄과 하이픈으로 된 로컬 허가 코드입니다. `valid_until`은 시간대를 포함한 ISO 시각이며 30초에서 1시간 남아 있어야 합니다. 미리보기에는 DNS 조회가 없습니다.

3. 독립 승인을 받은 테스트에서만 동일한 입력과 미리보기의 `scope_digest`로 `--confirm-public-search DIGEST --operator TAG --guard-dir ABSOLUTE_PATH`를 추가합니다. 제목 검사와 같은 `0700` 디렉터리의 `eu-title.jsonl`을 공유합니다. 코드, 시각, 해시와 결과를 기록하며 본문은 없습니다. 해시당 한 번만 시도합니다. 성공 후 최소 60초, 실패 후 최소 24시간 대기와 수동 검토가 필요합니다. 중단, 잠금, 손상 시 중지하며 로그를 바꿔 제한을 피하지 마세요.

4. `api.ted.europa.eu`의 고정 HTTPS 경로만 사용합니다. 모든 IPv4 후보를 확인하고 첫 공개 주소로 고정한 후 인증서, 호스트명과 상대 주소를 검사합니다. 일반적인 프록시 또는 사용자 지정 인증서 환경 변수가 있으면 중지합니다. 시스템 네트워크 정책은 별도 확인하세요. 소켓 작업별 5초 제한과 전체 시도에 15초 프로세스 알람이 설정됩니다. 압축과 리디렉션을 거부하며 최대 64 KiB의 JSON만 허용합니다. `http_forbidden`, `rate_limited`, `unexpected_fields`, `invalid_count` 등 오류 시 재시도 없이 중지합니다.

5. 기본 결과 `projected` 또는 `empty`에는 공고 번호가 없습니다. 후보가 필요하면 승인된 한 번의 실행에 `--emit-selection`을 지정하세요. 결과를 검토하고 실제 근거와 함께 [가져오기 안내](guide.ko.md#plan)에 따라 저장 여부를 결정합니다. 같은 요청을 반복하거나 실제 결과를 예시로 커밋하지 마세요.
