[简体中文](lifecycle.md) · [English](lifecycle.en.md) · **한국어**　·　[홈](../README.ko.md)

# 감사 이력, 보관 기간 및 삭제

신뢰할 수 있는 개인용 컴퓨터에서 제공된 합성 자료로 시작하세요. 철회하면 이후 접근을 즉시 차단합니다. 기간이 지나면 조회 시 해당 건을 숨깁니다. 삭제에는 별도 확인이 필요합니다. 다음 예시는 미리보기까지만 실행하며 자료를 삭제하지 않습니다. `local_lifecycle.schema` 값이 `rune.lifecycle.v1`인지 확인하세요. 이 표시가 없는 이전 버전으로 같은 데이터베이스를 열지 마세요.

<!-- example: lifeSetup -->
```sh
python3 -I -S -B run.py sources
python3 -I -S -B tests/lifecycle.py
```

## 새 디렉터리에서 미리보기

소스 루트에서 같은 터미널을 사용하세요. `--operator`는 하위 명령 앞에 씁니다. 이름, 연락처, 키가 없는 로컬 코드를 사용하고 검토자나 자동화 프로세스마다 다른 코드를 지정하세요.

<!-- example: lifePreview -->
```sh
umask 077
LIFE_DIR="$(mktemp -d)"
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a create trial geo
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a import trial examples/demo.json --basis synthetic
python3 -I -S -B run.py --state "${LIFE_DIR:?}" audit trial --after 0 --limit 100
python3 -I -S -B run.py --state "${LIFE_DIR:?}" retention trial
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a retention trial --days 30
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a purge trial --id 1
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a purge trial --withdrawn
```

5건이 추가되고 작업 생성 1회, 입력 5회가 감사 이력에 남습니다. 초기 `days` 값은 비어 있습니다. 30일 보관안을 미리 보면 만료 건수가 0입니다. 단일 항목의 `would_erase` 값은 1이고 철회 대상은 0건입니다. 실습 디렉터리는 그대로 남습니다. Git에 올리지 마세요.

## 기록 범위

- `audit`는 이벤트 번호 순으로 조회합니다. 직전 페이지의 마지막 번호를 `--after`에 넣어 다음 페이지를 확인하세요. 한 번에 최대 500건입니다. 작업 생성, 신규 항목, 양식·티켓 일괄 입력, 차단, 수정, 검토, 선택문, 브라우저 인계, 기간 변경과 삭제를 기록합니다. 시각, 경로, 작업자 코드, 동작, 필요한 상태·수량, 번호와 일부 해시만 남깁니다. 원문, 허가 근거, 검토 메모를 복사하지 않습니다. 열람과 다운로드는 개별 추적하지 않습니다.
- 코드는 작업자가 직접 지정합니다. 신원 인증이나 위변조 방지 기능은 없습니다. 생략하면 연결별로 임시 `session-` 코드가 부여되며 여러 실행에 걸쳐 같은 사람을 식별할 수 없습니다. 과거 기록의 담당자를 소급해 만들지 않습니다. 작업대나 MCP 시작 시 지정한 코드를 한 프로세스가 공유합니다. 웹 페이지, 파일, 도구 인수로 바꿀 수 없습니다. 작업대와 MCP에서는 감사 조회, 기간 변경 및 삭제 기능이 제공되지 않습니다.

## 확인 전 점검

1. `retention`으로 현재 기간을 확인합니다. 기본값은 미설정입니다. `--days`에는 1~3650일을 지정할 수 있습니다. 게시일과 관계없이 UTC 기준 입력 시점부터 24시간 단위로 계산합니다. 설정 후에는 유지하거나 단축만 할 수 있습니다. `expired`와 `approved_expired`를 살펴보세요. 검토한 설정을 적용하려면 같은 기간 미리보기 명령 끝에 `--apply PLAN_ID`를 붙이고 자리표시자를 반환된 `plan_id` 값으로 바꾸세요. 만료된 항목은 목록, 상세 화면, 집계, 검토와 이후 내보내기에서 제외됩니다. 백그라운드 삭제 작업은 없습니다. 시스템 시계가 정확해야 합니다.
2. `purge`에는 범위 하나만 지정합니다. 일반 입력에서 `--id`는 한 건을 선택합니다. 양식이나 티켓의 경우 작업, 유형, 출처, 참조 번호가 같은 모든 버전을 선택하고 해당 번호를 영구 차단합니다. `--withdrawn`은 거절 또는 철회한 항목을 선택합니다. `--expired`에는 보관 기간 설정이 필요합니다. 두 옵션은 한 번에 최대 500건을 처리합니다. `more`가 참이면 다음 묶음을 다시 미리 보세요. 번호 지정 시 그룹을 나누지 않습니다. `ids_truncated`는 첫 500개 번호만 표시한다는 뜻입니다.
3. 데이터베이스, 작업, 범위, 번호, 총수와 `approved` 건수를 확인하세요. 삭제 권한을 얻은 뒤에만 기존 삭제 미리보기 명령에 `--apply PLAN_ID --confirm-erase`를 붙이고 같은 작업자 코드를 사용합니다. `plan_changed`가 나오면 중단하고 새로 검토하세요. 자동 재시도하지 마세요. 성공 시 `erased`가 실제 삭제 건수입니다. 감사 이력과 조회 결과를 다시 확인하세요. 최종 확인은 작업자가 결정합니다.

## 삭제 범위

현재 SQLite에서 해당 항목의 근거, 식별 필드, 허가 근거, 연결 키, 검토 메모를 함께 삭제합니다. 재입력 방지 해시, 항목 번호, 차단 해시, 티켓 최종 버전, 감사 이력과 집계는 남으므로 비공개로 유지하세요. 일반 입력은 중복 판정 해시가 동일한 건만 차단합니다. 수정한 내용이나 다른 출처·작업에서는 다시 입력될 수 있습니다. 만료된 티켓은 허가된 상위 버전을 받을 수 있습니다.

원본 파일, 다른 데이터베이스, 스냅샷, 이전 다운로드, 열린 화면, 호스트 캐시, 브라우저 허가 URL, 작업 설정, 모델에 전달된 내용은 지우지 않습니다. SQLite `secure_delete`도 디스크, 로그, 백업까지 물리적으로 지워짐을 보장하지 않습니다. 사본과 권한은 별도로 확인하세요. [보안 범위](../SECURITY.md#ko)와 [티켓 버전](support.ko.md)을 참고하세요.
