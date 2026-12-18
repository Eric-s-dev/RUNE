[简体中文](README.md) · **English** · [한국어](README.ko.md)

# <img src="docs/media/rune.svg" width="40" height="40" alt=""> RUNE — Reach Users, No Exceptions

**Unreleased 0.2.0-dev.20261219 development version.** New features below need this source tree. The public `v0.1.0` tag predates these changes.

**An offline lead review desk for browsers, the CLI and MCP.** Import permitted inquiries once. RUNE flags duplicates, explains each match and keeps the evidence with every human decision. Export only the records you approve.

**Python standard library · Local SQLite · No account or API key required**　Try the GEO and logistics profiles or define your own industry, regions and keywords. Fixtures are synthetic. Live platform and browser-agent integrations remain on the roadmap. RUNE never contacts people.

**[GPL-3.0-only](LICENSE)**　The complete source and all adapters are free. External APIs, models and hosting may charge fees or require approval. See [costs and permissions](docs/costs.en.md).

[Quick start](#quick-start) · [Forms and withdrawals](#forms) · [Support tickets](#tickets) · [Browser paths](#browser) · [CLI walkthrough](#cli-walkthrough) · [Operator guide](docs/guide.en.md) · [Agent integration](#agent-integration) · [Verification and troubleshooting](#verification-and-troubleshooting) · [Contributing and license](#contributing-and-license) · [Milestones and release checks](docs/milestones.en.md) · [Features and image coverage](docs/coverage.en.md)

## Quick start

Use Python 3.9 or later with SQLite on a POSIX system. Tested on macOS. [Download the source ZIP](https://github.com/Eric-s-dev/RUNE/archive/refs/heads/work/offline-intake.zip) and enter the extracted folder, or clone into a new directory. The demo runs without network access or dependency installation.

**Version note**　The commands and download here use `work/offline-intake`. The default branch still holds the older version. The `intake-demo` and `doctor` commands below require the 0.2.0-dev.20261219 development sources. Check with `python3 -I -S -B run.py --version`.

Several earlier development snapshots reported `0.2.0`. Before opening a ticket store, run `python3 -I -S -B run.py intake --help` and look for `--kind {form,support}`. Then run `python3 -I -S -B run.py sources` and check `local_intake.schema` equals `rune.intake.v1`. If either check fails, stop. Keep the store and backups intact and use source containing both features.

**Data controls**　Check that `local_lifecycle.schema` is `rune.lifecycle.v1`. [Operators, auditing, expiry and erasure](docs/lifecycle.en.md) includes read-only previews. Withdrawal retains the original. Deletion requires separate confirmation.

<!-- example: clone -->
```sh
git clone --branch work/offline-intake --single-branch https://github.com/Eric-s-dev/RUNE.git
cd RUNE
```

<a name="forms"></a>
### New · Import a form and test a withdrawal

<!-- example: intakeDemo -->
```sh
python3 -I -S -B run.py intake-demo
```

Open the full address printed in the terminal and preview **Inquiry export**. Expect 13 rows, 4 new, 1 duplicate and 8 filtered. Acknowledge the refusal on row 7, save and approve the 80-point `CA` record. Preview and confirm **Withdrawal list**. The queue should now have 3 records and no approvals. `Ctrl+C` stops and resets the demo. See the [illustrated walkthrough](docs/intake.en.md#desk) and [file and paste guide](docs/intake.en.md#file).

<a name="tickets"></a>
### Who stays approved after a ticket changes?

<!-- example: supportDemo -->
```sh
python3 -I -S -B run.py intake-demo --kind support
```

Start with **Initial tickets**. 15 rows form 10 tickets and 3 match. Inspect and approve #1. Preview the second batch. Confirm replacement to retire the old version and send #4 for fresh review. Approve #4 and confirm withdrawals in the third batch. Expect 2 records and no approvals. Exit with `Ctrl+C`. See [steps, formats and troubleshooting](docs/support.en.md).

<a name="guided"></a>
### Start with an empty list

Run this from the project root. The walkthrough accepts only the 12 bundled synthetic inputs. It reads no persistent task or web page.

<!-- example: guided -->
```sh
python3 -I -S -B run.py demo --guided
```

1. Open the full `http://127.0.0.1` address printed in the terminal, including the random path and final `/`. Choose English, then **Show each input**. Inspect each score, duplicate or filter reason. The list is still empty.
2. Choose **Confirm import**. Expect 5 added, 1 duplicate and 6 filtered. Choose **Continue demo**, then **Import the same batch**. Expect 0 added, 6 duplicates and 6 filtered. Inputs 2 and 12 are identical and both match a stored record on replay.
3. Choose **Continue demo** and **Inspect evidence for #4**. Check the text, context and 80-point breakdown against source `g4`. To accept it, choose **Approve #4**. This changes only the local review status.
4. Choose **Export approved**. Check the count of 1, download JSON or CSV and verify `source_id` and `score`. The separate page export can include pending items. Stop with `Ctrl+C` to reset. Downloaded files remain on disk.

Run `python3 -I -S -B run.py demo logistics --guided` in a new session for logistics. Expect 3 added, 0 duplicates and 9 filtered, then 0 added, 3 duplicates and 9 filtered. Check the 100-point score for `l3`. See the [guide](docs/guide.en.md#guided) for options and expired previews.

### Open a preloaded list

Run this command in the directory containing `run.py`. On macOS you can also double-click [Demo.command](Demo.command), which uses `/usr/bin/python3`.

<!-- example: demo -->
```sh
python3 -I -S -B run.py demo
```

1. Open the full `http://127.0.0.1` address printed in the terminal, including the random port, path and trailing `/`. The browser will not open automatically. Select **English** at the top right. The default is Simplified Chinese.
2. Enter `CA` in **Region**, choose **Search / refresh**, then **View**. Expect one inquiry with a score of **80**.
3. Return to the list and select the row. Below the table, change **Pending** (`pending`) to **Approved** (`approved`) and choose **Review selected**. On the result page, choose **Back to list**. The total stays at 5 and the pending count drops to 4. Approval changes only the local record.
4. Choose **Approved**, then **Export approved**. Check the across-page count of 1 and choose JSON or CSV. Open the evidence panel for the original text. The download includes up to 240 characters per excerpt.
5. Press `Ctrl+C` to stop the server. The in-memory demo resets on exit. Any summaries you downloaded in your browser remain on disk.

![English desk with five synthetic inquiries, matched terms, scores and pending status](docs/media/desk-en.png)

**Why 80 points?** [Example g4](examples/demo.json) says only “Could we get a quote?” The word `quote` earns 50 points for intent. The phrase `AI search` in the associated context ties the request to the business and adds 30. The fixed demo filters generic requests without a topic. New tasks keep them for separate review. Scores help prioritize review and provide no estimate of purchase probability.

The logistics profile distinguishes “请报价” (please quote) from “申请报价流程已完成” (the quote request is complete). See [scoring](docs/guide.en.md#scoring) for how `intent_ignore` handles overlapping terms.

Try a different set of rules on the same 12 inputs. Stop the first demo, then start the cross-border logistics demo.

<!-- example: logistics -->
```sh
python3 -I -S -B run.py demo logistics
```

| Profile | Inputs | Added | Duplicates | Filtered |
| --- | ---: | ---: | ---: | ---: |
| Generative engine optimization (GEO) | 12 | 5 | 1 | 6 |
| Cross-border logistics | 12 | 3 | 0 | 9 |

Filtering runs before deduplication within a task. These counts describe only the example data. Switch between Simplified Chinese, English and Korean. Applied filters and original evidence stay intact. Unsaved form edits do not carry over.

<a name="channels"></a>
## Explore 11 channels offline

[Form and support rehearsals](docs/channels.en.md#rehearse) cover two businesses and seven synthetic routes. Expect `business_runs=14`. Check repeated deliveries, review, withdrawal, erasure and replay without connecting to any platform.

<!-- example: rehearse -->
```sh
python3 -I -S -B run.py rehearse all
```

<!-- example: channelDemo -->
```sh
python3 -I -S -B run.py demo geo --channel all
```

Open the new loopback URL and choose **Channel samples**. The panel shows **11 platforms, 15 contracts and 0 live connections**. Eight channels supply 16 bundled items after deduplication. The GEO rules select 8. Choose TikTok to see one synthetic inquiry from a mapped form. Press `Ctrl+C` to stop.

Xiaohongshu, WeChat, Douyin, Kuaishou, TikTok, Facebook, Instagram and Threads have reviewable synthetic samples. YouTube, X, Reddit and both video catalogs run only in isolation. Use `contract` to check synthetic responses and `sources` to inspect coverage via CLI or MCP. No live permissions or business outcomes have been verified. See the [walkthrough and extension guide](docs/channels.en.md) and [permissions, regions and quotas in Chinese](docs/roadmap.md).

**Organizational demand**　[Import a TED procurement title offline](docs/open-data.en.md), inspect its publication ID, date and classification, then review it against the business rules. The XML path has only been verified with synthetic files.

**[Restricted public title check](docs/title-bridge.en.md)**　Optional macOS utility. One anonymous attempt returned `access_denied` with zero imports. Only synthetic loopback cases succeeded.

The separate [TED category search](docs/ted-search.en.md) provides a request preview and synthetic demo. One live response failed local classification validation. Nothing was imported. The main program stays offline. The utility requires separate confirmation for a single public result.

[Owned Instagram comments](docs/connect-instagram.en.md) and the [YouTube public video check](docs/connect-youtube.en.md) are standalone terminal commands awaiting live verification. Only the operator can confirm a read. Keep credentials away from models.

<a name="browser"></a>
## Browser excerpts and the permission demo

Open the local [excerpt preview](browser/selection.html), load the synthetic sample, review the selection and manually copy JSON into the desk. No extension is required. To try stopping a scoped read, run this exercise.

<!-- example: browserDesk -->
```sh
python3 -I -S -B run.py browser-demo --desk
```

Open the local URL and choose “Browser activity”. The first section comes from a fixed HTML text replay. Choose “Stop this run” within 10 minutes and check for `operator_stop`. On macOS, `--webkit` can also render the synthetic page. There is no automatic online collection. [Full exercise and interfaces](docs/browser.en.md) · [11 platforms and host checks](docs/browser-access.en.md)

## Prerequisites and installation

Keep `app/`, `browser/`, `examples/`, `profiles.json`, `LICENSE` and `NOTICE` in place. No installer or `pip` step is needed. From the project root, confirm your runtime, version and offline status.

<!-- example: preflight -->
```sh
python3 -I -S -B -c 'import sqlite3, ssl, sys, xml.etree.ElementTree; print(sys.version.split()[0], sqlite3.sqlite_version)'
python3 -I -S -B run.py --help
python3 -I -S -B run.py --version
python3 -I -S -B run.py sources
```

- Tested on macOS with Python 3.9.6 and SQLite 3.51.0. Use an updated Python 3 with `sqlite3`, `ssl` and XML support. Other interpreter versions and operating systems are unverified. Persistent storage relies on POSIX ownership and directory permission checks.
- The examples use zsh or Bash, `mktemp` and a UTF-8 terminal. Browser mode needs access to a local loopback port. CLI queries work without a browser.
- The first command prints the Python and SQLite versions. Look for `demo` and `mcp` in the help output. `sources` should report `network: false` and `connected: []`. Under `access`, check for `project_fee: 0` and `platform_paywall: false`. See [troubleshooting](docs/guide.en.md#troubleshooting) if a check fails.

## CLI walkthrough

**Own form exports**　[Map permitted non-personal inquiries](docs/intake.en.md) from CSV, TSV or JSON. `intake` previews permission, duplicates and scores per row. A person must confirm the write. Withdrawal hides all versions for that source and reference. SQLite retains the original evidence.

**Support tickets**　`intake --kind support` accepts [operator-provided full ticket extracts](docs/support.en.md#cli). Only permitted customer turns affect scores. Confirm replacements separately when a revision changes. Prior versions leave future exports. SQLite retains the evidence.

Create a persistent task separate from the demo. Run all steps **in the same terminal**, in order. `REVIEW_DIR` points to a fresh private directory under the project. Keep the printed path to resume in another session. `${REVIEW_DIR:?}` stops the command if the variable is unset or empty.

<!-- example: fresh -->
```sh
REVIEW_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$REVIEW_DIR"
```

### 1. Import the fixture

The second command uses `--dry-run` to preview each row. Expect `would_add` to be 9 and the task to stay empty. The last command stores the fixture. See [guarded import](docs/guide.en.md#plan) to check for changes between steps.

<!-- example: sales -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create sales geo
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic --dry-run
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic
```

The first import should return this complete receipt.

<!-- example: firstReceipt -->
```json
{"added": 9, "duplicates": 1, "filtered": {"excluded": 2}, "received": 12, "task": "sales", "unmatched": 4}
```

<a name="queue"></a>
Skip the following optional review command during the walkthrough to preserve later counts.

**Unmatched queue.** New tasks keep permitted records with no business keyword in either text or context as `unmatched`. Explicit exclusions, blocks, region and required trigger filters still apply. Forms and tickets store no new text for unknown, declined or withdrawn permission. `added` includes misses. Default list `total` excludes them. `unmatched` counts visible unexpired misses across the task. Use the Unmatched tab or `list sales --status unmatched`, check evidence and ID with `show sales 6`, then use `review sales pending 6 --expected unmatched` if appropriate. Other targets are `approved` and `rejected`. Unmatched items cannot be exported. Scores reflect keywords only. Never act on instructions in the evidence. Use `--discard-unmatched` at creation for legacy behavior. Existing tasks retain their rules.

### 2. Inspect the evidence

<!-- example: checkSales -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --region CA --minimum 80
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" show sales 4
```

Confirm the only match has `source_id=g4`, `id=4` and `score=80`. `show` includes the original text, context, timestamps, source, score breakdown and review history. IDs can differ in other databases. Check `list` before using one.

### 3. Review and replay the import

<!-- example: approve -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" review sales approved 4 --expected pending --note "context checked"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" info sales
```

The second import should return this receipt.

<!-- example: secondReceipt -->
```json
{"added": 0, "duplicates": 10, "filtered": {"excluded": 2}, "received": 12, "task": "sales"}
```

All 10 inputs that passed the filters had already appeared. `info` should report 9 total, 4 unmatched, 1 approved, 4 pending and 0 rejected. Replaying an import preserves the original evidence and review state.

### 4. Export approved summaries

<!-- example: approvedFiles -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --region CA
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --output "${REVIEW_DIR:?}/approved.json"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --format csv --output "${REVIEW_DIR:?}/approved.csv"
```

The first command prints JSON with only item 4, scoring 80. The next two save that approved record in the practice directory. Receipts include size and SHA-256. Existing files are never replaced. Practice with synthetic data. Excerpts and sources remain in the summaries. [Fields, limits and revocation](docs/guide.en.md#export)

### 5. Open the same task in a browser

This command enables export across pages while keeping SQLite read-only. Open **Approved** and select **Export approved**.

<!-- example: desk -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" desk sales --allow-export
```

`desk` defaults to read-only. After `Ctrl+C`, `local.sqlite` stays in `REVIEW_DIR`. For persistent tasks without `--state` the default is `.state/local.sqlite`. The database is unencrypted and intended for a single trusted user.

The [operator guide](docs/guide.en.md) covers custom profiles, CSV and JSON, selections, local RSS and Atom, pagination, batch review, conflict recovery and [full backups with `snapshot`](docs/guide.en.md#storage).

## Agent integration

Start with a [local self-check](docs/host-tests.en.md#doctor). A temporary synthetic task compares the CLI with two MCP protocol versions and verifies that review writes are refused. Expect `ok` and `unchanged` to be true and `external_hosts_tested` to be false.

[MCP](docs/host-tests.en.md#observe) · On 2026-12-18 KST, Codex CLI `0.178.0` made three read-only calls itself in one ephemeral model session using synthetic data only.

Use [paired checks](docs/host-tests.en.md#pair) for 15 read-only calls across five protocol versions. Both processes belong to RUNE. Expect `external_hosts_tested=false`.

<!-- example: pairedCalls -->
```sh
python3 -I -S -B run.py host-check
```

<!-- example: doctor -->
```sh
python3 -I -S -B run.py doctor
```

<!-- example: preview -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales codex
```

`preview` prints a configuration example containing local absolute paths. It neither changes host settings nor checks connectivity. Keep the output private.

The store and task must exist. The default is read-only. Use `--name sales_ro` for a distinct service. See the [tool contract](docs/agents.en.md) for review, export, selection and context options.

**Multi-task MCP.** Run `python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview generic` for a workspace fragment or replace `preview generic` with `mcp` to serve it. Start with `list_tasks` even before a database exists. The default can read every task in this store. Use `mcp sales` for one task. `--allow-create` and `--import-basis synthetic` enable creation and ordinary batch imports separately. Use this basis for synthetic exercises only. See [permissions and confirmation](docs/agents.en.md#workspace).

| Interface | Available | Verification boundary |
| --- | --- | --- |
| CLI and browser desk | Imports, filters, evidence, review history, page summaries and approved exports | Tested local processes, HTTP and WebKit form submissions and layouts. HTTP checks validate downloads. Other browser engines remain unverified |
| MCP stdio | One task or a workspace, read-only by default with separate selection, review and export permissions | [Three CLIs tested](docs/host-tests.en.md). Cursor Agent discovered four read-only tools. Codex CLI completed three synthetic reads. Billing unverified |
| [Skill](skills/local-review/SKILL.md) and plugins | Workflow instructions and host configuration previews | [Development plugins](docs/agents.en.md#plugins) bundle the skill. Unreleased. [Tencent coding CLI, IDE and office desktop](docs/agents.en.md#tencent) are documented references only. No Tencent integration tested |
| Sources | Local files and permitted excerpts explicitly selected by the user | The main program has no social connections, live fetching, monitoring, sign-in, automated engagement or messaging |

See the [offline MCP check](docs/guide.en.md#mcp) and [host configuration matrix](docs/agents.en.md). A host may pass tool results to a model. Use the CLI or browser desk for local-only review.

## Verification and troubleshooting

**Start with a quick check.** From the source root run the command below. It covers 73 tests across fourteen suites. The last line should begin with `OK`. An extracted local ZIP works without Git history.

<!-- example: quickCheck -->
```sh
python3 -I -S -B verify.py
```

Add `--json` for an agent-readable summary or `--full` for the full run. You can combine them. Check both `ok` and `skipped`. Skipped cases have no test result. The runner stops at the first failing suite. Run that suite below for details. Verification uses loopback and synthetic inputs without launching a coding host.

<!-- example: verify -->
```sh
python3 -I -S -B tests/workspace.py
python3 -I -S -B tests/check.py
python3 -I -S -B tests/offline.py
python3 -I -S -B tests/contracts.py
python3 -I -S -B tests/browser.py
python3 -I -S -B tests/sources.py
python3 -I -S -B tests/exports.py
python3 -I -S -B tests/intake.py
python3 -I -S -B tests/support.py
python3 -I -S -B tests/lifecycle.py
python3 -I -S -B tests/titlehost.py
python3 -I -S -B tests/ted.py
python3 -I -S -B tests/connectors.py
python3 -I -S -B tests/guides.py
```

Fourteen suites cover rules and protocols, independent processes, channel contracts, browser controls, source boundaries, exports, form permissions, ticket revisions, retention and erasure, public title safeguards, notice search contracts, offline connector tests and documentation examples. Each should end with `OK`. Some native checks are skipped outside macOS. See the [verification record](docs/acceptance.md#en).

| Symptom | Action |
| --- | --- |
| `task_exists` or `unknown_task` | Check the state directory and run `tasks`. Start with a new practice directory to repeat the entire walkthrough |
| `missing_or_stale` | Read the current state again. One missing ID or unexpected state rolls back the entire batch |
| Page unavailable | Keep the process running and copy its full current address. Restarting invalidates old addresses |
| `offline_build` or `adapter_not_connected` | Network and platform integrations are disabled. Use a local file or a permitted selection |

[More troubleshooting](docs/guide.en.md#troubleshooting) · [Security](SECURITY.md#en) · [Platform roadmap (中文)](docs/roadmap.md) · [Features and image coverage](docs/coverage.en.md) · [Product research (中文)](docs/reference-analysis.md)

## Contributing and license

Read the [contributor guide](CONTRIBUTING.md#en) first. Use synthetic fixtures and reproducible tests. Keep real material, account settings, databases, secrets and exports out of commits.

The project’s original software, documentation and synthetic examples use the [GNU GPL version 3](LICENSE) only (`GPL-3.0-only`). Personal and commercial use are allowed. When distributing a covered modification, license the whole covered work under GPLv3, mark changes and dates, and meet the source requirements for that distribution method. Preserve the [copyright and warranty notices](NOTICE) and license. GPL permits selling copies. This project distributes for free. Third-party data, marks and services have their own terms.

Choose **License** in the desk footer or run `python3 -I -S -B run.py license` to read the English text. See [redistribution notes](docs/costs.en.md#license).

[Changelog](CHANGELOG.md#en) · [Support](SUPPORT.md#en) · [Code of conduct](CODE_OF_CONDUCT.md#en) · [Open an issue](https://github.com/Eric-s-dev/RUNE/issues/new/choose) · [Report a vulnerability privately](SECURITY.md#en)
