[简体中文](costs.md) · [English](costs.en.md) · **한국어**　·　[README](../README.ko.md)

# 무료 사용과 외부 서비스 비용

**RUNE은 전체 소스를 무료로 제공합니다.** 작업 화면, CLI, MCP 서버, 스킬, 업종별 설정과 모든 어댑터가 포함됩니다. 플랫폼, 문의 건수, 계정 수에 따른 자체 과금이나 활성화 코드가 없습니다. [소스 저장소](https://github.com/Eric-s-dev/RUNE)를 확인하세요.

## 외부 서비스를 쓰지 않고 확인하기

[README](../README.ko.md)에서 Python과 SQLite 환경을 확인한 뒤 저장소 최상위 디렉터리에서 아래 명령을 실행하세요. 의존성 설치, 회원 가입, 호스트 설정, 인증 정보가 필요하지 않습니다. 데이터베이스를 만들지 않고 표준 출력으로 JSON을 표시합니다.

<!-- example: costCheck -->
```sh
python3 -I -S -B run.py sources
```

최상위에서 `network: false`, `connected: []`, `access`를 확인하세요. 이름이 같은 읽기 전용 MCP 도구도 같은 필드를 반환합니다. 어떤 로컬 연동 규격을 선택해도 정책은 동일합니다.

<!-- example: costFields -->
```json
{
  "license": "GPL-3.0-only",
  "project_fee": 0,
  "platform_paywall": false,
  "project_registration_required": false,
  "offline_api_key_required": false,
  "offline_model_required": false,
  "hosting_required": false,
  "third_party_costs": "provider_dependent",
  "guides": {
    "zh": "docs/costs.md",
    "en": "docs/costs.en.md",
    "ko": "docs/costs.ko.md"
  }
}
```

기존 컴퓨터에서 [로컬 데모](../README.ko.md)로 가져오기, 규칙 기반 점수 계산, 중복 제거, 검토와 내보내기를 할 수 있습니다. 작업 화면은 로컬 루프백 주소에서만 여세요. 프로그램은 모델 호출, 구독 인증 정보 조회, 유료 API 자동 전환, 클라우드 자원 생성을 하지 않습니다. 기기, 전력, 통신, 기존 구독 비용은 각자의 이용 조건에 따릅니다.

## 플랫폼 연동 전 확인할 사항

2026-12-17 KST 기준 공개 자료를 확인한 후보 경로입니다. **플랫폼 11개, 오프라인 규격 15개, 실제 연결 0개**입니다. 첫 열에서 지역, 할당량, 격리 범위, 미확인 사항을 볼 수 있습니다. 요금, 허용 목적이나 지역 자격을 확인할 수 없다면 무료 또는 승인 상태로 간주하지 마세요.

| 채널 및 근거 | 외부 서비스 이용 요건 | 요금 또는 할당량 |
| --- | --- | --- |
| [샤오홍슈](roadmap.md#xiaohongshu) | 판매자 본인의 미니 프로그램으로 들어온 [고객 문의](https://miniapp.xiaohongshu.com/doc/DC897608)에 한해 서버 설정이 필요합니다. | 메시지 요금 미확인. 콜백 서버 비용은 별도입니다. |
| [더우인](roadmap.md#douyin) | 미니 앱에서 [동영상 댓글 권한](https://developer.open-douyin.com/docs/resource/zh-CN/mini-app/develop/server/basic-abilities/video-id-convert/video-review-data/comment-list)을 신청하고 이용자에게 `ma.item.comment` 승인을 받아야 합니다. | 가격과 실제 잔여 할당량 미확인. |
| [위챗](roadmap.md#wechat) | 여기서는 [텐센트 클라우드 고객센터](https://cloud.tencent.com/document/product/679/88892)를 거치는 관리자 승인 경로만 다룹니다. | 해당 [대화 콜백](https://cloud.tencent.com/document/product/679/116644)은 고급 고객 서비스 요금제 또는 해당 요금제의 유효한 체험 기간이 필요합니다. |
| [콰이쇼우](roadmap.md#kuaishou) | 자체 양식과 [동영상 목록 권한](https://open.kuaishou.com/platformDocs/other/commonProblem)을 구분합니다. [프로필 연결](https://open.kuaishou.com/docs/develop/functionAccessGuide/profileMount)에는 별도 자격 및 용도 제한이 있습니다. | 두 경로 모두 요금 미확인. |
| [TikTok](roadmap.md#tiktok) | [양식 연결](https://ads.tiktok.com/resources/help/article/how-to-set-up-one-click-crm-integration-for-google-sheets?redirected=2)에는 광고 관리자와 시트 접근 권한이 필요합니다. [동영상 목록](https://developers.tiktok.com/doc/tiktok-api-v2-video-list)에는 별도 `video.list` 승인이 필요합니다. | [광고비](https://ads.tiktok.com/help/article/budget?lang=en) 별도. [Sheets API](https://developers.google.com/workspace/sheets/api/limits)는 추가 요금 없이 할당량을 적용합니다. 목록 요금 미확인. |
| [Facebook](roadmap.md#facebook) | [승인된 양식](https://developers.facebook.com/documentation/ads-commerce/marketing-api/guides/lead-ads/retrieving)은 `leads_retrieval` 등과 페이지 및 담당자 자격이 필요합니다. | [광고비](https://www.facebook.com/business/ads/pricing) 별도. 조회 요금 미확인. |
| [Instagram](roadmap.md#instagram) | [프로페셔널 계정](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/comment-moderation/)의 자체 게시물 댓글 조회에는 관련 권한과 적절한 접근 등급이 필요합니다. | 조회 요금 미확인. 광고를 집행한다면 비용은 별도입니다. |
| [Threads](roadmap.md#threads) | 자체 게시물의 [답글 조회](https://developers.facebook.com/docs/threads/retrieve-and-manage-replies/)에 `threads_basic`과 `threads_read_replies`가 필요합니다. | 가격 및 실제 할당량 미확인. |
| [YouTube](roadmap.md#youtube) | [Google 프로젝트 인증 정보](https://developers.google.com/youtube/v3/getting-started)가 필요하며 사용자 승인 방식에는 OAuth가 필요합니다. | `commentThreads.list`는 페이지마다 [할당량 1단위](https://developers.google.com/youtube/data/determine_quota_cost?hl=en)를 사용합니다. 사용량을 세는 단위입니다. |
| [X](roadmap.md#x) | 승인된 계정이 받은 [멘션](https://docs.x.com/x-api/users/get-mentions)만 대상으로 하며 읽기 권한이 필요합니다. | [종량제](https://docs.x.com/x-api/getting-started/pricing)입니다. 크레딧, 예산, 속도 제한을 따로 확인하세요. |
| [Reddit](roadmap.md#reddit) | [데이터 이용](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy)은 사전 승인, 상업적 사용은 명시적인 서면 승인이 필요합니다. | [Data API 약관](https://redditinc.com/policies/data-api-terms)은 요금 부과 권리를 유보합니다. Devvit 이벤트 요금과 약관은 별도 확인이 필요합니다. |

외부 서비스 요금을 내더라도 프로젝트에서 추가로 열리는 기능은 없습니다. 결제, 공개 상태, 로그인만으로 이용 목적에 대한 승인이 성립하지 않습니다. 로그인 요청, 추가 인증, 접근 거부, 속도 제한, 불확실한 권한이 나타나면 중지하세요. 자동으로 브라우저로 전환하지 않습니다. [채널 실습](channels.ko.md)과 [브라우저 권한](browser-access.ko.md)을 참고하세요.

## 에이전트, 모델과 호스팅

1. **코딩 에이전트.** [MCP](agents.ko.md)를 연결해도 구독이 신청되지 않습니다. 호스트는 요금제 한도를 사용하거나 도구 결과를 외부 모델에 보낼 수 있습니다. 예를 들어 [Codex 사용 한도](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)는 요금제마다 다릅니다. 로컬 검토에는 독립 실행 화면이나 CLI를 사용하세요.
2. **모델 API.** 자체 규칙으로 점수를 계산하며 모델을 사용하지 않습니다. 외부 모델을 직접 선택할 경우 제공 업체, 데이터 전송 대상, 요금을 확인하세요. 예를 들어 [ChatGPT와 API는 별도 청구](https://help.openai.com/en/articles/9039756-billing-settings-in-chatgpt-vs-platform)되며 [요금](https://developers.openai.com/api/docs/pricing)은 모델과 입출력 사용량에 따라 다를 수 있습니다. 구독만으로 API 크레딧이 보장되지는 않습니다.
3. **호스팅.** 현재 클라우드 서버가 필요하지 않습니다. 향후 콜백 서버를 별도로 운영하면 컴퓨팅과 데이터 전송에 [클라우드 요금](https://aws.amazon.com/ec2/pricing/on-demand/)이 부과될 수 있습니다. 저장소, 백업, 도메인, 운영 비용도 따로 확인하세요. 로컬 작업 화면을 인터넷에 노출하지 마세요.

<a name="license"></a>

## 수정, 배포와 비용

[프로젝트 고지](../NOTICE)는 `GPL-3.0-only`를 지정합니다. [LICENSE](../LICENSE)는 [GNU GPL 제3판 영문 원문](https://www.gnu.org/licenses/gpl-3.0.txt)입니다. 원문 끝의 적용 예시는 일반적인 안내입니다. 적용 버전은 프로젝트 고지에 명시되어 있습니다. 작업 화면 하단의 **라이선스**를 선택하거나 저장소 최상위 디렉터리에서 아래 명령으로 고지와 전문을 순서대로 확인하세요.

<!-- example: licenseCheck -->
```sh
python3 -I -S -B run.py license
```

- **내부 사용.** 상업적 사용이 가능합니다. 개인이나 조직이 내부에서만 수정해 사용하는 경우 일반적으로 수정 사항을 공개할 필요가 없습니다. 프로그램 사본 전달 없이 네트워크로만 상호작용하는 경우 일반적으로 GPLv3의 배포 의무가 발생하지 않습니다. 브라우저로 코드가 전달되는 경우 등은 별도 검토하세요.
- **재배포.** 적용 대상의 사본을 판매할 수 있습니다. 저작권, 라이선스, 무보증 고지를 유지하고 약관 전문을 포함하세요. 적용 대상 수정본에는 변경 사항과 관련 날짜를 표시하고 해당 저작물 전체에 GPLv3를 적용하세요. 소스 외 형태로 전달할 때는 제6조에 따라 해당 소스를 제공해야 하며 일부 제품은 설치 정보도 필요합니다. [GPLv3 제0조, 제2조, 제4~6조](https://spdx.org/licenses/GPL-3.0-only.html)를 참고하세요.
- **프로젝트 정책.** 이 프로젝트는 모든 플랫폼 코드를 무료로 제공합니다. 제삼자는 사본, 지원 또는 호스팅에 비용을 청구할 수 있습니다. 이 방침은 GPL에 제한을 추가하거나 플랫폼 접근 및 사용자 데이터 이용 권한을 부여하지 않습니다.
