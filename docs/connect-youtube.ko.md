[简体中文](connect-youtube.md) · [English](connect-youtube.en.md) · **한국어** · [README](../README.ko.md)

# YouTube 공개 동영상 연결 확인

Windows 검증 대기 중입니다. 기본 제목 읽기, WebKit 데모, 키체인은 macOS 전용입니다. Windows에서는 POSIX 전체 시간 제한을 적용할 수 없어 계정 연결과 TED 실시간 검색이 비활성화됩니다. `python3 -I -S -B browser/ted_search.py --demo`로 오프라인 연습을 하세요.

구현 완료, 실제 프로젝트 검증 전입니다. 프로젝트 소유자의 로컬 확인 전용입니다. videos.list를 한 번 호출해 지정한 영상의 공개 여부만 확인합니다. 댓글, 작성자, 명단, 채점, 결합, 내보내기는 지원하지 않습니다. 고객 발굴만 필요하다면 이 절차를 생략하세요.

## 이용 약관 및 개인정보 처리방침

RUNE는 YouTube API Services를 사용합니다. 사용 시 [YouTube 서비스 약관](https://www.youtube.com/t/terms)에 동의하게 됩니다. [Google 개인정보처리방침](https://policies.google.com/privacy)도 확인하세요. 실행하거나 키를 저장하기 전 동의해야 합니다. 본인 전용 프로젝트 키만 사용하세요. Google은 동영상 ID, 키, 요청 헤더, 네트워크 주소를 받습니다. 공개 여부는 메모리에서 확인합니다. OAuth, 로그인 정보, 쿠키, 광고, 다른 제삼자 서비스는 사용하지 않습니다. 아래 감사 메타데이터만 자동 삭제 없이 로컬에 남으며 키체인 저장은 선택 사항입니다. 로컬 작업자가 데이터와 삭제 요청을 관리합니다. 타인에게 서비스를 제공하거나 프로젝트를 공유하지 마세요.

## 소유자 설정

1. 본인 Google 계정으로 [Cloud Console](https://console.cloud.google.com/)에 로그인하세요. 이 클라이언트 전용 프로젝트 하나를 선택하세요. 없다면 프로젝트 선택 → New Project → Create 순서입니다. 휴대전화, 2단계 인증 또는 조직 관리자 승인이 필요할 수 있습니다. 결제나 할당량 구매 요청 시 중단하세요.

2. [YouTube Data API v3](https://console.cloud.google.com/apis/library/youtube.googleapis.com) → Enable → [Credentials](https://console.cloud.google.com/apis/credentials) → Create credentials → API key → Edit → API restrictions → Restrict key → YouTube Data API v3 → Save.

3. 화면 이름은 다를 수 있습니다. 가능하면 출발지 IP도 제한하세요. 제한이 적용됐는지 확인하고 키를 복사하세요. 로그인 비밀번호를 입력하지 마세요. 취소 시 Credentials에서 해당 키 → Delete를 선택해 확인하고 비활성화 여부를 확인하세요. 다른 키는 삭제하지 마세요.

## 로컬 인증 정보

개인 터미널에서 녹화 없이 이번 프로세스의 숨김 입력란에만 붙여 넣으세요. 채팅, 모델, 인수, 환경 변수에 넣지 마세요. 아래 macOS 키체인 명령은 저장, 존재 확인, 삭제 순서입니다. 필요한 명령만 실행하세요.

<!-- example: youtubeKeys -->
```sh
python3 -I -S -B browser/connect.py youtube save
python3 -I -S -B browser/connect.py youtube status
python3 -I -S -B browser/connect.py youtube delete
```

저장 시 시스템이 입력을 요청하며 기존 항목을 덮어쓰지 않습니다. 읽을 때 `--keychain`을 붙이고 매번 허용을 선택하세요. 항상 허용은 선택하지 마세요. 제공자 쪽 권한도 별도로 취소하세요.

온라인 `--run`마다 새 미리보기가 표시됩니다. 범위와 권한을 확인하고 해당 실행의 `scope_digest`를 붙여 넣은 다음 숨김 입력란에 인증 정보를 넣으세요. 이전 미리보기는 재사용할 수 없습니다. `~/.rune-reads/`에 플랫폼별로 작업자 코드, 시각, 해시, 결과만 기록합니다. 다음 허용 시각과 시간대는 `next_allowed_at`에 표시됩니다. 성공, 잘못된 인증 정보, 로컬 검증 실패, 필드나 매개변수 오류, 네트워크 오류, 시간 초과, 5xx 발생 후 최소 60초 대기합니다. 복구 가능한 오류가 연속 세 번 발생하거나 접근 거부, 앱 제한, 본인 확인 요구, 요청 한도, 리디렉션 또는 알 수 없는 서버 오류가 발생하면 최소 24시간 중단합니다. 원인을 확인한 뒤 직접 다시 승인하세요. 실행당 네트워크 시간은 30초 이내입니다. 요청당 15초, 64 KiB이며 리디렉션과 재시도는 없습니다. 로그나 프록시를 바꿔 우회하지 마세요.

저장소 루트에서 `VIDEO_ID_HERE`를 공개 동영상의 11자리 ID로 바꾸고 한 줄씩 실행하세요. 첫 줄은 미리보기입니다. 둘째 줄에서는 약관과 개인정보 처리방침에 동의하면 YES를 입력한 뒤 해시를 확인하고 안내를 따르세요.

<!-- example: ytCheck -->
```sh
python3 -I -S -B browser/connect.py youtube check --video VIDEO_ID_HERE
python3 -I -S -B browser/connect.py youtube check --video VIDEO_ID_HERE --run
```

## 댓글 기반 고객 발굴을 제외한 이유

공개 댓글은 기술적으로 프로젝트 키로 조회할 수 있습니다. 정책 III.A, III.D.1, III.E.2, III.E.4.d/h, III.I, III.L과 가이드는 개인정보 수집, 집계, 출처 간 결합, 파생 지표, 괴롭힘을 제한합니다. 사용자 승인 없이 얻은 API 데이터는 임시 저장 후 30일 이내에 삭제하거나 새로 받아야 합니다. 가이드는 일부 YouTube 전용 기본 계산을 허용합니다. 별도 분석 승인을 가정하지 않습니다. 독립적 댓글 표시가 전면 금지된 것은 확인되지 않았습니다. 출처 간 잠재 고객 채점은 이 조건에 맞지 않아 댓글 본문도 요청하지 않습니다. 두 list 메서드는 요청당 1단위이며 관련 API의 기본 일일 공유 한도는 10,000단위입니다. 실제 프로젝트 설정을 확인하세요.

[Policies](https://developers.google.com/youtube/terms/developer-policies) · [Guide](https://developers.google.com/youtube/terms/developer-policies-guide) · [videos.list](https://developers.google.com/youtube/v3/docs/videos/list) · [commentThreads.list](https://developers.google.com/youtube/v3/docs/commentThreads/list) · [Quota](https://developers.google.com/youtube/data/determine_quota_cost) · [Key header](https://cloud.google.com/docs/authentication/api-keys-use) · [API errors](https://developers.google.com/youtube/v3/docs/core_errors) · [YouTube errors](https://developers.google.com/youtube/v3/docs/errors)

서버 오류는 고정 오류 분류와 유효한 숫자 코드, 알려진 `reason`만 표시합니다. keyInvalid는 프로젝트 키 오류, quotaExceeded는 할당량 소진을 뜻합니다.
