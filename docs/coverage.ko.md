[简体中文](coverage.md) · [English](coverage.en.md) · **한국어**　·　[README](../README.ko.md)

# RUNE 기능 및 검증 범위

이 버전은 로컬에서 가상 입력으로만 검증했습니다. [빈 목록 실습](../README.ko.md#guided) 후 [검증 기록](acceptance.md#ko)과 [공개 조건](milestones.ko.md)을 확인하세요. [예시 화면](media/desk-ko.png)은 자체 도구와 가상 자료로 만들었습니다.

## 현재 가능한 작업

| 상태 | 기능 | 검증 범위 |
| --- | --- | --- |
| **구현** | [가져오기와 중복 처리](guide.ko.md#plan) | GEO, 국제 물류와 사용자 지정 지역 및 업종 규칙. CSV, JSON, 수동 선택문, 로컬 RSS / Atom 및 가상 조달 XML을 처리합니다. 작업별로 중복을 제거하며 본문이나 맥락이 바뀌면 별도 버전으로 남습니다. |
| **구현** | [로컬 양식과 철회](intake.ko.md) | CSV, TSV, JSON 파일 또는 붙여넣기 후 미리 보고 적용합니다. 거절 또는 철회 시 작업과 출처, 번호별로 모든 버전을 숨깁니다. 원문은 남고 예전 사본도 계속 읽을 수 있습니다. |
| **구현** | [작업 화면과 검토](../README.ko.md#guided) | 출처, 원문, 일치 단어와 점수 내역을 확인합니다. 일괄 승인, 반려, 대기 복귀 후에도 원본과 검토 이력은 로컬에 남습니다. |
| **구현** | [내보내기](guide.ko.md#export) | CLI와 작업 화면은 여러 페이지의 승인 항목을 JSON 또는 CSV로 저장합니다. MCP는 별도 허용 시 제한된 JSON을 반환합니다. 페이지 요약에는 대기 항목도 들어갈 수 있습니다. 발췌문만으로도 식별이 가능할 수 있습니다. |
| **부분 구현** | [도구와 호스트](agents.ko.md) | 로컬 CLI와 MCP 표준 입출력을 검증했습니다. 호스트 설정 예시와 이전 점검은 별도 표시합니다. Skill 설치, 플러그인 패키징, 요금제 간 검증은 하지 않았습니다. |
| **부분 구현** | [브라우저 입력](browser.ko.md) | 사용자가 제공한 선택문과 고정 HTML 한 페이지로 중단, 속도 제한, 로컬 기록을 실습합니다. 실제 에이전트 브라우저 연동은 향후 과제입니다. 로그인, 권한 확인, 인증 또는 속도 제한 발생 시 중단합니다. |
| **미연결** | [소셜 플랫폼](channels.ko.md) | 플랫폼 11개, 오프라인 규격 15개, 실제 연결 0개입니다. 요청과 응답은 로컬 가상 데이터로만 시험했습니다. 실제 권한, 지역, 할당량, 요금, 가용성과 제한 정책 적용 여부는 미확인입니다. |
| **미구현** | 연락과 모니터링 | 로그인, 다중 계정 운영, 정기 수집, 알림, 좋아요, 팔로우, 댓글, 쪽지, 친구 요청, 예약, 마케팅 발송 기능이 없습니다. 검토를 승인해도 해당 권한은 생기지 않습니다. |

## 참고 시나리오 대조

참고 이미지 순서에 맞춘 12가지 시나리오입니다. 요구 기능과 확인된 결과를 분리했습니다. 원본 이미지, 사적인 대화, 견적 및 계정 정보는 제외했습니다. 화면 건수만으로 고유 고객 수를 알 수 없습니다.

| 번호 | 참고 기능 | 미확인 범위 | RUNE 구현 |
| --- | --- | --- | --- |
| [P01](#p01) | 작업 상세, 검토 건수, 지역과 조건 단어 | 발견 경로, 활동도, 고유 인원 | **부분 구현** · 규칙, 건수, 근거와 검토 상태를 확인하고 본문 또는 별명으로 차단합니다. 프로필 사진 다운로드, 원격 작업 상태와 활동 추론은 없습니다. |
| [P02](#p02) | 별명, 소개, 지역과 문의 필터, 일괄 처리 및 다운로드 | 원래 아이콘 동작과 출력 형식 | **부분 구현** · 네 가지 필터, 입력된 반응 수치, 새로고침, 페이지 이동, 일괄 검토와 페이지 JSON을 지원합니다. 승인은 별도 내보내기입니다. 지역은 입력값이며 IP로 추론하지 않습니다. |
| [P03](#p03) | 더우인, 샤오홍슈, 콰이쇼우의 키워드 및 게시물별 문의 | 계정 권한, 지연 시간 및 전환 | **부분 구현** · 단어 목록, 날짜 범위와 출처 링크를 지원합니다. 각 플랫폼은 가상 규격으로만 시험했습니다. 계정, 실시간 관찰, 자동 반응과 과금은 없습니다. |
| [P04](#p04) | 기간, 조건 단어, 차단 단어 및 정렬 | 플랫폼 내 활동 기간과 수집 빈도 | **부분 구현** · 지역과 단어를 지정하고 발행 시각으로 필터링 및 정렬합니다. 사용자의 활동 시각을 추론하지 않습니다. |
| [P05](#p05) | 문의, 반응 수치, 지역, 발행 시각과 출처 링크 | 페이지 이동, QR 및 삭제 | **부분 구현** · 근거, 시각, 반응 수치, 일치 단어와 일반 텍스트 링크를 보고 직접 복사할 수 있습니다. 대기 복귀와 반려를 지원합니다. QR 생성, 자동 이동과 물리적 삭제는 없습니다. |
| [P06](#p06) | 여러 지역과 출처의 문의 | 플랫폼 범위와 협력 관계 | **부분 구현** · 다국어 작업 화면과 가상 채널 예시입니다. 영상 재생, 실제 플랫폼 연결과 마케팅 대행은 하지 않았습니다. |
| [P07](#p07) | 가격 문의 선별과 일치 이유 설명 | 모델 사용 및 연락 방식 | **부분 구현** · 문의와 점수를 규칙에 따라 설명하고 실습을 제공합니다. 자동 연락, 제품 활성화 및 판매 라이선스 시스템은 없습니다. |
| [P08](#p08) | 추천, 주소, 가격 등 사용자 정의 의향 유형 | 구매 확률과 비용 절감 | **부분 구현** · 업종 및 의향 단어를 바꾸고 근거를 확인합니다. 프로젝트 유료 제한이나 성과 추정은 없습니다. |
| [P09](#p09) | 최근 수요, 키워드 제안과 검토 메모 | 최신성, 답장률과 전환율 | **부분 구현** · 시간 필터, 새 작업의 단어 설정과 검토 메모를 제공합니다. 쪽지, 자동 추천 및 후속 연락 기능은 없습니다. |
| [P10](#p10) | 지역 및 언어별 업종 규칙 | 실제 지원 지역, 계약과 과금 | **미확인** · 지역, 언어 필드와 업종을 설정할 수 있습니다. 유료 버전 구분, 계약 관리 또는 갱신 검증은 없습니다. |
| [P11](#p11) | 필터링, 근거 이력, 예약 및 후속 관리의 범위 | CRM, 규정 준수와 정책 적용 | **부분 구현** · 원문과 검토 이력을 확인합니다. 개인 프로파일링, 예약, 사후 관리, 연락과 정책 보증은 없습니다. |
| [P12](#p12) | TikTok, Facebook, Instagram, YouTube의 출처 형식, 선별과 상호작용 | 실제 권한, 연속 실행 및 고객 획득 비용 | **부분 구현** · 네 채널 모두 오프라인 규격이 있습니다. 게시물 목록과 격리 예시는 점수 대상에 포함되지 않습니다. 쿠키 로그인, 계정 가져오기 및 자동 반응은 없습니다. |

## 관련 검증

[CLI 및 작업 화면](../tests/check.py), [가상 규격](../tests/contracts.py), [전체 내보내기 과정](../tests/exports.py), [안내서 실습](../tests/guides.py)에서 아래 검사를 찾을 수 있습니다. 이 프로젝트만 검증합니다. `python3 -I -S -B verify.py --full`로 전체 검사를 실행하세요.

- <a name="p01"></a>**P01**　`Review.test_screening` · `Browser.test_loopback`
- <a name="p02"></a>**P02**　`Review.test_search_fields` · `Workflow.test_desk_selection_and_bulk_review`
- <a name="p03"></a>**P03**　`Contracts.test_registry_is_offline_and_all_samples_are_executable` · `Review.test_no_vendor`
- <a name="p04"></a>**P04**　`Review.test_fractional_precision_and_time_ranges` · `Review.test_profiles_and_evidence`
- <a name="p05"></a>**P05**　`Review.test_author_work_and_arrival` · `Review.test_versions_and_review`
- <a name="p06"></a>**P06**　`Workflow.test_guided_from_empty` · `Contracts.test_registry_is_offline_and_all_samples_are_executable`
- <a name="p07"></a>**P07**　`Review.test_profiles_and_evidence` · `Walkthrough.test_quick_start`
- <a name="p08"></a>**P08**　`Review.test_screening` · `Documentation.test_license_and_provider_disclosures`
- <a name="p09"></a>**P09**　`Review.test_versions_and_review` · `Review.test_fractional_precision_and_time_ranges`
- <a name="p10"></a>**P10**　`Review.test_profiles_and_evidence` · `Workflow.test_guided_from_empty`
- <a name="p11"></a>**P11**　`Review.test_invalid_rollback` · `Review.test_no_vendor`
- <a name="p12"></a>**P12**　`Contracts.test_catalogs_are_not_leads` · `Contracts.test_youtube_quota_and_video_identity`

## 이미지로 판단할 수 없는 사항

[공개 자료 및 REA 분석(중국어)](reference-analysis.md)은 근거의 한계를 설명합니다. 참고 제품의 런타임, 서버 동작, 사업 성과에 대한 독립적인 증거는 없습니다. REA는 실행하지 않았습니다. RUNE은 명시적인 규칙으로 점수를 계산합니다. 동의어 처리, 언어 간 정확도와 전환 확률은 평가하지 않았습니다.

X, Reddit, Threads는 추가 요청입니다. [권한과 할당량(중국어)](roadmap.md), [브라우저 제한](browser-access.ko.md), [로컬 중단 및 기록 테스트](../tests/browser.py), [프로젝트 라이선스](../LICENSE)를 참고하세요. 조건은 지역과 시점에 따라 달라질 수 있습니다. 허가나 이용 제한이 나타나면 중단하세요. 계정 제한 가능성이 있습니다.
