[简体中文](browser-access.md) · [English](browser-access.en.md) · **한국어**　·　[README](../README.ko.md)

# 웹 접근 근거와 호스트 확인

2026-12-17 KST · [오프라인 실습](browser.ko.md) · [MCP 설정 참고](agents.ko.md) · [지역, 앱 권한, API 한도](roadmap.md)

**결론**　사용자가 저장 권한을 확인하고 제공한 공개 비개인 자료는 오프라인으로 처리할 수 있습니다. 화면 표시, 로그인, 링크 제공, 브라우저 기능만으로 자동 접근이나 상업적 재사용이 허용되지는 않습니다. 목적이나 범위가 불분명하면 중단하세요. 직접 입력도 권한이 필요합니다.

## 11개 플랫폼 모두 브라우저 수집 비활성화

공개 자료만 확인했습니다. 로그인, 권한 신청, 계정 데이터 접근, 실제 수집 시험, 메시지 전송은 하지 않았습니다. 지역별 약관은 다를 수 있습니다. 확인하지 못한 조항은 허가로 간주하지 않습니다.

| 플랫폼과 근거 | 확인 범위와 제한 |
| --- | --- |
| [抖音 / Douyin](https://www.douyin.com/draft/douyin_agreement/douyin_agreement_user.html?id=6773906068725565448) | 사용자 약관 2.4는 사용 범위와 사전 서면 허가를, 5.1은 자동 접근·수집·처리를 제한합니다. 공개 댓글만으로 상업적 수집 허가를 추정할 수 없습니다. |
| [小红书 / Xiaohongshu](https://miniapp.xiaohongshu.com/doc/DC638403) | 미니프로그램 개발자 약관의 공개 검색 결과 4.4는 동의 없는 이용자 데이터 취득·처리를 제한합니다. 전문과 [기본 이용약관](https://pages.xiaohongshu.com/h5/terms)은 직접 확인하지 못했습니다. 미니프로그램에 한정된 근거이며 게시물·댓글 수집 허가는 확인되지 않았습니다. |
| [微信 / Weixin](https://gat.hunan.gov.cn/gat/ztzl2/qfqz/202404/t20240402_33268115.html) | 후난성 공안청이 전재한 위챗 안전센터 공지에는 비인가 보조 프로그램 제한과 단계별 제재가 명시됩니다. [개인 계정 규정](https://weixin.qq.com/cgi-bin/readtemplate?lang=zh_CN&t=page/agreement/personal-account-specification) 원문은 직접 읽지 못했습니다. [텐센트 클라우드 고객 지원](https://cloud.tencent.com/document/product/679/88892)은 관리자 허가가 필요하며 개인 대화, 그룹, 모멘트에 적용되지 않습니다. |
| [快手 / Kuaishou](https://open.kuaishou.com/platform/protocol) | 개방 플랫폼 약관의 공개 검색 결과 4.4는 무허가 프로그램, 자동화 도구 및 데이터 취득·사용을 제한합니다. 다른 경로의 허가로 볼 수 없습니다. |
| [TikTok · US](https://t.tiktok.com/legal/page/us/terms-of-service/en) | 미국 약관은 자동 추출, 내보내기, 스크래핑을 제한하며 서면 승인 예외를 둡니다. 다른 지역은 별도 검토가 필요합니다. |
| [Facebook](https://about.fb.com/news/2021/04/how-we-combat-scraping/) | Meta는 공개 정보도 허가 없이 자동 수집하는 것을 제한한다고 설명합니다. [자동 수집 약관](https://www.facebook.com/legal/automated_data_collection_terms)이 로그인으로 연결되어 중단했습니다. |
| [Instagram](https://about.fb.com/news/2020/11/combating-clone-sites/) | Meta는 공개 프로필 무허가 자동 수집에 대한 대응 사례를 공개했습니다. 집행 사례이며 [현행 약관 전문](https://help.instagram.com/581066165581870)은 확인하지 못했습니다. |
| [Threads](https://developers.facebook.com/docs/threads/retrieve-and-manage-replies/) | 답글 API에는 해당 앱 권한이 필요합니다. [추가 약관](https://help.instagram.com/769983657850450)을 직접 검증하지 못했습니다. 브라우저 수집 허가 근거가 없으며 다른 Meta 서비스의 약관을 그대로 적용하지 않습니다. |
| [YouTube](https://www.youtube.com/t/terms) | 약관은 자동 접근을 제한하며 규칙을 따르는 공개 검색 엔진과 사전 서면 허가 등의 예외를 명시합니다. 이 프로젝트는 해당 승인을 받지 않았습니다. |
| [X](https://x.com/en/tos) | 공개된 인터페이스를 사용해야 하며 명시적인 서면 허가 없는 수집 및 기술적 제한 우회를 제한합니다. 관련 법령의 예외는 별도로 확인해야 합니다. |
| [Reddit](https://redditinc.com/policies/user-agreement) | 이용약관은 접근, 검색, 수집을 제한합니다. robots.txt에 따른 조건부 크롤링과 스크래핑에 필요한 사전 서면 동의를 구분해야 합니다. |

[허가 처리](../app/handoff.py)와 [선택형 우클릭 메뉴](../browser/bounds.js)는 알려진 주요 도메인과 일부 별칭을 거부합니다. 모든 도메인을 열거할 수는 없습니다. 목록에 없는 사이트도 개별 허가가 필요합니다. 다른 브라우저 도구, 외부 세션, 별도 데이터베이스는 제어할 수 없습니다. 계정 제재가 없다고 보장할 수 없습니다.

## 브라우저 호스트와 도구

아래는 문서에 나온 기능입니다. 실제 페이지를 읽은 외부 브라우저 에이전트는 없습니다. [CLI 3종 격리 검사](host-tests.ko.md)는 로컬 MCP만 확인했습니다. 제품 이름만으로 구독 범위, 요금, MCP 지원, 민감 정보 처리를 추정할 수 없습니다.

| 공식 자료 | 기능과 미검증 항목 |
| --- | --- |
| [agent-browser](https://agent-browser.dev/commands) · [Security](https://agent-browser.dev/security) | CLI가 텍스트와 URL 조회 등을 제공합니다. 도메인 허용 목록, 콘텐츠 경계, 출력 한도로 범위를 줄일 수 있습니다. 전체 스냅숏은 허가 범위를 벗어날 수 있습니다. 설치·실행하지 않았습니다. |
| [Codex app](https://openai.com/index/codex-for-almost-everything/) | 앱 내 브라우저와 페이지 주석 기능이 문서화되어 있습니다. Codex CLI에서 같은 페이지나 선택문을 읽을 수 있는지는 확인되지 않았습니다. |
| [Claude Code](https://code.claude.com/docs/en/chrome) | Chrome 확장 프로그램 연동이 문서화되어 있습니다. 공급사 방식은 로그인이나 인증을 기다릴 수 있습니다. 이 프로젝트는 그런 요청에서 종료하며 로그인된 세션은 사용하지 않습니다. |
| [Cursor 2.0](https://cursor.com/changelog/2-0) | 출시 공지에서 내장 브라우저, 요소 선택, DOM 전달을 소개합니다. DOM에는 관련 없는 정보가 있을 수 있어 허용된 글만 전달되는지 검증해야 합니다. |
| [TRAE IDE · CN](https://docs.trae.cn/ide_browser-use) · [TraeWork](https://docs.trae.cn/work_browser-use) | 중국판 IDE는 내장 브라우저와 외부 Chrome 확장을 별도 제어로 제공합니다. Chat 에이전트는 브라우저를 조작할 수 없습니다. Work 및 해외 버전은 별도 검증 대상입니다. |
| [WorkBuddy](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/WorkBuddy-Zero-Cost-Skill-Top-10/Agent-Browser) | 가이드는 SkillHub의 Agent Browser 스킬을 소개합니다. 설치 상태, 선택문 접근과 도구 전달은 미검증입니다. [데스크톱 커넥터 및 코딩 도구](agents.ko.md#tencent)의 전송 문서만으로 브라우저의 페이지 접근이나 콘텐츠 사용 허가를 확인할 수 없습니다. |
| [Qoder IDE](https://docs.qoder.com/user-guide/chat/browser-agent) · [Qoder](https://docs.qoder.com/qoder/browser) | 에이전트 모드의 브라우저 기능과 내장 브라우저가 각각 문서화되어 있습니다. CLI와 각 버전에서 보이는 한 구역만 읽을 수 있는지는 미검증입니다. |
| [Coder Agents](https://coder.com/docs/coder-agents/tools) · [MCP](https://coder.com/docs/coder-agents/bring-your-own-mcp-servers) | Qoder와 별개의 제품입니다. 작업공간 도구와 사용자 MCP 연동은 문서화되어 있으나 일반 브라우저 선택문 연결은 확인하지 못했습니다. |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/browser-use.zh.md) | 공식 저장소에서 `dsh-browser-use`와 명시적으로 활성화하는 실험용 제공자를 설명합니다. 초기 엔진은 Chromium입니다. 설치 및 실제 환경 검증은 하지 않았습니다. |

## 백그라운드 브라우저 후보와 출처

- [Aside](https://docs.aside.com/help/how-aside-works)는 백그라운드 작업과 활동 확인을 설명합니다. [개발자 인터페이스](https://docs.aside.com/help/developers)는 CLI, MCP와 REPL입니다. 이전 서명 CLI와 로컬 스킬의 관계는 정적으로 확인했습니다. 원본 다운로드 경로와 해당 버전 배포본의 체크섬을 검증하지 못해 실행하지 않았습니다. 기존 세션에 로그인 정보가 남을 수 있습니다. 비어 있는 격리 환경과 출처별 허가가 필요합니다.

- [ego(lite)](https://lite.ego.app/)는 발음이 유사한 후보입니다. [Space](https://www.egolite.ai/document/en/docs/space)는 작업 탭을 분리하지만 로그인 상태를 공유할 수 있습니다. macOS 버전은 화면이 있는 브라우저입니다. 로컬 설치, 헤드리스 실행, 덮개를 닫은 상태의 실행과 RUNE 연동은 미확인입니다.

- [별도 WebKit 제목 확인](title-bridge.ko.md)은 EU 조달 공고 영구 링크에 한정됩니다. 2026-12-18 KST의 익명 조회 한 번은 실패했고 가져온 자료가 없습니다. 위 소셜 플랫폼 11곳에서 자동화 시험은 진행하지 않았습니다.

## 브라우저 검증 범위

로컬 WebKit에서 선택문과 고정 가상 HTML을 검증했습니다. 선택 사항인 확장은 Chrome의 [contextMenus](https://developer.chrome.com/docs/extensions/reference/api/contextMenus), [tabs](https://developer.chrome.com/docs/extensions/reference/api/tabs), [메시지 전달](https://developer.chrome.com/docs/extensions/develop/concepts/messaging), [워커 수명](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/lifecycle) 문서를 참고합니다. JavaScriptCore에서 가상 이벤트로 시험했습니다. Chrome 권한 창과 메뉴 동작, 워커 종료 시점, 대상 플랫폼 호환성은 미검증입니다.

향후 연동은 로그아웃된 별도 환경과 자체 가상 페이지에서 호스트별로 검증하세요. 버전, 구독, 도구 권한, 표시 구역 제한, 중지 후 입력 거부, 로그 마스킹, 데이터 전송 위치를 기록합니다. 페이지가 인증 정보, 티켓, 도구에 접근하지 못하며 이동이나 접근 제한 시 즉시 종료되는지 확인합니다. 보장할 수 없으면 허가된 수동 입력만 유지하세요.
