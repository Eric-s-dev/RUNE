[简体中文](intake.md) · [English](intake.en.md) · **한국어**　·　[README](../README.ko.md)

# 허가된 양식 내보내기와 철회

이 안내서의 고정 실습은 예시 번호와 건수를 유지하기 위해 `--discard-unmatched`를 사용합니다. 새 작업에서 이를 생략하면 허가된 키워드 미일치 자료를 `unmatched`로 보관합니다. [기본 목록](../README.ko.md#queue)을 참고하세요.

자체 양식이나 자발적 문의에서 필요한 열만 내보내 검토 대기열로 가져옵니다. 사용 목적을 확인하고 개인 자료, 인증 정보, 불필요한 열을 먼저 제거하세요. 허가된 비개인 자료만 사용합니다. 허가 표시는 운영자 진술이며 프로그램에서 권리를 증명할 수 없습니다. 승인해도 연락하지 않습니다.

여러 고객 발화나 순차적인 수정이 있다면 [티켓 흐름](support.ko.md#demo)을 사용하세요. 두 흐름의 같은 번호는 별개입니다. 철회는 처음 사용한 유형과 출처에 적용하세요.

직접 `python3 -I -S -B run.py leads sales`를 실행하세요. 플러그인 저장소를 공유하고 이번 작업대에서만 가져오기, 검토, 후속 관리와 내보내기를 켭니다. 필요하면 표시된 주소를 여세요. 비대화형 가상 예시는 `python3 -I -S -B run.py leads sales --business geo --basis synthetic --source ads`입니다. 기존 작업은 업종이 필요 없습니다. 실제 허가 근거는 터미널에서 직접 입력하세요. 기본 출처는 `ads`입니다. 번호 충돌이나 잘못된 중복 처리 및 철회를 막으려면 광고 계정마다 고유한 출처 이름을 유지하세요. 500행을 넘으면 머리글을 반복하거나 JSON 배열을 나누고 거절과 철회부터 처리하세요. 새 작업에서 기타 업종을 선택하거나 `--business other`로 키워드를 시험하세요. CSV 따옴표 오류의 `line`은 해당 레코드의 시작 줄입니다. 상태가 섞인 페이지에서는 검토 항목 두 개를 모두 선택하세요. 기존 작업은 백업 후 `rescore TASK --add-topic WORD` 또는 `--remove-topic WORD`로 미리 보세요. 확인 후 `--apply PLAN_ID`를 추가하세요.

<a name="leads"></a>

## 광고 리드 표

**출처별 집계.** 계정마다 고정 출처를 쓰세요. 플랫폼 시차를 입력하세요. 중국은 보통 +08:00입니다. 목록에는 분과 짧은 번호를 표시합니다. 상세에서 전체 번호를 복사하고 시차를 확인하세요. 페이지 검토 전 번호를 확인하고 필요하면 취소하세요. 사본 저장 후 전체 경로가 표시됩니다. 새 행은 먼저 가져와 검토하세요.

작업대에서 출처별 집계를 열거나 같은 저장소에서 `summary sales`를 실행하세요. 계정별 캠페인 단위가 기본이며 `--group-by source`로 계정별 합계를 봅니다. `--format csv --output report.csv`는 비공개 폴더에 새 파일을 만듭니다. `--since 2026-01-01T00:00:00+08:00 --until 2027-01-01T00:00:00+08:00`는 생성 시각 기준으로 시작은 포함하고 끝은 제외합니다. 없으면 수집 시각을 씁니다. 표시 가능한 양식만 집계하며 티켓과 일반 가져오기는 제외합니다. 캠페인이 없으면 미기록으로 표시합니다. `own_ad`는 자사 광고 수입니다. 승인 건의 현재 후속 상태를 집계하고 승인율은 승인 ÷ (승인 + 반려)로 계산합니다. 검토 전에는 화면에 아직 검토 전, JSON에 null, CSV에 빈칸으로 표시합니다. 계약률은 현재 계약 ÷ 전체 리드입니다. 각 분모가 30 미만이면 해당 비율에 안내가 표시됩니다. 건수가 많아도 인과관계나 투자 수익을 보장하지 않습니다. 작업대 날짜는 기기 시간대로 양 끝 날짜를 포함합니다. 최근 7일과 30일에는 오늘이 포함되며 전체를 선택하면 날짜가 초기화됩니다. 일괄 확인 시 문의 앞 96자를 확인하세요. 문의가 없으면 담당자 메모로 표시합니다.

가상 자료로만 시험했습니다. **실제 플랫폼에서 내려받은 파일로 검증하지 않았습니다.** 소스 루트에서 터미널을 열어 확인 필요 항목을 보존하는 새 작업을 만듭니다. 로컬 처리가 허용된 파일만 사용하세요.

**원본 놓기.** 가상 [ad-leads.xlsx](../examples/ad-leads.xlsx)로 연습하세요. 자사 광고 양식이면 주제 점수 50점이 부여됩니다. 문의 의도와 구매 및 홍보 표현으로 정렬합니다. 빈 메시지는 보존하고 제외 단어가 있으면 확인 대기로 보냅니다. 외부 자료는 `--keywords`로 거릅니다. 대화 시작, 정보 제공, 자동 인식 여부는 동의를 의미하지 않습니다. 시트는 `--sheet NAME`으로 선택합니다. 숨김 행도 포함됩니다. 압축 항목 256개, 압축 해제 후 16 MiB, 셀 10만 개까지이며 수식은 캐시 값만 읽습니다. 긴 번호는 처음부터 텍스트로 다시 내보내세요. 서식 변경으로 손실된 숫자는 복구되지 않습니다.

**열 확인.** 연결을 변경하고 원본을 다시 놓으세요. 출처 게시물, 광고 소재명, 광고 계획명을 보관하며 계획은 `campaign`으로 따로 저장합니다. 메시지 열이 없으면 상담원 메모와 태그는 `staff_note`로 표시합니다. 샤오훙수 열은 제공된 [외부 안내](https://www.xiao-ad.com/zx/1583.html)를 참고했으며 공식 형식은 미확인입니다. 거량, 텐센트 광고, 바이두의 客资编号, 推广计划, 转化时间 등은 추정입니다. 번호가 없으면 플랫폼 ID, 전화, 위챗 중 첫 값과 생성 시각으로 키 기반 가명을 만듭니다. 식별 값이나 생성 시각이 없어 번호를 만들 수 없는 행은 제외하고 미리보기와 결과에 건수, 행 번호, 이유를 표시합니다. 모든 행이 불완전하거나 거절 및 철회 번호를 알 수 없거나 번호 정밀도에 문제가 있으면 전체 처리를 중지합니다. 식별 열, 시각, 출처가 달라지면 번호가 달라질 수 있습니다. 열과 시트 이름, 계획 및 자유 서술에 개인정보를 넣지 마세요.

**전화 목록 만들기.** 검토 목록에서 열고 오늘 받은 파일을 다시 고르세요. 제안된 경로를 확인하세요. 이름이 같으면 번호를 붙이고 덮어쓰지 않습니다. 예제 승인 후 `python3 -I -S -B run.py --state "${LEAD_DIR:?}" writeback leads examples/leads.csv --source ads --output ~/calls.xlsx`를 실행해도 됩니다. 기본은 승인 건만 포함합니다. `--all`로 검토 및 확인 대기도 포함하거나 `--waiting-only`로 승인된 연락 전 항목만 선택하세요. 추가 열은 작업대 언어 또는 CLI `--lang zh|en|ko`(기본 중국어 간체)를 따르고 열 이름이 겹치면 번호를 붙입니다.

출처와 번호가 맞으면 태그나 메모가 바뀌어도 오늘 받은 행을 씁니다. 전화번호, 위챗, 식별 열의 변경은 따로 확인하세요. 열별 요약값이 없는 이전 기록은 비교 불가로 표시됩니다. `changed`, `contact_changed`, `unverified`의 건수와 원본 행 번호는 저장된 행에 해당합니다. `missing_approved`에서 표에 없는 승인 번호를 확인하고 기간을 늘려 다시 받으세요. 허가 불명, 거절, 철회, 반려, 만료, 삭제, 잘못된 출처, 미일치, 중복 번호는 제외합니다. 중복된 xs001 두 행은 모두 제외됩니다. 결과가 없으면 파일을 만들지 않습니다. 선택 시트의 머리글과 해당 행의 값만 원래 순서로 텍스트로 복사합니다. 수식, 스타일, 다른 시트는 복사하지 않습니다. 승인은 연락 허가가 아닙니다. 전화번호가 든 사본을 안전하게 관리하고 사용 후 삭제하세요.

**이전 저장소.** 백업 후 `adopt-ads TASK --source ads`로 확인 대기를 미리 보고 `--apply PLAN_ID`를 붙여 확정하세요. 엄격한 양식과 혼용된 출처는 구분할 수 없어 중단합니다. 구기록은 원본을 직접 확인하고 다시 가져와 첫 연결을 승인하세요. 0b32b21에서는 조회와 요약 내보내기가 가능하나 새 표시와 키, 사본 기능을 인식하지 못합니다. 재채점 및 백업은 새 버전에서 하세요.

<!-- example: leadPreview -->
```sh
LEAD_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${LEAD_DIR:?}" create leads geo
python3 -I -S -B run.py --state "${LEAD_DIR:?}" intake leads examples/leads.csv --lead-sheet --source ads --basis synthetic
```

`examples/leads.csv`의 미리보기는 입력 5행, 마지막 빈 행 하나, 검토 대기 4건, 중복 1건, 제외 0건입니다. 5행에는 메시지가 없습니다. 이름, 전화번호, 위챗 열은 저장하지 않습니다. 1행의 마스킹과 1~3행의 시차를 확인하세요. `plan_id` 64자를 복사해 다음 첫 줄을 실행한 뒤 붙여 넣고 나머지 세 줄을 실행하세요.

<!-- example: leadConfirm -->
```sh
read -r LEAD_PLAN
python3 -I -S -B run.py --state "${LEAD_DIR:?}" intake leads examples/leads.csv --lead-sheet --source ads --basis synthetic --apply "${LEAD_PLAN:?}" --confirm-batch
python3 -I -S -B run.py --state "${LEAD_DIR:?}" intake leads examples/leads.csv --lead-sheet --source ads --basis synthetic
python3 -I -S -B run.py --state "${LEAD_DIR:?}" intake-log leads
```

신규 4건 저장 후 다시 보면 신규 0건, 중복 5건입니다. `--discard-unmatched`를 써도 자사 광고 문의는 검토 대상으로 남습니다.

- `--lead-sheet`에서만 XLSX/CSV/TSV를 자동 감지합니다. 최대 1 MiB, 500행, 128열입니다. UTF-8, GB18030, BOM이 있는 UTF-16을 지원합니다. 인코딩이 모호하거나 HTML 파일이면 BOM이 있는 CSV UTF-8로 저장하세요. 초과하면 머리글을 유지해 나누고 철회부터 처리하세요. 현지 시각은 `--utc-offset=+09:00`처럼 실제 시차를 지정합니다. 파일, 매핑, 시차를 변경하면 다시 미리보세요.
- 자동 인식 필드는 `source_id`, `text`, `context`, `region`, `language`, `published`, `permission`입니다. 누락이나 중복 후보는 표시된 실제 열 이름으로 `{"text":"咨询原文"}` 같은 UTF-8 파일을 만들고 `--mapping`으로 지정하세요. 같은 이름은 먼저 바꾸세요. 열 이름이 화면에 나오므로 개인 정보를 넣지 마세요. 신원 및 연락처 열은 매핑할 수 없습니다. 제외 열에 별도 허가 항목이 없는지 확인하세요.
- 허가 열이 없을 때만 사용자가 저장 시 `--confirm-batch`를 추가합니다. 열이 있으면 행별로 `allowed`, `unknown`(빈칸 포함), `declined`, `withdrawn`을 적용합니다. 철회 시 같은 작업과 출처, 원래 번호를 사용하고 빈 메시지 열을 유지해 미리본 후 `--confirm-holds`로 확인하세요. 거절과 철회는 모든 버전에 적용됩니다. 번호 형식은 `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`입니다. 전화번호로 보이면 거절합니다. `XS001`과 `xs001`은 다릅니다. 이전 버전 `9f8844c`에서 대문자 번호를 읽고 검토하고 내보낼 수 있지만 기존 양식으로 철회할 수 없습니다. 새 리드 표를 사용하세요.
- 메시지와 맥락에서 감지된 전화번호, 표시가 있는 위챗과 QQ 계정, 이메일, 일반 링크를 `[contact removed]`로 바꿉니다. 처리한 본문과 맥락으로 중복을 확인합니다. 누락 및 숫자 오인 가능성이 있으니 원본을 직접 확인하세요. 기존 절차에는 감지한 소셜 계정에 대해 `possible_contact_rows` 경고만 추가합니다. `assess` 사유에 이런 계정을 넣으면 거절합니다.

- 작업대에서 번호나 문의 열을 찾지 못하거나 후보가 여러 개면 목록에서 열을 고르고 파일을 다시 선택해 미리보세요. 신원 및 연락처 열은 선택 목록에서 제외됩니다. JSON은 고급 설정에서 사용할 수 있습니다. 모든 열을 인식하지 못하면 인코딩부터 확인하세요. 한글 Windows의 CP949 파일이 깨져 보이면 원본을 BOM이 있는 CSV UTF-8로 다시 저장하세요.
- 是否同意联系 등 인식된 허가 열은 행별로 적용합니다. Y/N, true/false, 已同意, 已授权, 未同意, 未授权, 不允许도 지원합니다. 빈칸은 건너뛰고 알 수 없는 값은 처리를 중지합니다. 허가 후보마다 용도를 확인하세요. 작업대에서 선택하거나 CLI에서 허가 열을 매핑하세요. 허가와 무관한 열에만 `--not-permission "授权日期"`를 반복 지정할 수 있습니다. 제외 결정은 미리보기와 가져오기 기록에 남습니다. 변경하면 다시 미리보세요. 인식된 허가 열이 하나뿐이면 제외할 수 없습니다.
- 是否退订, Do not contact, 수신거부처럼 거부 여부를 묻는 열이 있으면 전체 처리가 중지됩니다. 예는 거부를 뜻하며 아니요나 빈칸도 동의를 뜻하지 않습니다. 원본 사본에서 거부하거나 구독을 취소한 행부터 제외한 뒤 해당 열을 삭제하고 다시 내보내세요. 열 연결, 제외 또는 일괄 확인으로 이 검사를 건너뛸 수 없습니다. 일반 허가 상태 열의 철회는 행별로 적용됩니다.
- 是否愿意被联系, 可否回访 열은 행별로 판단합니다. 愿意와 可以는 동의, 不愿意와 不可以는 거부입니다. 제외할 열의 셀 전체가 不愿意, refused, 거부 등 명확한 거절 표현이면 열의 용도를 확인해야 합니다. 긴 문장 안의 단어는 찾지 않습니다. 동의와 관련 없어 보이는 열에서 빈칸을 뺀 모든 값이 예/아니요, yes/no, true/false 등이면 `boolean_columns`에 표시합니다. 동의 여부와 무관한지 확인하고 진행하세요.
- 빈 행은 500행 한도에서 제외합니다. CLI의 `row`는 머리글 다음부터 1로 시작하며 빈 행도 번호를 차지합니다. 머리글이 없는 열은 값이 없어야 합니다. 거절과 철회는 그대로 적용합니다. 날짜와 시각에 중국어 연월일을 쓸 수 있고 초는 생략하거나 한 자리로 쓸 수 있습니다. 날짜나 시각만 있거나 유효하지 않으면 시각을 저장하지 않고 행 번호를 표시합니다. 작업대와 사본은 원본 행 번호를 쓰며 CLI 가져오기에도 `sheet_row`로 표시합니다. 기본 UTC 오프셋은 현재 기기 기준이므로 내보낸 지역에 맞게 바꾸세요. 비우면 시간대 없는 시각을 저장하지 않습니다. 이 설정은 번호에 영향을 주지 않습니다.
- 번호 양쪽 공백, 탭, 앞의 작은따옴표 및 `="7312345678"` 형태의 감싸기를 제거합니다. 대소문자와 앞자리 0은 유지합니다. 지수 표기는 원본 번호 열을 텍스트로 바꾼 다음 다시 내보내세요. 숫자로만 된 번호는 일반적인 중국과 한국 휴대폰 형식만 차단합니다. 구분 기호가 들어간 전화번호 형태도 차단합니다.
- 예산과 날짜 범위, 표시된 프로젝트 번호, 계약 번호, SKU와 모델 번호는 최대한 보존합니다. 위챗, QQ, 카카오톡, 텔레그램, LINE, 더우인, 샤오홍슈 계정은 微信号是, ID, 콜론, @ 등으로 판단합니다. 표시 없이 영문자만 있는 계정, 나뉜 번호, 薇❤, 企鹅号, 단독 TG나 V는 놓칠 수 있습니다. 누락과 오인을 직접 확인하세요.

<a name="desk"></a>

## 브라우저에서 실습하기

개발 버전 소스 루트에서 실행합니다. 데모는 포함된 가상 파일 두 개만 받아들이고 로컬 루프백에서만 연결을 받습니다.

<!-- example: intakeDemo -->
```sh
python3 -I -S -B run.py intake-demo
```

1. 터미널에 나온 임의 포트와 끝의 `/intake`를 포함한 주소 전체를 브라우저로 엽니다. **문의 양식** 아래에서 **묶음 미리보기**를 누릅니다. 입력 13행, 추가 예정 4건, 중복 1건, 제외 8건입니다. 검토 목록은 아직 비어 있습니다.
2. 확인 영역에서 7행의 `r1`이 명시적으로 거절한 것을 확인합니다. 새 번호 한 개가 차단되고 기존 항목은 숨겨지지 않습니다. 범위를 검토하고 체크한 다음 **확인 후 저장**을 누릅니다. 미리보기를 취소하고 처음부터 다시 해도 됩니다.
3. **검토 목록**에서 지역을 `CA`로 검색합니다. `g2`의 원문과 문맥, 80점의 근거를 봅니다. 돌아가서 2번을 선택하고 대기에서 승인으로 변경한 뒤 **선택 항목 검토**를 누릅니다. 승인 목록에서 **승인 내역 내보내기**를 열면 한 건입니다. 다운로드는 선택 사항입니다.
4. 목록에서 **양식 가져오기**를 열고 **철회 목록**을 미리 봅니다. `g2`와 `l1`에 적용하면 승인된 한 건이 숨겨집니다. 확인하면 목록에 3건이 남고 승인은 0건입니다. 처음 양식을 다시 미리 봐도 추가 예정은 0건입니다.

![양식 미리보기와 차단 번호별 영향 확인](media/intake-ko.png)

`Ctrl+C`로 종료하면 메모리 작업이 사라집니다. 이미 표시된 화면과 다운로드는 유지됩니다. 물류는 `python3 -I -S -B run.py intake-demo logistics`로 실행하세요. 첫 묶음에서 3건 추가, 1건 중복, 9건 제외입니다.

<a name="file"></a>

## 로컬 파일 또는 붙여넣기

별도 실습 저장소를 만듭니다. `--intake-source`와 `--intake-basis`를 함께 지정하면 미리보기와 저장, 차단 확인이 활성화됩니다. `--allow-review`와 `--allow-export`는 각각 검토와 전체 결과 다운로드에 필요한 선택 옵션입니다. 양식 입력을 끈 `desk`는 업로드를 받지 않습니다.

<!-- example: intakeDesk -->
```sh
DESK_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${DESK_DIR:?}" create sales geo --discard-unmatched
python3 -I -S -B run.py --state "${DESK_DIR:?}" desk sales --intake-source web --intake-basis synthetic --allow-review --allow-export
```

`examples/inquiries.csv`와 CSV를 선택하거나 TSV를 선택하고 아래 두 줄을 붙여 넣습니다. 두 방법 중 하나만 사용하세요. 사용 목적과 허가를 확인한 뒤 미리 봅니다. 예시 두 줄은 100점 한 건을 추가합니다. 사용자 지정 열은 매핑 영역에 매핑 파일의 JSON 내용을 붙여 넣으세요.

<pre>submission_ref	permission	service_request	region
demo_1	allowed	GEO quote	SG</pre>

서버는 미리보기를 한 개만 유지합니다. 새 미리보기, 확인, 취소, 5분 경과 또는 같은 작업과 출처의 관련 데이터 변경가 있으면 이전 미리보기는 무효입니다. 유효한 동안은 언어를 바꿔도 볼 수 있습니다. 차단할 번호가 두 개를 넘으면 영향 목록을 펼쳐 보세요. `plan_changed`가 나오면 다시 미리 봅니다. 결과를 받지 못했으면 재시도 전에 기록을 확인하세요.

`Ctrl+C`로 중지합니다. 이 저장소는 유지됩니다. 같은 터미널에서 아래 명령으로 묶음과 검토 목록을 확인하세요. 다시 시작할 때는 앞 명령 블록의 마지막 줄만 실행합니다.

<!-- example: intakeDeskLog -->
```sh
python3 -I -S -B run.py --state "${DESK_DIR:?}" intake-log sales
python3 -I -S -B run.py --state "${DESK_DIR:?}" list sales
```

## 독립 작업에서 실습

신뢰하는 소스 디렉터리에서 같은 Bash 또는 zsh 세션으로 실행합니다. `FORM_DIR`는 새 개인 실습 디렉터리입니다. 저장소의 [가상 문의](../examples/inquiries.csv)로 시작합니다. 기본 동작은 미리보기입니다.

<!-- example: intakeStart -->
```sh
FORM_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${FORM_DIR:?}" create sales geo --discard-unmatched
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries.csv --source web --basis synthetic
```

13건 중 신규 4건, 중복 1건, 제외 8건입니다. 거절한 `r1` 때문에 `new_holds`는 1이고 `would_hide`는 0입니다. `rows`의 처리 결과와 점수를 확인합니다. 다음 예시는 같은 인자로 다시 미리보기하여 `plan_id`를 가져옵니다. 이 단축 방법은 고정된 가상 자료에만 사용하세요. 자신의 자료는 미리보기를 직접 확인한 뒤 해당 식별자를 `--apply`에 넣습니다.

`rows`에서 `new_hold`를 확인하세요. 각 새 차단에는 데이터 행 번호, 숨길 버전 수와 승인 건수가 한 번만 표시됩니다. CLI의 행 번호는 표 머리글을 제외합니다.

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

양식과 티켓에서는 오류 행을 건너뛸 수 없습니다. 해석 가능한 묶음은 오류 행을 함께 표시합니다. 모두 수정 후 다시 미리 보세요. 고객 문장에는 로그인, 인증번호 표현과 목록 또는 수식 접두어를 쓸 수 있습니다. 참조 번호와 URL의 긴 숫자는 전화번호로 판단하지 않습니다. 본문과 맥락은 HS, HTS, 품목코드 등 명시된 최대 10자리 상품 코드를 허용합니다. 개인정보는 먼저 제거하세요. 양식, 티켓, 선택문은 전화번호로 보이는 숫자와 표시 없는 긴 숫자를 차단합니다. 유효한 연월일, 날짜 구간, 시간 포함 날짜, 1200-1500 kg처럼 단위가 있는 짧은 수량 범위는 허용합니다.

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

**업그레이드 충돌**　같은 작업과 플랫폼 이름에 예전의 미연결 기록이 있으면 미리보기와 적용 시 `source_conflict`가 발생합니다. 중지하고 기존 기록 및 내보내기를 확인하세요. 이 기록에는 철회가 적용되지 않았습니다. 프로그램은 기존 권한을 추측하거나 검토 상태를 변경하지 않습니다. 실습은 새 개인 저장소에서 시작하세요.
