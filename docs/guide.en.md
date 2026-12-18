[简体中文](guide.md) · **English** · [한국어](guide.ko.md)　·　[Back to README](../README.en.md)

# Operator guide

Fixed walkthroughs here use `--discard-unmatched` to preserve example IDs and counts. Omit it for new tasks to retain permitted keyword misses as `unmatched`. See the [default queue](../README.en.md#queue).

No table migration is required. New task rules store `keep_unmatched`. Older tasks without it still filter `off_topic`. Never open upgraded stores or snapshots with `v0.1.0`. Its default list includes misses, its review cannot process them, and it ignores withdrawals. Run `python3 -I -S -B tests/workspace.py --sample` on the [synthetic trilingual data](../examples/keyword-review.csv). 保留 counts inquiries on the default list, 待确认 all misses, and 误收 unrelated default hits. Regression only, with no accuracy estimate.

Start with a fresh directory. You do not need to run the README walkthrough first. These exercises use only synthetic data from this repository. The commands share one SQLite file that the local browser desk and MCP server can read without connecting to any platform.

[Setup](#setup) · [Profiles](#profiles) · [Inputs](#inputs) · [Scoring and duplicates](#scoring) · [Queries](#queries) · [Review](#review) · [Browser](#browser) · [MCP](#mcp) · [Storage](#storage) · [Troubleshooting](#troubleshooting)

For channel formats, see the [contract walkthrough](channels.en.md). `contract` and `sources` need no persistent task. Only bundled fixtures can enter the channel demo.

All local features are free. Run `python3 -I -S -B run.py license` to read the terms before creating any tasks and use `sources` to check access. See [costs and permissions](costs.en.md).

<a name="setup"></a>
<a name="guided"></a>
## Try the in-memory walkthrough

Follow the [four steps in the README](../README.en.md#guided) with `demo --guided`. This mode stays in memory and ignores the persistent `--state` path. The import form sends only the preview digest and form metadata. No file uploads, excerpts or URL inputs are enabled. Switching languages keeps your progress. Return to the list to see rules, scores and states. Approval grants no contact permission.

- Keep `--guided` separate from `--channel` and `--capability`. For `guided_sample_only`, use the original `examples/demo.json` and run the walkthrough alone. If your rules produce `guided_profile_mismatch`, try the independent task below.
- If two tabs confirm the same initial preview, the second submission returns HTTP 409. Return to the list and check the new counts before resubmitting. Unchanged replays count duplicates on that receipt and preserve previous approvals.
- On macOS use `/bin/sh Demo.command --guided` even if extraction stripped execute permissions. No permission change is necessary. If `/usr/bin/python3` is missing, use an existing interpreter meeting the prerequisites with the README command. Stop if installation is needed.

## 1. Set up an isolated workspace

Start at the root of your trusted local copy. Check for `run.py`, `profiles.json`, `app/` and `examples/`. Run the [prerequisite checks](../README.en.md#prerequisites-and-installation) first. The commands work in zsh and Bash on macOS. `-I` isolates Python from user environment settings, `-S` skips site initialization and `-B` prevents bytecode writes.

<!-- example: fresh -->
```sh
REVIEW_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$REVIEW_DIR"
```

Save the printed path. Each `mktemp -d` call creates a new private directory that Git ignores. Use the same terminal for every block below. Put the global option `--state` before the subcommand. An existing directory must belong to you, have no group or other permissions and not be a symlink.

Use `create` to initialize a store from the CLI. A workspace with creation permission can also initialize it. A query or desk launch on a missing path returns `missing_database` without creating a database. The default desk and MCP sessions open SQLite read-only.

<!-- example: seed -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create sales geo --discard-unmatched
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" tasks
```

`sales` is the task name. `geo` selects a business profile. `tasks` should return `["sales"]`. The first import adds 5 records with IDs 1 through 5. `--basis synthetic` identifies the repository fixture. For permitted material, record the purpose or authorization in up to 240 characters. The tool cannot verify that authorization. Filtered text stays out of the review queue.

<a name="profiles"></a>
## 2. Configure a business and its regions

### Limit logistics inquiries by region and trigger

<!-- example: lane -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create lane logistics --region GB --region KR --trigger quote --trigger 견적 --block spam --alias-block vendor --discard-unmatched
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import lane examples/items.csv --basis synthetic
```

Of 5 inputs, 2 fail the region filter, 1 lacks a trigger and 2 enter the queue. Region and language are independent. The tool uses the supplied region and does not infer it from IP addresses. Repeating `--region` accepts any listed region. Records missing a region fail an active region filter.

The logistics example treats explicit Chinese requests such as “可以报价吗” as intent. Earlier customer turns can supply context. Staff replies cannot add points. Updates to `profiles.json` affect new tasks only. Use `info` to inspect a saved task’s rules and leave the existing database intact.

### Define a custom profile

Here is the complete [examples/audit.json](../examples/audit.json). To adapt it, keep all three fields in a separate private file and pass its path with `--profiles`.

<!-- example: profile -->
```json
{
  "audit": {
    "topics": ["AI visibility", "AI search"],
    "intent": ["audit", "quote"],
    "exclude": ["hiring"]
  }
}
```

<!-- example: custom -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create focused audit --profiles examples/audit.json --region GB --region CA --trigger audit --trigger quote --block "we offer" --alias-block vendor --discard-unmatched
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import focused examples/demo.json --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" info focused
```

Expect this receipt for the import.

<!-- example: customReceipt -->
```json
{"added": 2, "duplicates": 1, "filtered": {"blocked": 1, "off_topic": 1, "region": 6, "trigger": 1}, "received": 12, "task": "focused"}
```

- `topics` applies to text and context. `intent` and `exclude` apply to the text only. All three fields are required. The first two lists must contain at least one term each.
- Optional `intent_ignore` applies only to intent terms. The logistics profile uses `["申请报价"]`. Omit it or use an empty list for ordinary matching.
- `--trigger` requires at least one trigger in the text. `--block` checks both text and alias. `--alias-block` only checks the alias. Each option can be repeated.
- Each list takes up to 100 terms of up to 64 characters each. Business, task, platform, feed and author identifiers follow `[a-z][a-z0-9_-]{0,39}`. Free text supports UTF-8.
- A task stores the normalized rules at creation. Changing the source file leaves existing tasks unchanged. Import the same fixture into a new task to compare two versions.

<a name="inputs"></a>
## 3. Import files and selections

When each row has a permission, refusal or withdrawal, follow the [form workflow](intake.en.md#file). Generic `import` does not process permission fields. Forms and ordinary imports have separate source identities. Keep them separate.

For several turns in one ticket use [ticket upload or paste](support.en.md#file). Set `--intake-kind support` at `desk` startup or `--kind support` for `intake`. A session has one schema. Check ticket versions first. Approval does not transfer to revised content.

The `local_intake` entry in `sources` lists size limits and default headers for CSV, TSV and JSON in both schemas. On `source_conflict` or `incomplete_intake_schema`, stop using the store and check links and backups. The system will not guess which item to withdraw. Each query uses one snapshot. Refresh for newly committed state.

These commands create a separate `inbox` task. The review state of `sales` stays intact.

**Missing regions**　With `--region` set, a missing region or `--`, `unknown`, `n/a`, `IP未知`, `未知`, `未提供`, `미상` or `알 수 없음` that does not match directly is counted as `region_unknown`. Other mismatches count as `region`. Add `--include-unknown-region` when creating the task to retain unknowns. No inference from IP or language. A query matches only the region actually supplied.

**URL cleanup**　Queries are rejected by default. For ordinary CSV or JSON only, add `--strip-query` to both the preview and confirmation commands below. For `https://example.invalid/watch?v=fake-1&utm_source=demo` supply `source_id` equal to `fake-1`. IDs and values must contain 1–64 ASCII letters, digits, underscores or hyphens. At most one of `id` and `v` is allowed and must match the ID. Other accepted keys are `utm_source`, `utm_medium`, `utm_campaign`, `utm_content` and `utm_term`. No repeated keys. Review `query_stripped` and the row flags. Repeat the preview if a parameter changes. Only the base URL and source ID persist. The base URL alone might not locate the original. Use a clean permalink if parameters are essential. Selections, handoffs, forms and tickets never use this conversion. Links are provenance only.

**Outputs**　Lists, details, desk, MCP and exports omit structured `alias`, `bio` and `author_ref`. These optional fields remain in the local database for filtering. `evidence_sha256` covers the displayed evidence object. MCP also omits internal permission statements and review notes. Text, source IDs, links and user-entered filters can still contain personal data. Sanitize inputs before import.

<a name="plan"></a>
### Guarded import

Preview CSV or JSON against an existing task over a read-only connection. This exercise starts by creating that task in a separate step. A preview stops if the database or task is missing.

<!-- example: importPlan -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create inbox geo --discard-unmatched
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import inbox examples/items.csv --basis synthetic --dry-run
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" info inbox
```

Inspect the 1-based entries in `rows`. The CSV header is excluded. Rows 1 and 3 would score 100 and 80. Row 2 matches an exclusion and rows 4 and 5 are off topic. Expect `would_add` of 2 and `total` of 0. `duplicate_in_batch` means a record appeared earlier in the batch. `already_stored` means it exists in the task. The receipt omits source text and the permission statement.

Before writing, one transaction rechecks the task identity and rules, format, ordered parsed input, permission statement and row outcomes. `plan_changed` means the batch did not match and nothing was written. Preview and review it again. `invalid_plan_id` indicates malformed input. The identifier checks consistency only. It cannot establish permission or replace review. Keep it local because it relates to specific input.

To pin the preview, review it, run `read -r PLAN_ID` separately in this terminal, then paste the 64 lowercase hex characters of `plan_id` and press Enter. Append `--expect-plan "${PLAN_ID:?}"` to **only the first command** below. Ordinary imports without this option write directly.

<!-- example: inputs -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import inbox examples/items.csv --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import inbox - --format csv --basis synthetic < examples/items.csv
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" select inbox --basis synthetic < examples/selection.json
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" feed-file inbox bulletin examples/synthetic.xml --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" feed-file inbox reports examples/synthetic.atom --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" info inbox
```

| Input | Expected result |
| --- | --- |
| [CSV file](../examples/items.csv) | 5 received, 2 added, 3 filtered |
| Same CSV on standard input | 0 added, 2 duplicates, 3 filtered |
| [Browser selection](../examples/selection.json) | 1 added |
| [RSS file](../examples/synthetic.xml) | 2 received, 1 added, 1 filtered |
| [Atom file](../examples/synthetic.atom) | 1 added, using published time |
| `info inbox` | 5 total, all pending |

### Selections and fields

`select` reads one JSON object from standard input. Use only a user-selected excerpt that you are allowed to store, and include a clean source link. Keep page text out of shell commands. The example file contains this object.

<!-- example: sample -->
```json
{"platform":"example","url":"https://example.invalid/post","text":"Looking for an AI search consultant","region":"NZ","language":"en"}
```

| Field | Contract |
| --- | --- |
| `platform`, `text` | Required. The platform label follows the identifier rules. Text length is 1–4000 characters. The label records provenance only |
| `source_id`, `url` | Supply at least one. Stable source IDs can have up to 200 characters. Selections require a URL. Use up to 1024 characters, HTTPS and a lowercase ASCII host. Omit credentials, ports, spaces, queries and fragments. The URL is stored as text and never fetched |
| `context` | Optional, up to 1024 characters. Include only context needed to understand the inquiry |
| `region`, `language`, `alias`, `bio` | Optional, up to 200 characters each. Use synthetic or authorized non-personal values. The bio does not affect scoring |
| `author_ref` | Optional non-personal channel code. Several posts can share a channel |
| `heat` | Optional nonnegative integer or numeric string of 1–9 decimal digits. Zero is valid. No effect on score |
| `published` | Optional, e.g. `2026-05-13T07:00:00+08:00`. Include seconds and a time zone. `Z` and up to 6 fractional digits are accepted. Leave blank if unknown |

For ordinary imports, supply CSV headers or a JSON object or array. Empty strings and `null` omit optional fields. Use 1–500 rows of UTF-8 up to 1 MiB, with an optional BOM. Use a regular file or `-` for stdin with `--format csv` for CSV. Invalid rows and extra fields reject the batch by default. Duplicate headers and JSON keys always fail.

Ordinary imports lowercase platform names. Add `--ignore-extra-columns` or `--skip-invalid-rows` to both preview and confirmation. Check `ignored_columns` and `skipped_rows`. Errors give a one-based data row, field, reason and format. Ordinary imports accept long numbers. Preview and receipt flag possible contacts in text or context by data row number only in `possible_contact_rows`. Clean and preview again. Check manually even without a warning. Links accept percent-encoded UTF-8 text. Controls, encoded separators, dot segments and account paths fail. Use a source ID without a link instead.

`feed-file` reads title, description and pubDate in local RSS 2.0 files and title, summary and published in Atom 1.0 files. Atom updated is never substituted for publication time. The parser reads text without following links or attachments. Each XML file is limited to 512 KiB, 100 entries, 32 nesting levels, 5000 elements and 40 attributes per element. DTDs and entity declarations are rejected. Each entry needs a guid, id or usable link. The value used as an identifier is limited to 159 characters. Use a unique, stable name per feed. Renaming changes its deduplication key. The online `feed` command always fails closed in this build.

<a name="scoring"></a>
## 4. Understand scoring and duplicate detection

The filters run in order, `region` → `blocked` → `trigger` → `excluded` → `off_topic`. Only the first reason is counted for each filtered record. Fingerprints are compared after filtering.

| Condition | Points |
| --- | ---: |
| Topic in the text | 50 |
| Topic only in context | 30 |
| Intent term in the text | +50 |

The two topic scores are mutually exclusive. Each component counts once at most. Intent alone cannot qualify a record. Matching uses Unicode NFKC normalization, case folding and whitespace normalization. ASCII terms starting and ending with an alphanumeric character use ASCII alphanumeric boundaries. For example, `geo` does not match `geography`. Other terms use substring matching. The rules cannot interpret sarcasm, negation or unlisted synonyms.

`intent_ignore` follows the same matching rules. An intent match is ignored only if one exception phrase fully contains that occurrence. Exceptions keep the text intact and never merge adjacent spans or change topic, trigger, block or exclusion checks. “海运申请报价流程已完成” (sea freight quote request completed) scores 50. “上次海运申请报价已取消，这次请报价” (previous request cancelled, please quote again) still scores 100. The detail view includes `reasons.intent_ignore` only for matched exceptions. Only positive matches appear in the list.

Within a task, the SHA-256 fingerprint covers platform, stable source ID (falling back to URL), normalized text and normalized context. The first evidence and review state survive a replay. Changes to heat, region or time alone do not update the record. A change to normalized text or context creates a new pending record. Give each comment on the same URL its own ID to avoid merging identical short replies. The tool does not link people across platforms.

<a name="queries"></a>
## 5. Query a post, a time window or new arrivals

<!-- example: window -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --author-ref channel_a --order arrival --limit 1
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --author-ref channel_a --order arrival --limit 1 --after-id 1
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --work-url https://example.invalid/g1
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --since 2026-05-14T00:00:00Z --until 2026-05-15T00:00:00Z --order time
```

The first query matches 2 rows and returns 1 with `next_after_id` set to 1. Keep the same filters and pass `--after-id 1` to see ID 5. The third query returns g1. The last query selects May 14 in UTC and returns only g2. The local date on g3 is May 14, but its timestamp falls on May 13 in UTC.

| Options | Behavior |
| --- | --- |
| `--query`, `--alias`, `--bio` | Normalized substring search on the text, alias or bio respectively |
| `--region`, `--platform`, `--author-ref`, `--work-url` | Normalized equality for the first two. Exact matches for channel code and full URL, including path case |
| `--since`, `--until` | Publication time, inclusive start and exclusive end. Either bound skips records without publication time. `observed` records local ingestion time |
| `--minimum`, `--status` | Minimum score from 0 to 100. States are pending, approved and rejected |
| `--order` | score ranks highest first, time newest first, oldest earliest first, arrival in ascending database ID order |
| `--limit`, `--offset`, `--after-id` | 1–100 per page, default 20. Offset defaults to 0. Only arrival with zero offset returns a cursor |

IDs are allocated across the database and may have gaps in one task. The cursor tracks new records only. It cannot detect status changes on existing rows. `list` returns the current page and total matches. Text excerpts are limited to 240 characters. Use `show` for full evidence.

<a name="review"></a>
## 6. Review batches and recover from conflicts

Use the synthetic records from this exercise only. Confirm IDs 1 and 4 in `sales` are pending before proceeding.

<!-- example: bulk -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" review sales approved 1 4 --expected pending --note "sample checked"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --status approved --order arrival
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" review sales pending 4 --expected approved --note "second look"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" review sales rejected 4 --expected pending --note "practice"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" show sales 4
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" info sales
```

The history of ID 4 should show approval, a return to pending and rejection. Expect 5 records, 1 approved, 1 rejected and 3 pending. A batch accepts 1–100 distinct IDs, with a note of up to 300 characters. `--expected` defaults to pending. The new state must differ from the expected state.

**Intentional failure.** The first command below exits with code 2 and `missing_or_stale` because ID 4 has already been rejected. Run the two commands separately in an interactive terminal, including the second one after the failure.

<!-- example: stale -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" review sales approved 2 4 --expected pending
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" show sales 2
```

ID 2 stays pending with an empty history. Re-read records before resolving a conflict. Do not blindly change the expected state to force a retry. Approval is a local review decision. It grants no permission to contact anyone and sends nothing.

<a name="export"></a>
### Export approved records

Use the `sales` task from this guide. After item 4 was reopened and rejected, only ID 1 remains approved. The commands print JSON and save a CSV in the current practice directory.

<!-- example: exportGuide -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --format csv --output "${REVIEW_DIR:?}/approved.csv"
```

Only approved items in this task matching the [filters](#queries), in ID order. No `status`, `order` or `offset`. Above 2,000 rows or 4 MiB the default returns `export_too_large`. Set `--limit` (1–2000), then pass `next_after_id` to `--after-id` until `null`. Find the cursor in JSON or the CSV file receipt. Paged CSV on stdout sends its receipt to stderr. A single oversized row returns `export_item_too_large`. Recheck if status changes between pages.

**Files.** Without `--output` the command writes to stdout. For a file, use a new name with the matching extension in a private directory you own. Avoid symbolic links. `export_exists` signals a name collision. `export_extension` indicates a mismatched extension. `sha256` covers the file bytes. `items_sha256` covers the JSON records. CSV uses blank cells for missing values and lowercase text for booleans. It adds an apostrophe before potential spreadsheet formulas. Use JSON to preserve literal values.

**Review.** Summaries include source, URL, region, times, heat, score and components, approval time, up to 240 characters and the evidence digest `evidence_sha256`. `excerpt_truncated` indicates a shortened excerpt. Defaults omit aliases, author references, bios, context, notes and permission statements. Add `--include-context` and `--include-notes` for context and the approval note. In the desk select fields and refresh the preview. Excerpts, source IDs and URLs may still be sensitive. Verify full local evidence with `show`. Revocation affects future exports. Handle copies already saved separately.

**Desk.** Add `--allow-export` to the `desk` command below. Open **Approved → Export approved**, check the count and filters, then download. If matching approvals change after preview, the download returns `409`. Reopen the preview. The separate **Download page JSON** link includes the current page only and may contain pending or rejected records.

**MCP.** Enable `--allow-export` at startup to expose `export_approved`. It returns JSON from the bound task, limited to 100 rows and 64 KiB of JSON content. There is no file or path argument. This opt-in is independent of review and selection permissions. See [tool contracts](agents.en.md).

<a name="browser"></a>
## 7. Review in a browser and submit a selection

See the [browser walkthrough](browser.en.md) and [platform and host evidence](browser-access.en.md). Manual input is separate from single-page grants. Dedicated `--browser-run` mode exposes only six browser tools. The persistent desk can revoke a grant only with `--allow-browser-stop`. Backups stop unfinished grants in the copy.

<!-- example: writeDesk -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" desk sales --allow-review --selection-basis synthetic
```

`desk` defaults to read-only. The two switches above separately enable reviews and selections for this synthetic exercise. Open the printed URL and select **English**. Check the terms in **Task rules**, return to the list and choose **Add selection**. Paste the platform, URL and text from the selection example above. Check the scope, tick the confirmation box and submit. The page does not read the clipboard, current tab or account data automatically. Submitting the same selection again should count as a duplicate. Stop the process with `Ctrl+C`.

The status tabs show task-wide counts. Choose **Rejected** to check item 4, then **Clear filters**. Use **More filters** for alias, bio, author reference, post URL, timestamps with offsets, score threshold, page size and arrival cursor. Choose **Search / refresh** to apply the changes. Switching languages resets unsaved checkboxes and form entries.

**Download page JSON** exports the current filtered page only. It cannot restore the database. Previews and downloads may contain original excerpts. Keep session links, browser history and exports private.

<a name="mcp"></a>
## 8. Test MCP without installing a host

Start with `python3 -I -S -B run.py doctor` to check read-only permissions and compare queries across two protocol versions. It launches only RUNE processes. See [scope and host differences](host-tests.en.md#doctor).

The here-document below closes standard input after the final `RPC` line. Keep each JSON object on its own line. Running `mcp` without input leaves the process waiting for a client.

<!-- example: mcp -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" mcp sales <<'RPC'
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"offline-check","version":"1"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"list_items","arguments":{"region":"CA","limit":1}}}
RPC
```

Expect 3 lines of JSON-RPC output with IDs 1, 2 and 3. The initialization notification has no response. Line 2 lists 4 read-only tools. Line 3 has `result.isError` set to false. Parse `result.content[0].text` as JSON to see g4 from region CA. Its state should be rejected if you followed the review steps above.

To check per-request metadata in a separate process, run the following.

<!-- example: modern -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" mcp sales <<'RPC'
{"jsonrpc":"2.0","id":4,"method":"server/discover","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{}}}}
RPC
```

Response 4 includes `2026-07-28` in `supportedVersions`. These checks exercise the implementation without establishing host compatibility. To preview configurations, run the following.

<a name="clients"></a>

<!-- example: clients -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales cursor
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales codex
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales deepseek
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales workbuddy
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales codebuddy-cli
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales workbuddy-code-ide
```

The first three previews emit JSON, TOML and YAML. The final three show `host_tested: false`. Use them as offline references only. Do not import the full output. The office desktop preview `workbuddy` reports `transport_unverified` with manual launch arguments. The `codebuddy-cli` and `workbuddy-code-ide` results report `reference_only` and show one `stdio` entry for `mcpServers` inside `manual_reference_only`. Preview does not detect versions, read host settings, launch a host or create a task. Keep the local paths private. See [Tencent versions](agents.en.md#tencent) and the [host and tools matrix](agents.en.md).

<a name="storage"></a>
## 9. Save, restore and clean up

Save the absolute path in `REVIEW_DIR`. In a new terminal, set the variable to the saved path and check it with `tasks`. Running `mktemp` again creates a different directory.

### Make a full database copy

Stop the desk and MCP processes using the source database. Let imports and reviews finish. The next command copies **all tasks in this database**, including permission statements, evidence, rules and review history. Create an empty private directory on a trusted local filesystem and keep its path.

<!-- example: backupDir -->
```sh
BACKUP_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$BACKUP_DIR"
```

<!-- example: snapshot -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" snapshot "${BACKUP_DIR:?}"
```

`snapshot` opens the source read-only, uses the SQLite backup API, checks the copy for structural and foreign key consistency and saves it as `local.sqlite`. The destination must be empty and accessible only to you. Other files in the source directory are left out. Both databases are unencrypted. Keep them private and out of version control.

After a writer crashes, a read-only command can let SQLite roll back a hot journal through a temporary connection. For `database_recovery_required`, keep the journal, restore owner write access to the directory and database, then retry. Reopen the session on `database_changed_reconnect`. Cross-site navigation is limited to top-level desk entry pages. Keep downloads and writes same-origin.

If you ran only the commands in the previous sections and skipped the manual browser submission, expect this receipt.

<!-- example: snapshotReceipt -->
```json
{"items": 14, "reviews": 4, "tasks": 4}
```

`items` counts all accepted records across tasks. `reviews` counts state transitions. If you also saved the synthetic selection in section 7, `items` will be 15 and the other counts will stay the same. Continue with the recovery checks only after a successful snapshot. Otherwise, a command pointing at the empty directory can create a blank database.

### Reopen and verify the copy

<!-- example: restore -->
```sh
python3 -I -S -B run.py --state "${BACKUP_DIR:?}" tasks
python3 -I -S -B run.py --state "${BACKUP_DIR:?}" info sales
python3 -I -S -B run.py --state "${BACKUP_DIR:?}" show sales 4
```

`tasks` should return `["focused", "inbox", "lane", "sales"]`. Expect 5 records in `sales`, or 6 with the optional selection. Item 4 remains rejected with three transitions. Point `--state` at `BACKUP_DIR` to work in the independent copy. To preserve the backup unchanged, make another working copy from it first.

Remove only the directories and downloads you identified as belonging to this exercise. [Retention and erasure](lifecycle.en.md) are opt-in. No period is set by default. Multi-user access controls are unavailable. File deletion cannot guarantee secure erasure. There are no services, scheduled jobs or dependencies to uninstall.

<a name="troubleshooting"></a>
## 10. Troubleshooting and exit codes

Successful business commands return JSON and exit 0. Handled input errors go to stderr and exit 2. Argument parsing errors also exit 2 and print usage text. `Ctrl+C` exits 130. The desk prints its URL to stderr. MCP writes protocol replies to stdout.

| Symptom | Check and recover |
| --- | --- |
| Missing Python, module or script | Return to the directory containing run.py and check the existing interpreter for the prerequisite modules. The launcher uses /usr/bin/python3. Stop and record any missing component if prompted to install |
| `REVIEW_DIR` unset | Set it to the saved directory or start again at step 1. Keep --state explicit to avoid opening a different database |
| `private_state_required`, `unsafe_database` | Check owner, mode and links for both directory and database. Suggested modes are 700 and 600 respectively. The database must be a regular file you own with just one hard link. Use a new private directory that you own. Leave others' files untouched |
| `missing_database`, `snapshot_not_empty` | Verify the source path and use a new empty private destination. Keep any existing files intact |
| `snapshot_timeout`, `snapshot_check_failed` | For a timeout, stop concurrent work before retrying. For a failed consistency check, preserve the original and pause writes for investigation |
| `unknown_business`, `task_exists`, `unknown_task` | Distinguish profile and task names. Check --profiles, --state and the tasks list |
| `invalid_header`, `invalid_json`, `row_2:unsafe_url` | Compare fields, UTF-8 and duplicate keys against the fixtures. Row numbers count input records. Exclude links containing signatures or session information |
| `invalid_time`, `invalid_window`, no results | Check seconds, time zones and bound order. Remove filters one at a time and inspect filtered in the import receipt |
| `missing_or_stale`, `invalid_transition` | Check the state of each ID with show. Avoid duplicate IDs and same-state updates |
| HTTP 403, 404 or connection failure | Use the full URL from the running process on the same machine. Refresh stale forms and confirm write permissions. Use a regular local browser window without embedding or port forwarding. Writes fail when the browser omits `Origin` or sends `null`. Keep validation enabled and use the CLI if needed |
| Silent MCP process, `-32602`, `isError` | Check newline framing, initialization, metadata and grants. Each input line is limited to 65536 bytes including the newline. Use integer IDs and inspect the returned error |
| `invalid_input_or_storage` | Check the input is a trusted regular UTF-8 file. Verify disk space and write access. Stop competing database processes before checking again |
| `offline_build`, `adapter_not_connected`, `unsupported_scope` | No platform integration is connected. Use only permitted local material |
| `unsafe_preview_path` | A path contains a variable expansion marker or a control character. Preview Tencent hosts with plain trusted paths and keep page text out of commands |
| `notice_unavailable` | Restore `NOTICE` and `LICENSE` from a trusted copy of the same revision. Both belong at the root as readable, nonempty UTF-8 regular files of at most 64 KiB each, without symlinks. No purchase or activation is required |

The following check should return `adapter_not_connected` and exit 2. It makes no platform request.

<!-- example: closed -->
```sh
python3 -I -S -B run.py check douyin authorized_video_comments
```

[Back to README](../README.en.md) · [Contributing](../CONTRIBUTING.md#en) · [Security](../SECURITY.md#en)
