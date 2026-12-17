[简体中文](intake.md) · [English](intake.en.md) · **한국어**　·　[README](../README.ko.md)

# 허가된 양식 내보내기와 철회

자체 양식이나 자발적 문의에서 필요한 열만 내보내 검토 대기열로 가져옵니다. 사용 목적을 확인하고 개인 자료, 인증 정보, 불필요한 열을 먼저 제거하세요. 허가된 비개인 자료만 사용합니다. 허가 표시는 운영자 진술이며 프로그램에서 권리를 증명할 수 없습니다. 승인해도 연락하지 않습니다.

## 독립 작업에서 실습

신뢰하는 소스 디렉터리에서 같은 Bash 또는 zsh 세션으로 실행합니다. `FORM_DIR`는 새 개인 실습 디렉터리입니다. 저장소의 [가상 문의](../examples/inquiries.csv)로 시작합니다. 기본 동작은 미리보기입니다.

<!-- example: intakeStart -->
```sh
FORM_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${FORM_DIR:?}" create sales geo
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries.csv --source web --basis synthetic
```

13건 중 신규 4건, 중복 1건, 제외 8건입니다. 거절한 `r1` 때문에 `new_holds`는 1이고 `would_hide`는 0입니다. `rows`의 처리 결과와 점수를 확인합니다. 다음 예시는 같은 인자로 다시 미리보기하여 `plan_id`를 가져옵니다. 이 단축 방법은 고정된 가상 자료에만 사용하세요. 자신의 자료는 미리보기를 직접 확인한 뒤 해당 식별자를 `--apply`에 넣습니다.

<!-- example: intakeApply -->
```sh
PLAN="$(python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries.csv --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; print(json.load(sys.stdin)["plan_id"])')"
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries.csv --source web --basis synthetic --apply "${PLAN:?}" --confirm-holds
python3 -I -S -B run.py --state "${FORM_DIR:?}" list sales --region CA
python3 -I -S -B run.py --state "${FORM_DIR:?}" review sales approved 2
python3 -I -S -B run.py --state "${FORM_DIR:?}" export sales
```

`CA`에는 2번 `g2`만 해당합니다. 견적 의도 50점과 사업 문맥 30점입니다. 첫 내보내기에는 이 1건이 포함됩니다. 원본을 다시 미리보기하면 신규 0건, 중복 5건입니다. 기존 미리보기는 재사용할 수 없습니다. 다음은 [철회 예시](../examples/withdrawals.csv)입니다.

<!-- example: intakeWithdraw -->
```sh
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/withdrawals.csv --source web --basis synthetic
```

`new_holds`는 2입니다. `would_hide`와 `approved_to_hide`는 각각 1입니다. 확인하면 같은 출처의 `g2`가 숨겨집니다. `l1`은 GEO에 일치하지 않았지만 해당 작업에서 이후 동일 번호의 입력도 차단합니다.

<!-- example: intakeConfirm -->
```sh
STOP_PLAN="$(python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/withdrawals.csv --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; print(json.load(sys.stdin)["plan_id"])')"
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/withdrawals.csv --source web --basis synthetic --apply "${STOP_PLAN:?}" --confirm-holds
python3 -I -S -B run.py --state "${FORM_DIR:?}" export sales
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake-log sales
```

이제 내보내기 0건, 대기열 3건, 로그 2회입니다. `intake-log`는 최근 100회에 대해 시간, 출처, 건수, 형식, 해시를 제공하며 원문, 파일명, 허가 설명은 포함하지 않습니다. 해시는 연결될 수 있고 로그에는 위변조 방지 기능이 없습니다.

## 파일과 필드 규격

UTF-8로 최대 1 MiB, 500건입니다. CSV, 탭 구분 TSV, JSON 객체 또는 객체 배열을 지원합니다. 문자열 값만 허용합니다. 중첩 필드, 수식 실행, 첨부 파일 처리나 외부 URL 읽기는 없습니다. 확장자가 없으면 `--format csv`, `--format tsv` 또는 `--format json`을 사용합니다. 표준 입력에는 `-`와 형식을 지정합니다.

| Field | Default column | Required |
| --- | --- | --- |
| `source_id` | `submission_ref` | ✓ |
| `permission` | `permission` | ✓ |
| `text` | `service_request` | `allowed` |
| `context` · `region` · `language` · `published` · `url` | Same as field | — |

`--source`는 `[a-z][a-z0-9_-]{0,29}` 형식의 로컬 양식 이름입니다. 예시 `web`은 `rune_form_web`으로 표시됩니다. 로컬 이름만으로 플랫폼 연결을 의미하지 않습니다. `submission_ref`는 `[a-z0-9][a-z0-9_-]{0,63}` 형식의 비개인 레코드 번호입니다. 계정이나 연락처를 사용하지 마세요. `published`에는 시간대가 필요합니다. `url`은 쿼리나 프래그먼트가 없는 HTTPS 문자열입니다.

`allowed`만 점수 계산에 들어갑니다. 빈 값과 `unknown`은 같은 묶음의 동일 번호를 모두 건너뜁니다. `declined`와 `withdrawn`은 허용보다 우선하며 해당 번호의 이후 입력을 차단합니다. 새 차단은 `--confirm-holds`가 필요합니다. 허가 근거, 입력, 규칙, 관련 검토 이력 또는 같은 출처의 묶음이 바뀌면 `plan_changed`가 발생합니다. 다시 미리보기하세요.

사용자 지정 열은 내부 필드에서 실제 [열 이름](../examples/inquiries-zh.csv)으로 [매핑](../examples/inquiry-map.json)합니다. 필수 열 누락, 중복 또는 추가 열, 잘못된 값은 전체 묶음을 거부합니다. 열을 자동 추측하지 않습니다. 아래 예시는 신규 1건, 80점입니다.

<!-- example: intakeMap -->
```sh
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries-zh.csv --source store --basis synthetic --mapping examples/inquiry-map.json
```

## 철회 범위

확인 후 같은 데이터베이스, 작업, 출처명 및 번호의 모든 양식 버전이 현재 버전의 목록, 상세, 검토, MCP, 이후 내보내기에서 제외됩니다. 복원 기능은 없습니다. SQLite에는 원문과 이력이 남습니다. 다른 작업, 다른 출처, 이전 백업, 다운로드 및 이미 반환된 응답은 그대로입니다. 차단을 인식하지 못하는 `0.1.0`으로 변경된 DB를 열지 마세요. 채널 간 자동 연결은 지원하지 않습니다.

확인할 때만 추가 테이블을 만듭니다. 일반 `import`는 허가 열을 해석하지 않습니다. `rune_form_` 접두사는 이 흐름 전용입니다. 민감한 자료, 불분명한 목적, 실제 플랫폼 승인 또는 삭제 의무가 있으면 중지하세요. [보안 정책](../SECURITY.md#ko)을 확인하세요.
