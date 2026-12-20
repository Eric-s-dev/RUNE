[简体中文](README.md) · [English](README.en.md) · **한국어**

# <img src="docs/media/rune.svg" width="40" height="40" alt=""> RUNE — Reach Users, No Exceptions
광고에서 내려받은 리드 표를 작업대로 바로 끌어 놓으세요. 문의 의도 순으로 검토한 뒤 원본을 다시 선택하면 전화번호가 담긴 Excel 사본을 만들 수 있습니다.

**개발판 0.2.0-dev.20261225**입니다. 플랫폼에서 고객을 자동으로 찾거나 메시지를 보내지 않습니다. 플랫폼 연동은 추후 계획입니다. 공개판 `v0.1.0`에는 아래 새 기능이 없습니다.

| 지금 가능한 일 | 아직 지원하지 않는 일 |
| --- | --- |
| CSV 가져오기, 중복 제거, 업종별 키워드 분류 | 플랫폼 로그인, 새 댓글 모니터링 |
| 원문 확인, 직접 검토, 승인한 요약 내보내기 | 계약 가능성 예측, 고객에게 자동 연락 |
| 광고 리드 표 가져오기, 후속 관리, 신규 승인 내보내기 | 광고 계정 접근, 계약 여부 자동 판단 |

프로젝트에서 `python3 -I -S -B run.py leads sales`를 실행하면 플러그인 저장소를 공유합니다. 처음에 업종을 고르고 매번 허가 근거를 입력하세요. XLSX, CSV 또는 TSV의 열, 허가와 번호를 확인하세요. 외부 자료는 키워드 필터를 선택하고 계정마다 `--source`를 구분하세요. 사본에는 기본적으로 승인 건만 포함됩니다. 승인은 연락 허가가 아닙니다. 사본은 안전하게 보관하고 사용 후 삭제하세요. `Ctrl+C`로 종료합니다. 메모와 캠페인을 검색할 수 있습니다. 전화 목록 만들기에서 연락 전인 건만 고를 수 있습니다. 변경된 연락처와 누락된 승인 번호를 확인하세요. 페이지 검토는 미리 보고 취소할 수 있고 상세 화면에서 다음 건으로 넘어갑니다. `summary sales`로 출처와 캠페인을 비교하고 `rescore`로 새 표현을 확인하세요. 운영자만 `--allow-delete`로 삭제를 켤 수 있습니다. 삭제하면 철회 차단도 사라집니다. 광고 표는 최대 5000행입니다. 출처와 번호별 변경을 확인하세요. 작업대에서는 업데이트가 기본 선택되며 CLI 적용 시 `--confirm-updates`를 추가합니다. 연락 거부는 다른 광고 계정의 동일 고객에게도 적용됩니다. 상담원 메모로 반려된 건은 사람만 되돌릴 수 있습니다. 문의·메모·태그를 확인합니다. `list sales --possible-refusal`로 거부 의심 건을 찾아 연락 전 작업대 상세에서 원문을 확인하세요. 사람만 판단을 확정하거나 수정할 수 있고 같은 문구에는 결정이 유지됩니다. 미확인 거부 의심 건은 기본적으로 전화 목록에서 빠집니다. 상세 승인은 거부 아님을 확정하지만 일괄 승인은 경고를 유지합니다.
## 에이전트에 설치하기
macOS 또는 Linux에서 앱이 SQLite를 지원하는 `python3` 3.9 이상을 찾을 수 있어야 합니다. 사용하는 앱의 명령만 터미널에서 실행하세요.

