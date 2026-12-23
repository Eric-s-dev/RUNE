[简体中文](README.md) · **English** · [한국어](README.ko.md)

# <img src="docs/media/rune.svg" width="40" height="40" alt=""> RUNE — Reach Users, No Exceptions
Drop in a lead sheet from your ad account. Review inquiries by intent, make a call sheet, schedule follow-ups and see wins by account.
## Daily routine
1. On Windows 10/11, [set up RUNE](docs/guide.en.md#windows) and double-click `Workbench.cmd`. On Mac, double-click `Workbench.command`. Choose an industry, account label and permission reference the first time.
2. Pick the account, drop in today’s sheets and confirm changes and permission for each file.
3. Read messages and refusal warnings, approve leads and select the original again to make a copy with phone numbers.
4. Verify permission before calling, fill in outcomes, notes and dates in the copy and choose Import outcomes to confirm changes.
5. Check Due today or earlier and Source summary each morning, delete finished copies and press `Ctrl+C` to quit.

RUNE never signs into ad accounts, calls, sends messages or determines permission to contact someone. Try `Demo.command` / `Demo.cmd` for practice.
**Development build 0.2.0-dev.20261228** · Public `v0.1.0` predates these features. [Download and demo](#demo) · [First launch, outcomes and conflicts](docs/intake.en.md#leads) Choose Company prospecting for company lists, source evidence and task profile filtering. [Company lists and target profiles](docs/intake.en.md#companies)
You can also run this from the extracted folder
<!-- example: dailyDesk -->
```sh
python3 -I -S -B run.py leads sales
```
![Synthetic example with 5 leads and a due count](docs/media/desk-en.png)
## Install in your agent
On Windows, follow [PowerShell setup and grants](docs/agents.en.md#windows). On macOS or Linux, make sure your app can find `python3` 3.9 or later with SQLite, then run its commands below.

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
Look for an enabled `rune` entry. Restart the app, review any trust prompts and ask “Use RUNE to call `list_tasks`.” A response with a list, even an empty one, confirms the connection.
Installation was tested on 2026-12-19 with isolated settings. Claude Code showed `plugin:rune:rune … ✔ Connected`. Codex 0.178.0 listed 6 plugin tools. Antigravity installed and registered the plugin. Its connection is unverified. [Test details](docs/host-tests.en.md#observe)
- “I build trade show booths. Suggest terms, try fictional messages and wait for confirmation before creating a task.” The plugin now has 7 default tools including read-only `preview_profile`.
- “Create a cross-border logistics task called cargo. Keep unmatched inquiries.”
- “Preview the inquiries I supply. Count duplicates and unmatched items, then wait for me.”
- “Which cargo inquiries look like buyers? Include unmatched records. Give suggestions only. No reviews or exports.”

By default you can read the whole store and create empty tasks. For review and export, **run this Codex command yourself** or use the [Claude Code, Antigravity and import instructions](docs/agents.en.md#grants). Each `grant set` replaces all grants. Close old sessions and reconnect. `--allow-review` enables status changes. `--selection-basis` records permission to add selected excerpts individually. Host agent suggestions are unverified. To allow only saving suggestions, replace `--allow-review --allow-export` below with `--allow-assess`.
<!-- example: grantCodexReview -->
```sh
root=$(codex mcp get rune --json | python3 -I -S -B -c 'import json,sys; print(json.load(sys.stdin)["transport"]["cwd"] or "")') && python3 -I -S -B "${root:?}/run.py" grant set --allow-review --allow-export --operator desk-a
```
On macOS/Linux, data stays in `~/.local/share/rune` by default. To uninstall, run only the matching line.
- Claude Code · `claude plugin uninstall rune@rune-local` → `claude plugin marketplace remove rune-local`
- Codex · `codex plugin remove rune@rune-local` → `codex plugin marketplace remove rune-local`
- Antigravity · `agy plugin uninstall rune`
<a name="demo"></a>
## Try it without a plugin
Download the [ZIP](https://github.com/Eric-s-dev/RUNE/archive/refs/heads/main.zip) and enter the extracted folder, or use Git. Run the remaining commands from the folder containing `run.py`.
<!-- example: clone -->
```sh
git clone --branch main --single-branch https://github.com/Eric-s-dev/RUNE.git
cd RUNE
```
Check the development version above with `python3 -I -S -B run.py --version`. This demo uses synthetic data and needs no account.
<!-- example: demo -->
```sh
python3 -I -S -B run.py demo
```
1. Open the full `http://127.0.0.1` address printed in the terminal, including the random port, path and trailing `/`. The browser will not open automatically. Select **English** at the top right. The default is Simplified Chinese.
2. Enter `CA` in **Region**, choose **Search / refresh**, then **View**. Expect 1 inquiry with a score of **80**.
3. Return to the list and tick the row. Leave **Current status** at **Pending** and **Change to** at **Approved**. Choose **Review selected**, then **Back to list**. Expect 5 total and 4 pending.
4. Choose **Approved**, then **Export approved**. Check the across-page count of 1 and choose JSON or CSV. Open the evidence panel for the original text. The download includes up to 240 characters per excerpt.
5. Press `Ctrl+C` to stop the server. The in-memory demo resets on exit. Any summaries you downloaded in your browser remain on disk.
<a name="queue"></a>
## Work with your own data
Use authorized, nonpersonal data. Remove contact details. Save as UTF-8 CSV with unique headers. Supply `source_id`, `url` or both.

| Column | Required? | Format and character limit | Example |
| --- | --- | --- | --- |
| `platform` | Yes | ASCII letter first, then letters, digits, underscores or hyphens, 40 | `inbox` |
| `text` | Yes | Nonblank inquiry, 4000 | `AI search quote` |
| `source_id` | Either | Source ID, 200, avoid initial `=+-@` | `q1` |
| `url` | Either | HTTPS, lowercase host, no query, fragment, port or account, 1024 | `https://example.invalid/q` |
| `context` | No | Related text, 1024 | `AI search` |
| `region` | No | Region text, 200 | `CA` |
| `language` | No | Language text, 200 | `en` |
| `published` | No | ISO 8601 with seconds and zone, up to 32 | `2026-01-01T00:00:00Z` |
| `heat` | No | Unsigned integer, 1–9 digits | `12` |
| `alias` | No | Fictional alias, 200 | `sample` |
| `bio` | No | Nonpersonal description, 200 | `team` |
| `author_ref` | No | Lowercase ASCII letter first, then lowercase letters, digits, underscores or hyphens, 40 | `team-a` |

Save this practice file as `trial.csv`. Use one terminal and fresh task names. These IDs assume an empty database. For existing stores, check the list and substitute the actual IDs. `--user-state` shares the plugin database, so practice records stay there. For real data, create a separate task and replace `synthetic` with your permission reference.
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
Check for `would_add=2` and `unmatched=1`. Run the next block only after approving the preview and checking that the file is unchanged. [Lock a real import to its preview](docs/guide.en.md#plan).
<!-- example: confirmTrial -->
```sh
python3 -I -S -B run.py --user-state import leads trial.csv --basis synthetic
python3 -I -S -B run.py --user-state list leads
python3 -I -S -B run.py --user-state list leads --status unmatched
python3 -I -S -B run.py --user-state show leads 1
```
Expect 2 additions. The main list has 1 item, `q1` at 100 points. The 1 unmatched item, `q2`, has no business term in its text or context. Read it separately in case a customer used different words. Keyword matches can also be irrelevant. Check the original for ID 1 before approving it and exporting 1 row.
<!-- example: exportTrial -->
```sh
python3 -I -S -B run.py --user-state review leads approved 1 --expected pending
OUT=$(mktemp -d "$HOME/rune-export.XXXXXXXX")
python3 -I -S -B run.py --user-state export leads --format csv --output "${OUT:?}/approved.csv"
echo "${OUT:?}"
```
## Adapt the keywords to your industry
[Try terms before creating a task](docs/guide.en.md#industry) in the plugin or choose Other industry in the desk. For the file exercise save these trade show terms as `events.json`. Common phrases are not added to this file.
<!-- example: events -->
```json
{"events":{"topics":["booth"],"intent":["how much"],"exclude":["hiring"]}}
```
<!-- example: fair -->
```sh
python3 -I -S -B run.py --user-state create fair events --profiles events.json
python3 -I -S -B run.py --user-state import fair trial.csv --basis synthetic --dry-run
```
Again expect 2 new items and 1 unmatched. Confirm before importing.
<!-- example: fairConfirm -->
```sh
python3 -I -S -B run.py --user-state import fair trial.csv --basis synthetic
python3 -I -S -B run.py --user-state list fair
```
Now only `q2` appears in the main list, scoring 100. File edits leave existing tasks unchanged. Back up, preview term edits with [`rescore`](docs/guide.en.md#industry) and confirm to apply.
## Storage, backups and deletion
On macOS/Linux, the plugin and `--user-state` use `$XDG_DATA_HOME/rune` when absolute, otherwise `~/.local/share/rune`. Codex filtered this variable in testing. Use the default across apps. Other commands default to `.state` beside the source. The database is unencrypted. Close all sessions before backup.
<!-- example: saveTrial -->
```sh
BACKUP=$(mktemp -d "$HOME/rune-backup.XXXXXXXX")
python3 -I -S -B run.py --user-state snapshot "${BACKUP:?}"
echo "${BACKUP:?}"
```
Starting empty, the backup contains 2 tasks, 4 records and 1 review. It excludes grants. Updates and uninstall keep `local.sqlite` and `plugin-grants.json`. Reinstalling restores grants. To erase everything, close the apps, verify the location and delete only your `rune` data folder. Remove inputs, backups and exports separately. [Updates and migration](docs/agents.en.md#plugins)
## Troubleshooting
- **Windows 10/11** Install the [Python install manager](https://www.python.org/downloads/windows/), run `py install 3.13` in a terminal, extract the entire ZIP and double-click `Workbench.cmd`. Data defaults to `%LOCALAPPDATA%\rune`. Native title reading, the WebKit demo, Keychain, account connections and live TED search are unavailable. [Test coverage and limits](docs/guide.en.md#windows)
- **Python missing** Older full installers work for double-click launches. Plugins also need the host to find `python3`. On macOS/Linux check `python3 --version` and the app’s `PATH`.
- **Missing tools** Check registration, enabled status and trust prompts. Restart the app. Antigravity connectivity remains unverified.
- **Empty list** Check task, storage location, filters and unmatched items. Demo records disappear on exit.
- **Access denied** Check that only you own and can access the directory. Verify grants and reconnect.
- **Page unavailable** Keep the terminal running. Copy the latest full address including the final slash.
## Platform access and limits
The plugin has no live platform connections. Separate terminal commands [`connect-instagram`](docs/connect-instagram.en.md) and [`connect-youtube`](docs/connect-youtube.en.md) require your own credentials and confirmation. Neither has been tested live. Keep credentials out of chat. Apps may share tool results with models. For offline use, stick to local commands or the browser demo.
## Guides, contributions and license
The [operator guide and exercises](docs/guide.en.md#preflight) cover [forms](docs/intake.en.md), [tickets](docs/support.en.md), [channel samples](docs/channels.en.md), [TED](docs/ted-search.en.md) and [browser selections](docs/browser.en.md). [Lead sheets](docs/intake.en.md#leads) · [ID lookup, follow-up and batches](docs/guide.en.md#follow) · `intake --lead-sheet` · Synthetic only. No real platform export verified. Only the operator confirms permission. MCP cannot open file paths.
[English skill instructions for agents](skills/local-review/SKILL.md) · [Tencent tools](docs/agents.en.md#tencent) · [Coverage](docs/coverage.en.md) · [Roadmap](docs/milestones.en.md)

Read the [contributor guide](CONTRIBUTING.md#en) first. Use synthetic examples and reproducible tests. Keep real material, account settings, databases, secrets and exports out of commits.

**[GPL-3.0-only](LICENSE)**　The complete source and all adapters are free. External APIs, models and hosting may charge fees or require approval. See [costs and permissions](docs/costs.en.md). · [NOTICE](NOTICE)

[Changelog](CHANGELOG.md#en) · [Support](SUPPORT.md#en) · [Code of conduct](CODE_OF_CONDUCT.md#en) · [Open an issue](https://github.com/Eric-s-dev/RUNE/issues/new/choose) · [Report a vulnerability privately](SECURITY.md#en)
