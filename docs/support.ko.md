[简体中文](support.md) · [English](support.en.md) · **한국어**　·　[README](../README.ko.md)

# 고객 문의 티켓 가져오기, 수정 및 철회

이 안내서의 고정 실습은 예시 번호와 건수를 유지하기 위해 `--discard-unmatched`를 사용합니다. 새 작업에서 이를 생략하면 허가된 키워드 미일치 자료를 `unmatched`로 보관합니다. [기본 목록](../README.ko.md#queue)을 참고하세요.

상담원이 GEO 견적을 언급하고 고객은 가격만 물었습니다. GEO 수요로 볼 수 있을까요? 이 예에서는 해당 티켓을 제외합니다. 허가된 고객 발화만 채점하며 상담원과 시스템 메시지 본문은 근거에서 제외합니다.

로컬 개발판 `0.2.0-dev.20261219`은 가상 자료만으로 검증했습니다. SQLite가 포함된 Python 3.9 이상, UTF-8 터미널과 zsh 또는 Bash를 사용해 소스 루트에서 실행하세요. 별도 설치, 로그인, 키가 필요 없습니다. 대화 원문, 개인 정보, 내부 메모나 인증 정보를 입력하지 마세요.

이전 개발 스냅샷 여러 개가 `0.2.0`을 공유합니다. 티켓 DB를 열기 전에 `python3 -I -S -B run.py intake --help`에서 `--kind {form,support}`가 있는지 확인하세요. `python3 -I -S -B run.py sources`를 실행해 `local_intake.schema`가 `rune.intake.v1`인지 확인하세요. 하나라도 없으면 중지하고 저장소와 백업을 보존한 뒤 두 기능이 모두 있는 소스를 사용하세요.

[브라우저 데모](#demo) · [CLI 실습](#cli) · [업로드 또는 붙여넣기](#file) · [필드](#schema) · [문제 해결](#errors) · [단일 양식](intake.ko.md)

<a name="demo"></a>

## 메모리에서 파일 세 개로 실습하기

<!-- example: supportDemo -->
```sh
python3 -I -S -B run.py intake-demo --kind support
```

같은 컴퓨터에서 터미널에 표시된 전체 루프백 주소를 여세요. 임시 접근 토큰이 있으므로 주소를 공유하지 마세요. 오른쪽 위에서 언어를 바꿀 수 있습니다. 종료하면 데모가 초기화되지만 이미 내려받은 파일은 남습니다.

![GEO 티켓 10건 중 추가 예정 3건을 표시하는 화면](media/support-ko.png)

1. **티켓 처음 가져오기**　[cases.csv](../examples/cases.csv)를 미리 봅니다. 15행을 티켓 10건으로 묶고 상담원 또는 시스템 답변 3건을 제외하며 중복 발화 1건을 합칩니다. 추가 3건, 중복 티켓 0건, 제외 7건입니다. `r1`의 거절을 확인하고 저장합니다.
2. **근거 검토**　목록에서 #1을 여세요. 고객이 1번에서 AI 검색을 언급하고 3번에서 견적을 물었습니다. 맥락 30점과 의도 50점을 더합니다. #1을 승인하고 승인 목록에 1건이 있는지 확인하세요. 현재 페이지 사본에는 대기 또는 제외 항목도 포함될 수 있습니다.
3. **고객 요청 변경**　티켓 가져오기로 돌아가 [case-updates.csv](../examples/case-updates.csv)를 미리 봅니다. 오른쪽에 교체 1건, 이미 승인 1건이 표시됩니다. 교체를 확인하면 #1은 사라지고 #4가 100점으로 검토 대기 상태가 됩니다. 승인 목록은 비게 됩니다. #4를 승인하세요.
4. **허가 철회**　돌아가서 [case-withdrawals.csv](../examples/case-withdrawals.csv)를 미리 봅니다. 번호 두 개의 차단을 확인하세요. 이 작업에서는 1건이 숨겨지고 2건이 남으며 승인 건수는 0이 됩니다. 첫 파일을 다시 미리 보면 추가가 0건입니다. `Ctrl+C`로 종료합니다.

다음 명령으로 물류를 실습하세요. 물류의 `l1`, `l2`, `l3`은 GEO의 `g1`, `g2`, `g3`에 대응합니다. 두 작업 모두 처음에는 입력 순서대로 80점, 100점, 50점입니다. 물류 #1은 1번과 2번 발화에서 국경 간 운송과 비용을 언급해 80점을 받습니다. 2번째 버전의 마지막 발화는 부산까지 해상 운송 견적을 요청합니다. 주제와 의도를 모두 충족해 #4는 100점입니다. 중국어로 해상 운송 견적을 받았다고만 말하면 주제만 일치해 50점입니다. 지역은 입력값을 사용하며 위치를 추론하지 않습니다.

새로 만든 물류 작업에서 “已取消海运申请报价”(해상 운송 견적 신청 취소)는 50점입니다. `reasons.intent_ignore`에 “申请报价”가 표시됩니다. 같은 문장에 “这次请报价”(이번에는 견적을 주세요)를 더하면 100점입니다. 예외 문구가 모든 부정 표현이나 과거의 요청을 구분할 수는 없으므로 직접 원문을 확인하세요.

<!-- example: supportCargo -->
```sh
python3 -I -S -B run.py intake-demo logistics --kind support
```

<a name="cli"></a>

## 같은 터미널에서 단계별로 확인하기

저장소 안에 새 비공개 실습 폴더를 만듭니다. 미리보기는 전체 계획을 표준 오류에 출력하고 같은 미리보기의 `plan_id`를 변수에 저장합니다. 다음 블록을 실행하기 전에 내용을 확인하세요. 오류가 발생하면 멈추세요. 예시 번호는 빈 DB를 기준으로 합니다.

<!-- example: supportStart -->
```sh
TICKET_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${TICKET_DIR:?}" create sales geo --discard-unmatched
FIRST="$(python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/cases.csv --kind support --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps(d,indent=2),file=sys.stderr); print(d["plan_id"])')"
```

첫 계획은 `input_rows=15`, `received=10`, `would_add=3`, `new_holds=1`, `would_hide=0`입니다. `rows`의 항목은 티켓 단위입니다. 각 `input_rows` 배열은 헤더를 제외하고 1부터 시작하는 원래 행 번호입니다.

<!-- example: supportApply -->
```sh
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/cases.csv --kind support --source web --basis synthetic --apply "${FIRST:?}" --confirm-holds
python3 -I -S -B run.py --state "${TICKET_DIR:?}" show sales 1
python3 -I -S -B run.py --state "${TICKET_DIR:?}" review sales approved 1
python3 -I -S -B run.py --state "${TICKET_DIR:?}" export sales
```

`support.revision`이 1이고 `support.customer_turns`가 `[1,3]`인지 확인하세요. 승인 후 내보내기는 1건입니다. 이제 수정본을 미리 봅니다.

<!-- example: supportPreview -->
```sh
NEXT="$(python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/case-updates.csv --kind support --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps(d,indent=2),file=sys.stderr); print(d["plan_id"])')"
```

`would_replace=1`과 `approved_to_replace=1`을 확인하세요. 이전 버전을 제외하고 새 근거를 확인한 후 다시 승인하기 전에 내보내기가 비었는지 확인합니다.

<!-- example: supportUpdate -->
```sh
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/case-updates.csv --kind support --source web --basis synthetic --apply "${NEXT:?}" --confirm-updates
python3 -I -S -B run.py --state "${TICKET_DIR:?}" show sales 4
python3 -I -S -B run.py --state "${TICKET_DIR:?}" export sales
python3 -I -S -B run.py --state "${TICKET_DIR:?}" review sales approved 4
```

철회를 미리 봅니다.

<!-- example: supportStop -->
```sh
STOP="$(python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/case-withdrawals.csv --kind support --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps(d,indent=2),file=sys.stderr); print(d["plan_id"])')"
```

`new_holds=2`, `would_hide=1`, `approved_to_hide=1`을 확인하고 다음 명령을 실행합니다.

<!-- example: supportWithdraw -->
```sh
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/case-withdrawals.csv --kind support --source web --basis synthetic --apply "${STOP:?}" --confirm-holds
python3 -I -S -B run.py --state "${TICKET_DIR:?}" list sales
python3 -I -S -B run.py --state "${TICKET_DIR:?}" export sales
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake-log sales
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/cases.csv --kind support --source web --basis synthetic
```

목록 2건, 승인 내보내기 0건, 적용한 묶음 3개가 예상됩니다. 마지막 명령은 미리보기이며 `would_add=0`입니다. `intake-log`는 작업의 최근 묶음 최대 100개에 대해 출처, 요약, 계획과 근거의 해시를 반환합니다. 메시지 본문은 제외합니다.

<a name="file"></a>

## 별도 실습 DB에서 업로드 또는 붙여넣기

<!-- example: supportDesk -->
```sh
DESK_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${DESK_DIR:?}" create sales geo --discard-unmatched
python3 -I -S -B run.py --state "${DESK_DIR:?}" desk sales --intake-kind support --intake-source web --intake-basis synthetic --allow-review --allow-export
```

출력된 전체 주소를 여세요. `examples/cases.csv`와 CSV를 선택하거나 JSON을 고른 후 아래 두 발화만 붙여넣으세요. 허용 목적을 확인하고 체크한 뒤 미리 봅니다. JSON 예시는 80점짜리 티켓 1건입니다. 한 번에 하나의 입력 방식만 사용하세요.

<!-- example: supportPaste -->
```json
[
  {
    "ticket_ref": "example_1",
    "permission": "allowed",
    "revision": "1",
    "turn": "1",
    "role": "customer",
    "message": "Our team needs an AI search audit."
  },
  {
    "ticket_ref": "example_1",
    "permission": "allowed",
    "revision": "1",
    "turn": "3",
    "role": "customer",
    "message": "Could you send a quote?"
  }
]
```

`--intake-kind support`로 시작할 때 스키마를 고정합니다. `--intake-source`와 `--intake-basis`를 함께 지정하면 확인 후 저장, 차단과 교체가 가능합니다. `--allow-review`와 `--allow-export`는 검토와 전체 페이지 승인 내역 내보내기를 각각 허용합니다. 미리보기는 하나만 유지하며 5분 뒤 만료됩니다. `Ctrl+C`로 서버를 중지해도 `DESK_DIR`의 DB는 남습니다.

<a name="schema"></a>

## 티켓별 전체 버전 제공

UTF-8, 최대 1 MiB, 한 묶음에 1~500행입니다. CSV, TSV, JSON 객체 또는 객체 배열을 사용하며 모든 셀은 문자열입니다. `--format`으로 형식을 지정하고 `--mapping`으로 아래 필드와 실제 열 이름을 일대일로 연결하는 JSON 파일을 지정합니다. 알 수 없는 열은 거부합니다.

양식과 티켓에서는 오류 행을 건너뛸 수 없습니다. 해석 가능한 묶음은 오류 행을 함께 표시합니다. 모두 수정 후 다시 미리 보세요. 고객 문장에는 로그인, 인증번호 표현과 목록 또는 수식 접두어를 쓸 수 있습니다. 참조 번호와 URL의 긴 숫자는 전화번호로 판단하지 않습니다. 본문과 맥락은 HS, HTS, 품목코드 등 명시된 최대 10자리 상품 코드를 허용합니다. 개인정보는 먼저 제거하세요. 양식, 티켓, 선택문은 전화번호로 보이는 숫자와 표시 없는 긴 숫자를 차단합니다. 유효한 연월일, 날짜 구간, 시간 포함 날짜, 1200-1500 kg처럼 단위가 있는 짧은 수량 범위는 허용합니다.

| 필드 | 규칙 |
| --- | --- |
| `ticket_ref` | 필수입니다. `[a-z0-9][a-z0-9_-]{0,63}` 형식의 고정된 비개인 코드를 사용하세요. 계정과 연락처를 사용하지 마세요. |
| `permission` | 필수 열입니다. `allowed`만 채점합니다. 고객 행이 비어 있거나 `unknown`이면 이번 묶음에서 해당 티켓 전체를 제외하고 기존 기록은 유지합니다. |
| `declined` / `withdrawn` | 앞 열에 넣는 값입니다. 다른 모든 행보다 우선합니다. 번호와 허가만 필요합니다. 새 차단에는 확인이 필요하며 같은 범위에서 다시 가져오지 못하게 합니다. |
| `revision` / `turn` | 허가된 고객 행에 필수입니다. 앞자리 0이 없는 1~9자리 양의 정수 문자열입니다. 모든 발화에 같은 버전을 사용합니다. 순번으로 정렬하며 사이 번호가 없어도 됩니다. 동일한 발화는 한 번만 계산합니다. |
| `role` / `message` | 허가된 고객 행에 `customer`와 본문을 넣습니다. `staff`와 `system` 본문은 제외합니다. 발화마다 최대 4000자입니다. 일치 판정과 버전 식별에는 전체 이력을 사용합니다. 맥락은 최근 1024자만 저장하고 생략 시 `context_truncated`를 표시합니다. |
| `region` / `language` | 선택 사항입니다. 비어 있지 않은 지역은 같아야 합니다. 언어는 마지막 발화 기준입니다. |
| `published` / `url` | 선택 사항입니다. 시간대가 필요하며 시간이 역행하면 안 됩니다. 마지막 발화의 시간을 표시합니다. 비어 있지 않은 링크는 같아야 합니다. 쿼리나 조각이 없는 검증된 HTTPS 근거 주소만 허용하며 접속하지 않습니다. |

**적용 범위**　`--source`는 `[a-z][a-z0-9_-]{0,29}` 형식이어야 합니다. DB, 작업, 입력 유형, 출처와 티켓 번호를 기준으로 적용합니다. `support:web`와 `rune_case_web`는 로컬 이름입니다. 같은 번호의 양식, 다른 출처 및 일반 가져오기는 별개입니다. 차단된 내용을 다시 들여오려고 출처를 바꾸지 마세요.

**수정과 보관**　매번 전체 요약을 제출하세요. 누락된 발화나 실제 허가를 프로그램이 확인할 수 없습니다. 본문, 순서와 메타데이터가 같고 버전만 높아지면 버전 번호를 갱신하고 검토 상태를 유지합니다. 변경된 버전이 조건에 맞지 않아도 이전 항목은 제외합니다. 새로 일치하면 다시 검토 대기 상태가 됩니다. 제외한 허가 버전은 중복 검사용 해시와 버전 정보를 남깁니다. 차단과 기존 근거는 SQLite에 남습니다. 기존 사본, 캐시와 대화 기록은 별도로 관리하세요. `0.1.0`으로 이 DB나 백업을 열지 마세요.

<a name="errors"></a>

## 다음 결과가 나오면 중지하고 확인하기

| 결과 | 조치 |
| --- | --- |
| `confirm_holds_required` / `confirm_updates_required` | 각 영향을 확인하세요. 두 종류가 모두 있으면 `--confirm-holds`와 `--confirm-updates`를 각각 확인합니다. 하나라도 빠지면 전체 저장을 중단합니다. |
| `plan_changed` | 입력, 근거, 관련 상태나 미리보기가 바뀌었습니다. 이전 번호를 버리고 다시 미리 보세요. |
| `stale_revision` / `revision_conflict` | 이전 버전은 제외합니다. 같은 버전에 다른 내용이 있으면 전체를 거부합니다. 출처의 실제 버전을 확인하세요. |
| `mixed_revisions` / `turn_conflict` / `turn_time_conflict` | 같은 버전만 입력하세요. 중복 번호와 시간 순서를 확인하세요. |
| `source_conflict` / `incomplete_intake_schema` | 가져오기를 멈추고 DB와 백업을 격리해 확인하세요. 덮어쓰거나 우회하지 마세요. |
| `unsafe_cell` / `sensitive_or_markup` | 업로드를 중단하고 출처에서 검토 후 최소화하세요. 자동 검사가 놓치는 경우도 있습니다. |

[MCP](agents.ko.md)에서는 권한 범위 내에서 조회할 수 있습니다. 티켓 가져오기, 교체와 철회는 할 수 없습니다. 승인은 로컬 판단만 기록합니다. 플랫폼이나 상담 계정에 연결하거나 메시지를 보내지 않습니다. [구현 범위](coverage.ko.md), [보안](../SECURITY.md#ko)과 [검증](acceptance.md#ko)을 참조하세요.
