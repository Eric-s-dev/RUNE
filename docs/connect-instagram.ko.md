[简体中文](connect-instagram.md) · [English](connect-instagram.en.md) · **한국어** · [README](../README.ko.md)

# Instagram 소유 미디어 댓글

Windows 검증 대기 중입니다. 기본 제목 읽기, WebKit 데모, 키체인은 macOS 전용입니다. Windows에서는 POSIX 전체 시간 제한을 적용할 수 없어 계정 연결과 TED 실시간 검색이 비활성화됩니다. `python3 -I -S -B browser/ted_search.py --demo`로 오프라인 연습을 하세요.

구현 완료, 실제 계정 검증 전입니다. 상호작용 검토 전용입니다. 점수는 텍스트와 작업 규칙의 일치도를 나타냅니다. 댓글과 검토 승인은 마케팅 동의를 의미하지 않습니다. 비개인 자료 처리 권한이 있을 때만 진행하세요. 작업대와 MCP는 연결하거나 인증 정보를 읽을 수 없습니다.

## 로그인과 앱

1. [Meta 개발자](https://developers.facebook.com/apps/)에 직접 로그인해 개발자로 등록하세요. 소유하거나 관리하는 공개 비즈니스 또는 크리에이터 계정을 준비하세요. 앱 역할이 있고 해당 계정만 사용하는 경우 일반적으로 앱 검수 없이 Standard Access로 충분합니다. 휴대전화, 2단계 인증이나 사업자 정보 요청은 직접 처리하세요. 게시 또는 외부 계정 지원에는 비즈니스 인증과 검수가 필요할 수 있으며 이 절차에서 제외합니다.

2. Create App → Other → Business → App name / Contact email → Create app → Instagram → Set up → API setup with Instagram business login → Add account → Instagram Login → Generate token.

3. API setup with Instagram login 등 화면 이름이 다를 수 있습니다. 계정과 `instagram_business_basic`, `instagram_business_manage_comments`를 확인하세요. 대시보드 토큰은 보통 60일간 유효합니다. 두 번째 권한은 댓글 관리가 가능하지만 이 도구는 GET만 보냅니다. 계정, 권한, 목적이 다르면 중단하세요. 게시 및 메시지 기능은 켜지 마세요.

## 로컬 인증 정보

개인 터미널에서 이번 프로세스의 숨김 입력만 사용하세요. 녹화하거나 모델에 보내지 마세요. macOS `security -w`는 `getpass(3)`을 사용합니다. 로컬 설명서에는 128자 제한이 있어 긴 토큰이 잘릴 수 있습니다. `instagram save`와 `--keychain`을 비활성화했습니다. 아래 명령은 기존 항목 확인과 삭제 전용입니다. 제공자 측 권한도 따로 취소하세요.

<!-- example: instagramKeys -->
```sh
python3 -I -S -B browser/connect.py instagram status
python3 -I -S -B browser/connect.py instagram delete
```

Meta 오류는 고정 분류와 유효한 숫자 `code`, `error_subcode`만 표시합니다. 190은 보통 인증 정보가 잘못됐거나 만료된 경우입니다. 하위 코드 459, 464는 본인 확인이 필요합니다. 권한 부족이나 앱 제한 시 중단하세요. 필드 진단에는 알려진 필드 이름과 유형만 표시하고 값은 제외합니다. 생성자에게만 owner가 반환될 수 있습니다. 누락되거나 일치하지 않으면 중단합니다. v27.0 문서의 REELS는 media_product_type 항목이며 media_type은 IMAGE, VIDEO, CAROUSEL_ALBUM만 명시합니다.

본문 누락, 공백, 웹 접근 제한 문구, 안전하지 않은 텍스트는 개별적으로 건너뛰고 `skipped`에 유형별로 집계합니다. 연락처 등 민감한 내용은 `blocked`에 집계합니다. 요청하지 않은 신원 필드가 있으면 전체 처리를 중단합니다.

온라인 `--run`마다 새 미리보기가 표시됩니다. 범위와 권한을 확인하고 해당 실행의 `scope_digest`를 붙여 넣은 다음 숨김 입력란에 인증 정보를 넣으세요. 이전 미리보기는 재사용할 수 없습니다. `~/.rune-reads/`에 플랫폼별로 작업자 코드, 시각, 해시, 결과만 기록합니다. 다음 허용 시각과 시간대는 `next_allowed_at`에 표시됩니다. 성공, 잘못된 인증 정보, 로컬 검증 실패, 필드나 매개변수 오류, 네트워크 오류, 시간 초과, 5xx 발생 후 최소 60초 대기합니다. 복구 가능한 오류가 연속 세 번 발생하거나 접근 거부, 앱 제한, 본인 확인 요구, 요청 한도, 리디렉션 또는 알 수 없는 서버 오류가 발생하면 최소 24시간 중단합니다. 원인을 확인한 뒤 직접 다시 승인하세요. 실행당 네트워크 시간은 30초 이내입니다. 요청당 15초, 64 KiB이며 리디렉션과 재시도는 없습니다. 로그나 프록시를 바꿔 우회하지 마세요.

## 미디어 선택 및 가져오기

저장소 루트에서 실행하세요. 첫 줄은 미리보기이며 두 번째 줄에서 확인을 시작합니다. UTC 시각과 유형으로 홍보하지 않은 본인 게시물을 골라 `media` 해시를 복사하세요. 홍보 게시물에는 광고 댓글도 포함될 수 있습니다. 불확실하면 중단하세요.

<!-- example: igMedia -->
```sh
python3 -I -S -B browser/connect.py instagram media
python3 -I -S -B browser/connect.py instagram media --run
```

기본 저장소의 새 GEO 작업 예시입니다. 기존 작업은 생성 단계를 건너뛰고 이름을 바꾸세요. 둘째 줄은 로컬 보관 기간만 설정합니다. 확인 후 `plan_id`를 입력하세요. 이미 1~30일이면 생략합니다. 더 길면 새 작업을 만들거나 신중하게 단축하세요. `MEDIA_DIGEST`를 바꾸고 직전 읽기 성공 후 60초 이상 지나 셋째 줄을 실행하세요. 로컬 미리보기와 목적을 확인하고 새 가져오기 계획 해시를 입력하거나 Enter로 취소하세요. 승인 전에는 내보내기가 비어 있습니다.

<!-- example: igImport -->
```sh
python3 -I -S -B run.py --operator local create igreview geo
python3 -I -S -B browser/connect.py instagram retention --task igreview --run
python3 -I -S -B browser/connect.py instagram comments --task igreview --media MEDIA_DIGEST --run
python3 -I -S -B run.py --operator local desk igreview --allow-review
python3 -I -S -B run.py export igreview
```

작업대는 Ctrl+C로 종료합니다. `instagram_interaction` 출처는 로컬 검토 전용입니다. [철회](intake.ko.md) 시 기록의 `source_id`를 submission_ref로, withdrawn을 permission으로 사용하세요. 만료 시 숨김 처리됩니다. 만료 및 철회 기록은 [삭제](lifecycle.ko.md)를 미리 보고 확인하세요. 기존 내보내기는 별도 처리하세요. 플랫폼 삭제는 자동 동기화되지 않습니다.

## 범위와 취소

매번 /me와 owner를 대조합니다. 미디어와 최상위 댓글은 각각 20개씩 최대 두 페이지입니다. 목록은 최대 3회, 댓글은 최대 5회 요청합니다. after 커서만 사용합니다. 댓글 ID, 시각, 본문만 요청하고 작성자와 답글은 제외합니다. 연락처 검사가 누락될 수 있으니 개인정보가 있으면 취소하세요. Meta 예시에 따라 Bearer 헤더만 사용합니다. 이 Instagram Login 경로는 실측 전이며 URL로 토큰을 보내지 않습니다.

취소하려면 [Instagram](https://www.instagram.com/) 설정 → Website permissions → Apps and websites → Active → 앱 → Remove를 선택하세요. 개발자 대시보드의 Instagram 설정 또는 App Roles에서도 계정을 제거하세요. 화면 이름은 달라질 수 있습니다. 권한이 사라졌는지 확인하세요.

[Access](https://developers.facebook.com/documentation/instagram-platform/overview) · [Setup](https://developers.facebook.com/documentation/instagram-platform/create-an-instagram-app) · [Token](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/get-started) · [Graph version](https://developers.facebook.com/docs/graph-api/guides/versioning/) · [Meta Postman](https://www.postman.com/meta/instagram/documentation/6yqw8pt/instagram-api) · [Media](https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media) · [Owner](https://developers.facebook.com/documentation/instagram-platform/reference/instagram-media) · [Comments](https://developers.facebook.com/documentation/instagram-platform/comment-moderation) · [Pagination](https://developers.facebook.com/docs/graph-api/results) · [Meta errors](https://developers.facebook.com/docs/graph-api/guides/error-handling/) · [Limits](https://developers.facebook.com/docs/graph-api/overview/rate-limiting/) · [Apple SecurityTool](https://github.com/apple-oss-distributions/Security/blob/main/SecurityTool/macOS/keychain_add.c)
