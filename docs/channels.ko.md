[简体中文](channels.md) · [English](channels.en.md) · **한국어**

# 플랫폼 연동 규격 실습

[광고 리드 표](intake.ko.md#leads) · `intake --lead-sheet` · 가상 자료만 사용했고 실제 플랫폼 파일은 검증하지 않았습니다. 사용자만 허가를 확인하며 MCP는 파일 경로를 열지 않습니다.

광고 계정별로 고정 출처를 지정하세요. `summary sales` 또는 `summary sales --group-by source --format csv`로 저장된 캠페인을 집계합니다. 로컬에서 표시 가능한 양식의 검토 및 현재 후속 상태만 반영합니다. 작은 표본으로 효과를 단정하지 마세요.

XLSX를 리드 작업대에 끌어 놓으세요. 기본적으로 자사 광고가 업종 근거입니다. 빈 메시지와 상담원 메모를 구분하세요. 운영자만 `adopt-ads`로 이전하거나 `writeback`으로 전화번호 포함 사본을 만듭니다. 두 파일 모두 에이전트에게 주지 마세요. 승인은 연락 허가가 아닙니다. 메모와 캠페인을 검색할 수 있습니다. 전화 목록 만들기에서 연락 전인 건만 고를 수 있습니다. 변경된 연락처와 누락된 승인 번호를 확인하세요. 로컬 운영자만 `--waiting-only` 및 `--lang zh|en|ko`를 사용하세요.

직접 `python3 -I -S -B run.py leads sales`를 실행하세요. 플러그인 저장소를 공유하고 이번 작업대에서만 가져오기, 검토, 후속 관리와 내보내기를 켭니다. 필요하면 표시된 주소를 여세요. 비대화형 가상 예시는 `python3 -I -S -B run.py leads sales --business geo --basis synthetic --source ads`입니다. 기존 작업은 업종이 필요 없습니다. 실제 허가 근거는 터미널에서 직접 입력하세요. 기본 출처는 `ads`입니다. 번호 충돌이나 잘못된 중복 처리 및 철회를 막으려면 광고 계정마다 고유한 출처 이름을 유지하세요. 광고 표는 최대 5000행입니다. 출처와 번호별 변경을 확인하세요. 작업대에서는 업데이트가 기본 선택되며 CLI 적용 시 `--confirm-updates`를 추가합니다. 연락 거부는 다른 광고 계정의 동일 고객에게도 적용됩니다. 상담원 메모로 반려된 건은 사람만 되돌릴 수 있습니다. 한도를 넘으면 날짜별로 내려받고 거부와 철회부터 처리하세요. 표준 양식, 지원 요청, 일반 가져오기는 500행 한도를 유지합니다. 새 작업에서 기타 업종을 선택하거나 `--business other`로 키워드를 시험하세요. CSV 따옴표 오류의 `line`은 해당 레코드의 시작 줄입니다. 상태가 섞인 페이지에서는 검토 항목 두 개를 모두 선택하세요. 기존 작업은 백업 후 `rescore TASK --add-topic WORD` 또는 `--remove-topic WORD`로 미리 보세요. 확인 후 `--apply PLAN_ID`를 추가하세요.

저장소 최상위 디렉터리에서 [README](guide.ko.md#preflight)의 Python 환경을 확인한 뒤 실행하세요. 모든 단계는 내장 예시 또는 아래의 가상 입력만 사용합니다. SDK, 계정, 설치나 외부 요청은 필요하지 않습니다.

**범위** · 인증 정보 없이 읽기 계획을 만들고 여러 응답 형식을 해석합니다. 리소스, 시각, 페이지 순서를 확인하고 중복 이벤트를 제거합니다. 실제 요청, 콜백 등록, 권한 확인은 하지 않습니다. 직접 만든 예시는 진단 결과만 반환하며 작업에 저장할 수 없습니다. 실제 응답, 인증 정보, 대화와 개인정보를 입력하지 마세요.

**자체 양식**　[`intake`와 철회](intake.ko.md#desk)는 운영자가 제공한 허가된 비개인 표 자료를 처리합니다. `contract`는 가상 플랫폼 응답만 검사합니다. 두 경로를 구분하세요. `rune_form_web`은 운영자가 정한 로컬 출처이며 연결된 플랫폼 수에 포함되지 않습니다. 오프라인 검사는 아래 채널 안내와 [`doctor`](host-tests.ko.md#doctor)를 확인하세요.

**고객 문의 요약**　[티켓 가져오기](support.ko.md#file)는 운영자가 정리한 비개인 발화를 버전별로 묶고 `customer`, `staff`, `system`을 구분합니다. 출처에서 허가와 역할을 확인한 후 대화 원문, 첨부 파일과 식별 정보를 제거하세요. 온라인 수신함, 콜백과 전송 기능은 없습니다.

`sources`의 `local_intake`에서 형식과 확인 조건을 조회하세요. `form_file`과 `support_file`은 로컬 파일 입력만 가리키며 온라인 채널 수는 그대로입니다.

## 1. 지원 범위 확인

<!-- example: inventory -->
```sh
python3 -I -S -B run.py sources
python3 -I -S -B run.py contract all
python3 -I -S -B run.py sources wechat --capability mini_program_inbox
python3 -I -S -B run.py contract tiktok --capability authorized_videos
```

`connected`는 `[]`, `network`는 `false`입니다. `unavailable` 아래 `offline_contracts`는 로컬에서 실행되고 `pending`은 검토 중인 후보입니다. 전체 재생 결과는 15개입니다. 위챗 예시는 이벤트 3건 중 고유 2건, 중복 1건입니다. TikTok 목록의 동영상 2건으로 고객 수를 계산할 수 없습니다.

CLI와 MCP의 `sources`는 모두 `access`를 반환합니다. `project_fee: 0`과 `platform_paywall: false`는 모든 채널에 적용됩니다. 격리 검증이나 미연동 기능은 결제로 활성화할 수 없습니다. 서비스별 요건은 [비용과 권한](costs.ko.md)을 참고하세요.

플랫폼별 첫 항목이 기본값입니다. A는 자발적 제출 또는 문의, B는 상호작용, C는 동영상 목록, D는 제한된 상호작용입니다. A와 B의 내장 예시만 데모에서 검토할 수 있습니다. 마지막 열은 중국어 근거 문서로 연결됩니다.

| 플랫폼 | 연동 규격 | 분류 | 근거 |
| --- | --- | --- | --- |
| `xiaohongshu` | `inbound_consultation` | A | [小红书](roadmap.md#xiaohongshu) |
| `wechat` | `wechat_customer_service`, `official_account_inbox`, `mini_program_inbox` | A | [WeChat · TCCC](roadmap.md#wechat) |
| `douyin` | `authorized_video_comments` | B | [抖音](roadmap.md#douyin) |
| `kuaishou` | `miniapp_submit` / `authorized_videos` | A / C | [快手](roadmap.md#kuaishou) |
| `tiktok` | `mapped_form_sheet` / `authorized_videos` | A / C | [TikTok](roadmap.md#tiktok) |
| `facebook` | `form_leads` | A | [Facebook](roadmap.md#facebook) |
| `instagram` | `owned_media_comments` | B | [Instagram](roadmap.md#instagram) |
| `threads` | `owned_post_replies` | B | [Threads](roadmap.md#threads) |
| `youtube` | `comment_view` | D | [YouTube](roadmap.md#youtube) |
| `x` | `own_mentions` | D | [X](roadmap.md#x) |
| `reddit` | `community_comment_event` | D | [Reddit](roadmap.md#reddit) |

위챗은 텐센트 클라우드 컨택센터를 경유합니다. 콰이쇼우의 첫 항목은 판매자 미니앱 양식 제출 이벤트입니다. TikTok의 첫 항목은 인스턴트 양식을 매핑한 Google Sheets 응답입니다. `Inbound!A1:B21` 범위의 `ROWS`와 판매자가 지정한 `submission_ref`, `service_request` 두 열만 허용합니다. TikTok의 네이티브 리드 API와 시트 동기화는 구현하지 않았습니다.

### 입력 방식과 페이지별 요청 확인

`sources` 또는 같은 이름의 MCP 도구로 플랫폼별 `paths` 를 확인합니다. 먼저 `browser_evidence` 와 `reference` 를 보고 사용 권한을 확인하세요. `user_selection` 은 직접 제공한 허가된 비개인 발췌문에만 해당합니다. 11개 플랫폼의 `browser_automation` 은 모두 `false` 이며 `on_access_barrier` 는 `stop` 입니다. `fallback_scope` 는 별도로 검토할 수 있는 공식 API나 이벤트를 나타내며 자동 전환 기능은 없습니다. `live_region` 과 `live_quota` 는 실제 계정으로 확인하지 않았습니다.

<!-- example: contractTrace -->
```sh
python3 -I -S -B run.py sources douyin
python3 -I -S -B run.py contract douyin --trace
python3 -I -S -B run.py contract wechat --trace
python3 -I -S -B run.py contract tiktok --capability authorized_videos --trace
```

- `--trace` 는 내장 가상 연동 규격 하나만 처리하며 외부 입력과 함께 사용할 수 없습니다. `steps` 에 요청 또는 이벤트가 순서대로 표시됩니다. 더우인의 두 페이지는 공식 표의 후보 경로에서 `cursor` 가 0에서 1로 바뀝니다. 위챗의 `EVENT` 세 건 중 한 건은 중복이며 요청 URL은 없습니다. TikTok 동영상 목록은 조회용 `POST` 이고 페이지 정보는 JSON 본문에 들어갑니다.
- [요청 인코더](../app/adapters/wire.py)는 조회 규격 9개의 호스트, 경로, 인자, 메서드, 페이지 필드를 제한합니다. 이벤트 6개는 디코딩된 데이터만 검사합니다. `dispatched` 는 `false` 입니다. 명령은 계정이나 비밀값을 받지 않습니다. MCP는 내장 요약만 반환하며 연동 검사에 외부 데이터를 받지 않습니다.
- [가상 루프백 테스트](../tests/sources.py)는 17페이지의 경로, 헤더, 본문을 로컬 임시 포트에만 보냅니다. 인코딩, 크기, 문자 집합, 리디렉션, 권한, 한도 오류를 검사합니다. 로컬 프로토콜 처리만 검증합니다. HTTP 규격을 추가할 때 `READS` 와 페이지별 테스트를 갱신하세요. `endpoint_changed`, `request_scope_changed` 또는 `unexpected_content_type` 이면 중지하고 공식 문서를 다시 확인하세요.

로컬 기업 명단은 기업 XLSX, CSV 또는 TSV 입력 경로에서 가져오며 출처와 행 근거를 보관합니다. 기업 자료와 광고에 다른 출처 코드를 쓸 수 있습니다. 작업대는 기업 홈페이지에 접속하거나 연락을 시작하지 않습니다. [기업 가져오기](intake.ko.md#companies)

<a name="rehearse"></a>
### 가상 수신부터 철회까지

기본 프로필과 내장 예시로 `rehearse`를 실행합니다. 메모리만 사용하고 `--state`를 무시합니다. 표준 입력, 사용자 파일, 계정은 읽지 않습니다. CLI 또는 MCP의 `sources`에서 `local_checks`를 확인하세요. 로컬 운영자만 진단을 시작할 수 있으며 MCP에는 실행 권한이 없습니다.

<!-- example: rehearsal -->
```sh
python3 -I -S -B run.py rehearse all
python3 -I -S -B run.py rehearse wechat --capability mini_program_inbox --business geo
python3 -I -S -B run.py rehearse facebook --business logistics
python3 -I -S -B run.py rehearse douyin
```

1. 첫 명령은 `rune.rehearsal.v1`, `contracts=15`, `business_runs=14`를 반환합니다. 콰이쇼우, TikTok 매핑 시트와 Facebook은 양식으로, 샤오훙수와 세 가지 WeChat 경로는 상담으로 처리합니다. 고유한 문의별로 채널 전용 번호가 있는 단일 발화 가상 티켓을 만듭니다. 각 경로에서 GEO와 물류를 모두 검사합니다. WeChat과 Facebook 예시는 각각 한 번 실행합니다. 더우인은 프로토콜만 확인합니다. `contract_only` 경로 8개의 `runs`는 비어 있습니다.
2. `added=1`과 `points`를 확인하세요. 같은 배치 재전송은 쓰기를 건너뛰고 다른 배치의 동일 기록은 추가하지 않습니다. 로컬 승인 후 1건을 내보냅니다. 철회하면 목록과 이후 내보내기가 비고 기존 번호로 조회할 수 없습니다. 메모리에서 가상 행을 삭제한 뒤에도 재전송을 막고 마지막에 가상 권한을 취소합니다. `committed_windows=3`, `visible_after_hold=0`, `replay_after_erasure_blocked=true`를 확인합니다.
3. [실습 프로그램](../app/rehearsal.py)은 전체 예시의 해시와 허용된 개별 번호를 고정합니다. 가상 시간에 따라 앱, 리소스, 지역, 목적, 필드, 기한, 한도를 확인합니다. 각 처리 단위는 완전한 내장 배치만 받습니다. 잠금 후 재확인, 처리 위치, 감사 기록, 저장을 한 트랜잭션에서 수행합니다. 저장이나 감사 기록에 실패하면 전체를 롤백합니다. 처리 위치는 실습 중에만 유효하며 외부 커서나 실제 수신 확인을 증명하지 않습니다.
4. `fixture_changed`가 발생하면 원본 설정과 예시를 확인합니다. `grant_expired` 또는 `grant_revoked`가 나오면 중지합니다. `delivery_gap` 또는 `checkpoint_conflict`가 나오면 순서와 내용을 확인합니다. 실제 이벤트로 바꾸지 마세요. 모든 결과는 `authorization_verified=false`, `network=false`, `persisted=false`입니다.

**건수 해석**　`rehearse all`은 WeChat의 세 가지 경로를 포함해 A 유형 7개 경로를 모두 검사합니다. `demo geo --channel all`은 A와 B 유형에서 플랫폼마다 기본 예시 하나를 선택합니다. 총 8개 예시에 WeChat 경로 하나와 더우인, Instagram, Threads의 가상 상호작용이 포함됩니다. 두 수치를 합산하지 마세요.

<a name="callbacks"></a>
### 필요한 권한과 콜백 조건 확인

<!-- example: callbackChecks -->
```sh
python3 -I -S -B run.py contract xiaohongshu --trace
python3 -I -S -B run.py contract wechat --capability official_account_inbox --trace
python3 -I -S -B run.py sources facebook --capability form_leads
```

각 계약의 `preparation`에 로컬 경로 `offline_path`, 경로별 조건 `required_checks`, 공통 조건 `production_checks`가 표시됩니다. `requirements`, `auth_unimplemented`와 함께 확인하세요. 모든 경로는 `live_ready=false`입니다. 읽기 경로 9개는 각 페이지의 리소스와 필드를 별도 목록과 대조하고 이벤트 6개는 채널과 맥락을 확인합니다. 엔드포인트를 추가할 때 [SCOPES](../app/adapters/wire.py)와 [ROUTES](../app/adapters/readiness.py)를 함께 검토하세요.

`callback_check`는 공개된 내장 시험값만 사용합니다. 인증 정보와 실제 콜백은 받지 않으며 응답도 보내지 않습니다.

- [샤오훙수 주소 검증](https://miniapp.xiaohongshu.com/doc/DC577113)은 `get_challenge_only`만 실습합니다. 정렬한 입력값의 해시를 확인하고 검증값 교체를 거부합니다. 암호화된 이벤트의 서명, 복호화, 판매자 설정은 미검증이며 `post_verified=false`입니다.
- [텐센트 클라우드 이벤트](https://cloud.tencent.com/document/product/679/116644)와 [IM 보안 안내](https://cloud.tencent.com/document/product/269/1522)에 따라 `tccc_query_only`를 실습합니다. 초 단위 시각은 앞뒤 60초까지 허용합니다. 채널과 `RequestID`를 기준으로 3회 중 고유 요청 2건과 재전송 1건을 확인하고 같은 번호의 본문이 바뀌면 중단합니다. 시간 서명에는 본문이 포함되지 않아 고정 예시로 따로 확인합니다. 영구 재전송 방지는 제공하지 않으며 `body_authenticated=false`, `trusted_delivery_verified=false`입니다.

## 2. 필터와 중복 제거 확인

<!-- example: channelDemo -->
```sh
python3 -I -S -B run.py demo geo --channel all
```

터미널에 출력된 로컬 주소 전체를 여세요. **채널 예시**에서 이번에 사용한 연동 규격 8개를 볼 수 있습니다. 총 19건 중 재전송 3건을 제거한 16건이 업종 규칙 평가 대상입니다. 8건이 선택되고 8건이 제외됩니다. 나머지 규격 7개는 통계만 표시합니다. TikTok을 누르면 1건이 표시되며 상세 화면에 `mapped_form_sheet`가 보입니다. 다음 명령을 실행하기 전에 `Ctrl+C`로 종료하세요.

<!-- example: channelOne -->
```sh
python3 -I -S -B run.py demo logistics --channel wechat --capability official_account_inbox
```

이번에는 위챗 공식 계정의 가상 물류 문의만 확인합니다. 콜백 3건에서 중복을 제거하면 2건이며 업종에 맞는 문의는 1건입니다. 프로세스를 종료하면 메모리의 검토 기록도 사라집니다.

채널 실습과 로컬 가져오기에는 같은 작업의 [점수 규칙](guide.ko.md#scoring)을 적용합니다. `intent_ignore`는 수요 키워드 점수에만 영향을 줍니다. 이벤트 중복 제거, 권한 및 채널 이용 가능 여부는 그대로 유지합니다.

## 3. 가상 응답 재생

<!-- example: roundTrip -->
```sh
python3 -I -S -B run.py contract douyin --example | python3 -I -S -B run.py contract douyin --synthetic-json -
```

`--example`은 버전이 지정된 예시를 출력합니다. `--synthetic-json` 뒤에 `-`를 쓰면 표준 입력을 읽습니다. 로컬 일반 파일의 경로도 사용할 수 있습니다. UTF-8 입력은 1 MiB 이하이며 페이지 또는 이벤트가 1~8개 들어갑니다. 목록은 로컬에서 페이지당 최대 20건입니다. 더우인 예시는 두 페이지에 두 건이며 다음 페이지가 표시되지 않아 `continuation`이 `false`입니다. 전체 데이터를 받았다는 보장은 없습니다.

아래 콰이쇼우 예시는 판매자 지정 필드를 사용합니다. `context`는 로컬 테스트의 연결 조건이고 `body`는 해석할 이벤트입니다. `requirements`는 확인할 조건으로 프로젝트에서 정한 이름도 포함합니다. 권한을 부여하지 않습니다. `ZZ`는 테스트용 기호입니다.

<!-- example: customForm -->
```sh
python3 -I -S -B run.py contract kuaishou --synthetic-json - <<'JSON'
{
  "format": "synthetic-v1",
  "purpose": "contract_test",
  "region": "ZZ",
  "platform": "kuaishou",
  "capability": "miniapp_submit",
  "resource": "fixture-form",
  "requirements": ["merchant_miniapp", "approved_form", "voluntary_submit"],
  "pages": [
    {
      "context": {"merchant_form": "fixture-form"},
      "body": {"detail": {"value": {
        "submission_ref": "demo-abc", "service_request": "GEO quote"
      }}}
    },
    {
      "context": {"merchant_form": "fixture-form"},
      "body": {"detail": {"value": {
        "submission_ref": "demo-abc", "service_request": "GEO quote"
      }}}
    }
  ]
}
JSON
```

`received=2`, `unique=1`, `duplicates=1`, `persisted=false`가 예상 결과입니다. 두 번째 본문만 바꾸면 `identity_conflict`, 첫 번째 `merchant_form`만 바꾸면 `context_mismatch`, 조건 배열을 비우면 `scope_mismatch`가 발생합니다. 본문을 출력하지 않고 표준 오류로 알리며 종료 코드는 2입니다. 예시를 원래대로 복구한 후 다시 시험할 수 있습니다.

## 4. 에이전트에서 사용

[MCP 안내](guide.ko.md#mcp)를 참고하세요. 다음 객체를 `tools/call`의 매개변수로 사용합니다. `platform`과 `capability`만 허용합니다. 둘 다 생략하면 목록이 표시되며 연동 규격을 선택할 때는 플랫폼도 필요합니다. 내장 예시만 실행합니다. 파일, 주소, 응답 본문은 거부합니다. 호스트 구독만으로 플랫폼에 접근할 수 없습니다.

<!-- example: sampleTool -->
```json
{"name":"sources","arguments":{"platform":"tiktok","capability":"mapped_form_sheet"}}
```

결과의 `first_plan`은 인증 정보가 없는 첫 예시 요청 또는 이벤트 설명입니다. `authorization_verified=false`는 계정을 검증하지 않았다는 뜻입니다. 아래의 실제 연결 확인은 `adapter_not_connected`로 실패해야 합니다.

<!-- example: offlineCheck -->
```sh
python3 -I -S -B run.py check facebook form_leads
```

## 5. 문제 해결과 확장

| 오류 | 조치 |
| --- | --- |
| `unknown_platform` / `unsupported_scope` | 목록에서 미구현 후보인지, 이름이 맞는지 확인 |
| `unexpected_envelope` / `resource_mismatch` | 내장 예시부터 다시 시작하고 양식·동영상·계정 연결 확인 |
| `credential_field` / `synthetic_only` | 해당 입력 사용을 중단하고 인증 정보가 없는 가상 예시를 새로 작성 |
| `cursor_loop` / `unexpected_page` | 이전 커서를 확인하고 마지막 페이지 뒤에 추가된 페이지 제거 |
| `rate_limited` / `quota_exhausted` / `permission_denied` | 가상 오류에서 중단하며 재시도나 브라우저 우회는 없음 |
| `isolated_contract` | 이 규격은 CLI 또는 MCP 진단만 가능 |

확장하려면 [Adapter 정의](../app/adapters/common.py) 옆에 모듈을 추가하고 정해진 `build`와 `parse` 함수를 구현합니다. 리소스, 조건, 페이지 크기와 격리 정책을 지정합니다. [등록부](../app/adapters/__init__.py)에 등록하고 [가상 예시](../app/adapters/samples.py)에 성공과 재전송 사례를 넣으세요. [규격 테스트](../tests/contracts.py)에 권한, 범위, 오류, 페이지 처리와 데이터 최소화 검사를 추가합니다. 우선 `isolated=True`로 시작하세요. 근거가 부족한 기능은 [PENDING](../app/ports.py)에만 둡니다.

[기여 안내](../CONTRIBUTING.md#ko)와 [검증 결과](acceptance.md#ko)를 참고하세요. 실제 연결 전에는 권한, 지역, 목적, 할당량, 철회와 삭제를 별도로 검토해야 합니다. 직접 만든 예시가 통과해도 제한은 해제되지 않습니다.