**Claude Code**
<!-- example: installClaude -->
```sh
claude plugin marketplace add Eric-s-dev/RUNE
claude plugin install rune@rune-local
claude plugin list --json
claude mcp list
```
**Codex**
<!-- example: installCodex -->
```sh
codex plugin marketplace add Eric-s-dev/RUNE
codex plugin add rune@rune-local
codex plugin list --json
codex mcp get rune --json
```
**Antigravity**
<!-- example: agyInstall -->
```sh
(
  set -eu
  ref=main
  tmp=$(mktemp -d)
  trap 'rm -rf -- "$tmp"' EXIT
  mkdir "$tmp/package"
  curl -fsSL "https://github.com/Eric-s-dev/RUNE/archive/refs/heads/$ref.tar.gz" -o "$tmp/source.tar.gz"
  tar -xzf "$tmp/source.tar.gz" --strip-components=1 -C "$tmp/package"
  agy plugin validate "$tmp/package" --strict --json
  agy plugin install "$tmp/package"
)
agy plugin list --json
```
목록에서 `rune`이 활성화됐는지 확인하세요. 앱을 다시 열고 신뢰 요청을 직접 확인한 뒤 “RUNE으로 `list_tasks`를 호출해 줘”라고 하세요. 빈 목록이라도 반환되면 연결된 것입니다.
2026-12-19에 격리된 설정에서 설치를 시험했습니다. Claude Code에 `plugin:rune:rune … ✔ Connected`가 표시됐습니다. Codex 0.178.0에는 플러그인 도구가 6개 표시됐습니다. Antigravity는 설치와 등록까지만 확인했습니다. [시험 범위](docs/host-tests.ko.md#observe)
- “전시 부스 시공 업체입니다. 키워드를 제안하고 가상 문의로 시험한 뒤 제가 확인하면 작업을 만드세요.” 현재 기본 도구는 읽기 전용 `preview_profile`을 포함해 7개입니다.
- “해외 물류 작업을 cargo라는 이름으로 만들고 확인이 필요한 문의도 남겨 줘.”
- “내가 준 문의에서 중복과 확인 필요 건수를 미리 보여 주고 기다려 줘.”
- “cargo에서 고객 후보를 찾아 줘. 확인 필요 항목도 포함하고 검토 처리나 내보내기는 하지 마.”

기본으로 전체 자료를 조회하고 빈 작업을 만들 수 있습니다. 검토와 내보내기를 켜려면 아래 Codex 명령을 **직접** 실행하세요. [Claude Code, Antigravity 및 가져오기 설정](docs/agents.ko.md#grants)도 있습니다. `grant set`은 전체 권한을 교체합니다. 기존 연결을 모두 끊고 다시 연결하세요. `--allow-review`는 상태 변경을, `--selection-basis`는 허가 근거를 남기고 선택한 글을 한 건씩 추가하는 기능을 켭니다. 호스트 에이전트의 예비 판단은 검증되지 않았습니다. 판단 저장만 허용하려면 아래 `--allow-review --allow-export` 대신 `--allow-assess`를 쓰세요.
<!-- example: grantCodexReview -->
```sh
root=$(codex mcp get rune --json | python3 -I -S -B -c 'import json,sys; print(json.load(sys.stdin)["transport"]["cwd"] or "")') && python3 -I -S -B "${root:?}/run.py" grant set --allow-review --allow-export --operator desk-a
```
기본 자료 폴더는 `~/.local/share/rune`입니다. 삭제할 때 해당 앱의 한 줄만 실행하세요. 자료는 남습니다.

- Claude Code · `claude plugin uninstall rune@rune-local` → `claude plugin marketplace remove rune-local`
- Codex · `codex plugin remove rune@rune-local` → `codex plugin marketplace remove rune-local`
- Antigravity · `agy plugin uninstall rune`

<a name="demo"></a>
## 플러그인 없이 체험하기
[ZIP](https://github.com/Eric-s-dev/RUNE/archive/refs/heads/main.zip)을 풀고 해당 폴더로 이동하거나 Git을 사용하세요. 이후 명령은 `run.py`가 있는 폴더에서 실행하세요.
<!-- example: clone -->
```sh
git clone --branch main --single-branch https://github.com/Eric-s-dev/RUNE.git
cd RUNE
```
`python3 -I -S -B run.py --version`으로 위 개발판 번호를 확인하세요. 가상 자료를 쓰는 데모라 계정이 필요 없습니다.
<!-- example: demo -->
```sh
python3 -I -S -B run.py demo
```
![가상 문의 5건의 키워드, 점수, 검토 상태가 표시된 한국어 화면](docs/media/desk-ko.png)

1. 터미널에 표시된 `http://127.0.0.1` 주소 전체를 브라우저에 붙여 넣습니다. 임의 포트와 경로, 마지막 `/`까지 포함합니다. 브라우저는 자동으로 열리지 않습니다. 기본 언어는 중국어 간체입니다. 오른쪽 위에서 **한국어**를 선택하세요.
2. **지역**에 `CA`를 입력하고 **조회 / 새로고침**을 누른 뒤 **보기**를 선택합니다. **80점**인 문의 1건이 표시됩니다.
3. 목록으로 돌아가 해당 행을 체크하세요. **현재 상태**는 **대기**, **변경 상태**는 **승인** 그대로 두세요. **선택 항목 검토**를 누르고 **목록으로 돌아가기**를 선택하면 전체 5건 중 대기 4건입니다.
4. **승인** 탭에서 **승인 내역 내보내기**를 선택합니다. 전체 페이지에서 1건인지 확인하고 JSON 또는 CSV를 저장합니다. 원문은 근거 화면에서 확인하세요. 내려받는 요약에는 본문 앞 240자까지 포함됩니다.
5. `Ctrl+C`로 서버를 종료합니다. 메모리에 저장된 데모 데이터는 종료하면 초기화됩니다. 브라우저로 내려받은 요약 파일은 그대로 남습니다.

<a name="queue"></a>
## 내 자료 가져오기
허가받은 비개인 자료만 사용하고 연락처는 지우세요. UTF-8 CSV의 첫 줄에 열 이름을 한 번씩만 쓰세요. `source_id`와 `url` 중 하나 이상이 필요합니다.

| 열 이름 | 필수 여부 | 형식과 최대 글자 수 | 예 |
| --- | --- | --- | --- |
| `platform` | 필수 | 영문자로 시작, 영숫자와 밑줄, 붙임표 허용, 40 | `inbox` |
| `text` | 필수 | 공백만 있는 값 제외, 4000 | `AI search quote` |
| `source_id` | 택일 | 출처 번호, 200, 첫 글자 `=+-@` 금지 | `q1` |
| `url` | 택일 | HTTPS, 소문자 호스트, 매개변수·조각·포트·계정 제외, 1024 | `https://example.invalid/q` |
| `context` | 선택 | 관련 글, 1024 | `AI search` |
| `region` | 선택 | 지역명, 200 | `CA` |
| `language` | 선택 | 언어, 200 | `en` |
| `published` | 선택 | 초와 시간대를 포함한 ISO 8601, 최대 32 | `2026-01-01T00:00:00Z` |
| `heat` | 선택 | 음수가 아닌 정수, 1–9자리 | `12` |
| `alias` | 선택 | 가상 별칭, 200 | `sample` |
| `bio` | 선택 | 개인정보 없는 설명, 200 | `team` |
| `author_ref` | 선택 | 영문 소문자로 시작, 소문자·숫자·밑줄·붙임표 허용, 40 | `team-a` |

아래 연습 자료를 `trial.csv`로 저장하세요. 같은 터미널에서 새 작업 이름으로 시작하세요. 예시 번호는 빈 DB 기준입니다. 기존 자료가 있으면 목록에서 실제 번호를 확인해 바꾸세요. `--user-state`로 플러그인과 자료를 공유하므로 연습 기록도 그대로 남습니다. 실제 자료는 별도 작업에 넣으세요. 실제 자료에서는 `synthetic`을 허가 근거로 바꾸세요.
<!-- example: trial -->
```csv
platform,source_id,text
inbox,q1,AI search quote
inbox,q2,How much for a booth?
```
<!-- example: previewTrial -->
```sh
python3 -I -S -B run.py --user-state create leads geo
python3 -I -S -B run.py --user-state import leads trial.csv --basis synthetic --dry-run
```
`would_add=2`, `unmatched=1`을 확인하세요. 미리보기를 검토하고 파일이 그대로일 때만 아래 명령을 실행하세요. [실제 자료는 미리보기와 대조해 저장](docs/guide.ko.md#plan)할 수 있습니다.
<!-- example: confirmTrial -->
```sh
python3 -I -S -B run.py --user-state import leads trial.csv --basis synthetic
python3 -I -S -B run.py --user-state list leads
python3 -I -S -B run.py --user-state list leads --status unmatched
python3 -I -S -B run.py --user-state show leads 1
```
2건이 추가됩니다. 일반 목록에는 100점인 `q1` 1건이 보입니다. 확인 필요 1건인 `q2`는 본문과 관련 글에 업종 키워드가 없습니다. 고객이 다른 표현을 썼을 수 있으니 따로 읽어 보세요. 일반 목록에도 무관한 문의가 섞일 수 있습니다. 1번 원문을 확인한 뒤 승인하고 1건을 내보내세요.
<!-- example: exportTrial -->
```sh
python3 -I -S -B run.py --user-state review leads approved 1 --expected pending
OUT=$(mktemp -d "$HOME/rune-export.XXXXXXXX")
python3 -I -S -B run.py --user-state export leads --format csv --output "${OUT:?}/approved.csv"
echo "${OUT:?}"
```
## 업종에 맞게 키워드 바꾸기
플러그인에서 [키워드를 먼저 시험](docs/guide.ko.md#industry)하거나 작업대에서 기타 업종을 선택하세요. 파일 실습은 다음 전시 부스 키워드를 `events.json`으로 저장하세요. 이 파일에는 공통 표현이 자동 추가되지 않습니다.
<!-- example: events -->
```json
{"events":{"topics":["booth"],"intent":["how much"],"exclude":["hiring"]}}
```
<!-- example: fair -->
```sh
python3 -I -S -B run.py --user-state create fair events --profiles events.json
python3 -I -S -B run.py --user-state import fair trial.csv --basis synthetic --dry-run
```
예상 추가 2건 중 확인 필요 1건입니다. 확인한 뒤 가져오세요.
<!-- example: fairConfirm -->
```sh
python3 -I -S -B run.py --user-state import fair trial.csv --basis synthetic
python3 -I -S -B run.py --user-state list fair
```
이제 일반 목록에는 100점인 `q2`만 보입니다. 파일 수정은 기존 작업에 자동 반영되지 않습니다. 백업 후 [`rescore`](docs/guide.ko.md#industry)로 변경을 미리 보고 확인한 뒤 적용하세요.
## 저장과 백업, 삭제
플러그인과 `--user-state`는 절대 경로인 `$XDG_DATA_HOME/rune`을 우선 사용하고 그 외에는 `~/.local/share/rune`에 저장합니다. 시험에서 Codex는 이 변수를 전달하지 않아 앱마다 기본 위치를 권장합니다. 일반 명령의 기본 위치는 소스 옆 `.state`입니다. DB는 암호화되지 않습니다. 모든 세션을 종료한 뒤 백업하세요.
<!-- example: saveTrial -->
```sh
BACKUP=$(mktemp -d "$HOME/rune-backup.XXXXXXXX")
python3 -I -S -B run.py --user-state snapshot "${BACKUP:?}"
echo "${BACKUP:?}"
```
빈 상태에서 연습하면 백업에 작업 2개, 기록 4건, 검토 1건이 들어갑니다. 권한은 제외됩니다. 업데이트하거나 제거해도 `local.sqlite`와 `plugin-grants.json`이 남아 재설치하면 권한도 복원됩니다. 전부 지우려면 앱을 닫고 위치를 확인한 뒤 본인의 `rune` 자료 폴더만 삭제하세요. 입력 파일, 백업과 내보낸 파일은 따로 지우세요. [업데이트와 이전](docs/agents.ko.md#plugins)
## 자주 묻는 질문
- **Windows** 지원하지 않습니다. RUNE은 macOS와 Linux의 파일 권한 방식이 필요합니다. WSL은 시험하지 않았습니다.
- **Python 오류** `python3 --version`을 확인하세요. SQLite 지원 Python 3.9 이상을 앱의 `PATH`에 추가하고 다시 시작하세요.
- **도구가 없음** 등록과 활성화 상태, 신뢰 요청을 확인하고 다시 시작하세요. Antigravity 연결은 아직 확인되지 않았습니다.
- **목록이 비어 있음** 작업, 자료 폴더, 필터와 확인 필요 목록을 보세요. 데모 자료는 종료하면 사라집니다.
- **권한 거부** 본인이 소유하고 본인만 접근 가능한 폴더인지 확인하세요. 권한을 확인하고 다시 연결하세요.
- **화면이 열리지 않음** 터미널을 켜 두고 이번에 나온 주소를 끝의 빗금까지 복사하세요.
## 플랫폼 연동과 제한
플러그인은 온라인 플랫폼에 연결되지 않습니다. 별도 터미널 명령 [`connect-instagram`](docs/connect-instagram.ko.md)과 [`connect-youtube`](docs/connect-youtube.ko.md)는 본인의 인증 정보와 확인이 필요하며 실서비스에서는 아직 시험하지 않았습니다. 인증 정보는 모델에 주지 마세요. 앱이 결과를 모델에 보낼 수 있으니 오프라인에서는 로컬 명령이나 브라우저 데모를 쓰세요.
## 추가 문서, 기여와 라이선스
[사용 설명서와 실습](docs/guide.ko.md#preflight)에서 [양식](docs/intake.ko.md), [상담 티켓](docs/support.ko.md), [채널 예시](docs/channels.ko.md), [TED](docs/ted-search.ko.md), [브라우저 선택문](docs/browser.ko.md)을 다룹니다. [광고 리드 표](docs/intake.ko.md#leads) · [번호 검색, 후속 관리 및 신규 승인](docs/guide.ko.md#follow) · `intake --lead-sheet` · 가상 자료만 사용했고 실제 플랫폼 파일은 검증하지 않았습니다. 사용자만 허가를 확인하며 MCP는 파일 경로를 열지 않습니다.
[에이전트용 영문 스킬 안내](skills/local-review/SKILL.md) · [텐센트 도구](docs/agents.ko.md#tencent) · [기능 범위](docs/coverage.ko.md) · [계획](docs/milestones.ko.md)

먼저 [기여 가이드](CONTRIBUTING.md#ko)를 읽어 주세요. 가상 데이터와 재현 가능한 테스트만 사용하세요. 실제 자료, 계정 설정, 데이터베이스, 비밀 정보, 내보낸 파일은 커밋에서 제외합니다.

**[GPL-3.0-only](LICENSE)**　전체 소스와 모든 어댑터를 무료로 사용할 수 있습니다. 외부 API, 모델 및 호스팅에는 비용이나 승인이 필요할 수 있습니다. [비용과 권한](docs/costs.ko.md)을 참고하세요. · [NOTICE](NOTICE)

[변경 이력](CHANGELOG.md#ko) · [지원](SUPPORT.md#ko) · [행동 강령](CODE_OF_CONDUCT.md#ko) · [이슈 등록](https://github.com/Eric-s-dev/RUNE/issues/new/choose) · [비공개 보안 신고](SECURITY.md#ko)
