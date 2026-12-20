[简体中文](README.md) · **English** · [한국어](README.ko.md)

# <img src="docs/media/rune.svg" width="40" height="40" alt=""> RUNE — Reach Users, No Exceptions
Drop the downloaded ad lead sheet straight into the desk. Review inquiries by intent, then select the original again for an Excel copy with phone numbers.

**Development build 0.2.0-dev.20261225**. RUNE does not search platforms for customers or send messages. Platform integrations are planned. The public `v0.1.0` release predates these features.

| Available now | Unavailable |
| --- | --- |
| Import CSV files, remove duplicates and filter by industry terms | Sign in to platforms or monitor comments |
| Check the original, review each lead and export approved summaries | Predict conversions or contact leads |
| Import ad lead sheets, record follow-up and export new approvals | Access ad accounts or infer sales |

Run `python3 -I -S -B run.py leads sales` from the project root to share the plugin store. Select an industry once and enter permission each time. Drop XLSX, CSV or TSV. Check headers, permission and IDs. Choose keyword filtering for external sheets. Give each account its own `--source`. Only approvals are copied by default. Approval grants no contact permission. Protect and delete the copy after use. Stop with `Ctrl+C`. Search notes or campaigns. Choose Create call sheet and optionally limit it to leads still waiting for contact. Check changed contacts and missing approvals. Preview and undo page reviews or advance through details. Use `summary sales` for sources and campaigns. Preview new terms with `rescore`. Only operators may enable `--allow-delete`. Deletion loses withdrawal holds. Import up to 5000 ad rows. Check changes by source and ID. Updates are checked by default in the desk. Add `--confirm-updates` when applying in the CLI. Refusals block linked customers across ad accounts. Only a person may reverse rejection based on staff notes. Messages, notes and tags are checked. Use `list sales --possible-refusal` and verify flagged wording in the desk before contact. Only a person can confirm or correct it. The decision holds for the same wording. Unconfirmed possible refusals are omitted from call sheets by default. Approval in details confirms no refusal. Bulk approval leaves warnings open.
## Install in your agent
Use macOS or Linux with `python3` 3.9 or later and SQLite available to your app. Pick one app and run its commands in a terminal.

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
Data stays in `~/.local/share/rune` by default. To uninstall, run only the matching line.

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
![English desk with 5 synthetic inquiries, matched terms, scores and pending status](docs/media/desk-en.png)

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
The plugin and `--user-state` use `$XDG_DATA_HOME/rune` when absolute, otherwise `~/.local/share/rune`. Codex filtered this variable in testing. Use the default across apps. Other commands default to `.state` beside the source. The database is unencrypted. Close all sessions before backup.
<!-- example: saveTrial -->
```sh
BACKUP=$(mktemp -d "$HOME/rune-backup.XXXXXXXX")
python3 -I -S -B run.py --user-state snapshot "${BACKUP:?}"
echo "${BACKUP:?}"
```
Starting empty, the backup contains 2 tasks, 4 records and 1 review. It excludes grants. Updates and uninstall keep `local.sqlite` and `plugin-grants.json`. Reinstalling restores grants. To erase everything, close the apps, verify the location and delete only your `rune` data folder. Remove inputs, backups and exports separately. [Updates and migration](docs/agents.en.md#plugins)
## Troubleshooting
- **Windows** Not supported. RUNE relies on macOS and Linux file permissions. WSL is untested.
- **Missing or old Python** Check `python3 --version`. Put Python 3.9 or later with SQLite on the app’s `PATH` and restart.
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
