[简体中文](intake.md) · **English** · [한국어](intake.ko.md)　·　[README](../README.en.md)

# Permitted form exports and withdrawals

Fixed walkthroughs here use `--discard-unmatched` to preserve example IDs and counts. Omit it for new tasks to retain permitted keyword misses as `unmatched`. See the [default queue](../README.en.md#queue).

Turn a minimal export from your own form or incoming inquiry into a review queue. Verify the purpose and remove personal information, authentication data and extra columns before use. Use only permitted non-personal material. Permission flags are operator assertions. RUNE cannot verify entitlement. Approval never contacts anyone.

For multiple customer turns or ordered revisions use the [ticket workflow](support.en.md#demo). The same reference is independent across these workflows. Apply a withdrawal under its original kind and source.

<a name="companies"></a>
## Company lists and target profiles

Double-click the workbench and enter `/business` at the ad source prompt to open the company lane, or choose Company prospecting on the ad intake page. Use `workbench --task catalog --companies` to open a specific task and lane, or `workbench --task catalog --ads` for ads. Dossiers are stored per task. Enter a source code and a permission reference without personal data. Drop or choose an XLSX, CSV or TSV. Review new, duplicate, updated, conflicting and invalid rows and ignored columns. Expand a row to inspect its fields. Confirm only data permitted for local screening. The browser keeps the selected file for confirmation. With scripts disabled, choose the same file again. Confirmation checks the uploaded bytes. Preview again after a file, task or record changes. Company intake, ad intake and call sheets have separate entry points.

Use headings in the first row, up to 128 columns and 5,000 rows, with a 12 MiB file limit. Keep one data worksheet per XLSX and export formulas as values. Company name is the only required column. Common Chinese, English and Korean headings are supported. A stable source row ID makes reconciliation easier. When omitted, RUNE generates a row identifier from the safe fields. Save a unified social credit code as text. Width and case are normalized and the alphabet and check digit are verified. Use a safe HTTPS website or `none` for explicit absence. Leave unknown websites blank. Contact and identity columns are ignored. Rows with possible contacts in text are rejected. Feedback identifies row or column numbers. The sample includes two regions, missing fields, an exclusion and a duplicate. [Company list CSV](../examples/business-companies.csv)

The same valid code is the strongest cross-source match. A different name with the same code is stored as disputed source evidence, with the dossier values retained. Identical names with different valid codes remain separate. A matching source row ID and name can fill blank fields. A conflicting value is recorded in the source evidence while the dossier keeps its earlier value. Uncertain duplicate rows are flagged and skipped until you check the source. Exact source evidence is idempotent. Search by name, full code or source row ID.

See all sources and choose Review and follow up in a dossier. Company review and company batches have their own scope. Ordinary leads and ad summaries keep their own queues. Approved companies can be exported as JSON or CSV with `record_type`, `match_status`, `match_score` and `purchase_intent_score`. Preview a withdrawal before confirming. Withdrawal hides the dossier and all its sources. See the task retention and erasure commands in [Local lifecycle](lifecycle.en.md). Reimport does not extend retention. After erasure, known codes and source row IDs block replay. Check a changed source manually when the company has no code. Whole-store snapshots include company records, profiles and withdrawal restrictions.

Open Target customer profile and load the synthetic example, or edit region, industry, business scope, completed years since founding, operating status and website rules for the task. Region and status use normalized exact matching. Industry and scope use keywords. Each preference has a weight of 1–100. RUNE divides matched weight by all preference weights and rounds to 0–100. Any matching exclusion sets the score to zero and is explained. Missing fields and dates after the scoring date are unknown and earn zero. Age counts completed anniversaries. A February 29 founding reaches its anniversary on March 1 in a non-leap year. Review the impact and examples before saving. The scoring date applies to new imports as well. Changing it requires another preview and confirmation. Fit is for screening. People decide review, follow-up and permission to contact. [Target profile JSON](../examples/business-target.json)

Practice in an empty temporary store with the following commands. The list preview should show 3 new rows and 1 duplicate. Replace `PLAN_ID` with the corresponding import or profile preview ID. After confirmation, the fit scores are 100, 40 and 0. The export example approves only the first company and returns 1 record with a fit score of 100.

<!-- example: companyTask -->
```sh
BIZ=$(mktemp -d)
python3 -I -S -B run.py --state "${BIZ:?}" create catalog logistics
```

<!-- example: companyPreview -->
```sh
python3 -I -S -B run.py --state "${BIZ:?}" business-import catalog examples/business-companies.csv --source directory --basis synthetic
```

<!-- example: companyConfirm -->
```sh
python3 -I -S -B run.py --state "${BIZ:?}" business-import catalog examples/business-companies.csv --source directory --basis synthetic --apply PLAN_ID --confirm
python3 -I -S -B run.py --state "${BIZ:?}" business-show catalog 1
```

<!-- example: companyTargetPreview -->
```sh
python3 -I -S -B run.py --state "${BIZ:?}" business-target catalog examples/business-target.json --as-of 2026-12-28
```

<!-- example: companyTargetConfirm -->
```sh
python3 -I -S -B run.py --state "${BIZ:?}" business-target catalog examples/business-target.json --as-of 2026-12-28 --apply PLAN_ID --confirm
python3 -I -S -B run.py --state "${BIZ:?}" business-list catalog --order match --minimum 40 --eligibility eligible
python3 -I -S -B run.py --state "${BIZ:?}" business-show catalog 1
```

<!-- example: companyExport -->
```sh
python3 -I -S -B run.py --state "${BIZ:?}" review catalog approved 1 --expected pending
python3 -I -S -B run.py --state "${BIZ:?}" export catalog --platform company --format csv
```

<a name="leads"></a>

**Windows 10/11**

1. Download and install the Python install manager from [python.org](https://www.python.org/downloads/windows/). Open Terminal or PowerShell, type `py install 3.13`, press Enter and wait for installation to finish. Skip this step if you already have Python 3.9 or later with SQLite. RUNE never installs Python automatically.
2. Right-click the trusted RUNE ZIP, select **Extract All**, then open the extracted folder.
3. Double-click `Workbench.cmd` to open the workbench. To practice with sample data, double-click `Demo.cmd`. Keep the terminal open. If the desk is already open, return to that window. Press `Ctrl+C` to exit.

The default browser may retain the temporary access URL in its arguments or history. Use a personal computer and keep the link private. Check the full save path for call sheets. If blank, enter a full path to a new local file. If the sheet is locked, close it in Excel first.

On Windows the CLI, desk and plugin default to `%LOCALAPPDATA%\rune`. Use local NTFS storage outside synced or shared folders and avoid links. Access is limited to you, SYSTEM and Administrators. FAT/exFAT cannot enforce the required permissions. Choose existing private folders for exports and snapshots. The snapshot destination must be empty. Unix modes, dot directories and shell syntax below apply to macOS/Linux. See [PowerShell installation and grants](agents.en.md#windows).

Read-only sheet inputs may use mapped drives, UNC shares or exFAT. Call sheets require a local drive with persistent ACLs. OneDrive may upload sheets, so check who can access them. Private storage rejects recognized OneDrive roots and cloud placeholders. Other sync tools may go undetected. Detected folder redirects stop the operation. Use Python from python.org.

[Feature limits and automated coverage](guide.en.md#windows)

## Lead sheets

### Open the desk and choose an account
On a Mac, unzip the download and double-click `Workbench.command` for real records. `Demo.command` uses synthetic data. If macOS cannot verify the developer or check the file for harmful software, cancel and verify the download and script. Only if trusted, open System Settings → Privacy & Security and use Open Anyway for that specific blocked file. Keep system protection on. If needed, install Python 3.9 or later with SQLite.

Enter the task (press Return for `sales`), industry, source and a non-personal permission reference. The next launch resumes the task. Return to an existing window if already running. Quit with `Ctrl+C`. To switch tasks, replace the final name in `python3 -I -S -B run.py workbench --task sales`.

Expand Switch or add account on intake or writeback. Use up to 30 lowercase letters, digits, underscores or hyphens, starting with a lowercase letter. Leave the basis blank to recall a saved one and check it before confirming the preview. Supply a basis for new accounts. If most IDs match another account, verify both file and source.

Select multiple files in a local browser. Submit, review and confirm or skip each separately. An error leaves the next file available. Check each result and reopen files that need column mapping individually. Leaving the page discards unsubmitted selections.

### Return completed call sheets
Edit only RUNE Follow-up, RUNE Follow-up note and RUNE Next contact. Use the dropdown or terms like Called, Signed or Wrong number. No answer, a busy line or a switched-off phone remains To contact. “Number does not exist” means Invalid. Check the suggested outcome. Keep contact details out of notes and statuses. Checks include handles followed by platform names, phone numbers written in Chinese numerals and disguised email addresses. Blank notes or dates clear existing values. Keep the hidden verification column and all original fields. Save as XLSX.

Keep using the same file. Keep the hidden RUNE marker and both IDs. Sort whole rows only. Ordinary column edits, extra cells on the right and phone corrections can trigger a warning but never update customer data. With no original ID, preserve the original contact and creation time for matching. Keep just one current call sheet per workbook. Regenerate older sheets or missing markers. Save CSV as XLSX.

Select the account and Import outcomes. Compare statuses, notes and dates. Valid cells apply independently. An invalid cell keeps its current desk value. Enter a full date such as 2026.12.28, 2026年12月28日 or 20261228. A time is ignored. Replace Tomorrow, Next Monday or December 28 with a full date.

Choose once per unfamiliar phrase or leave it unchanged. Potential contact details show only row numbers. In the CLI, use the group number in `unknown_groups` and add `--set-group 1 contacted` at confirmation. Repeat per group. Choices are `waiting`, `contacted`, `interested`, `won`, `invalid_lead`. Choices apply this time only.

Duplicate rows, identity mismatches, unapproved and withdrawn leads cannot update outcomes. Missing rows are reported by original position without deleting leads. Edits on the desk or another copy default to the current desk values. Check a conflict to use the sheet values. Preview again after concurrent changes.

Confirmation also checks original messages, notes and tags. Even on unchecked conflicts, clear refusals exclude the lead and block the same customer. Possible refusals hold the number for human review. Unverified rows with refusal signals are listed separately. Check and resolve those manually before any contact.

Preview in the terminal. After review replace `PLAN_ID` with the actual value. Add `--accept-rows 2 5` only to choose the sheet values for those conflict rows.

<!-- example: returnPreview -->
```sh
python3 -I -S -B run.py --user-state return-calls sales ~/calls.xlsx --source ads
```
<!-- example: returnConfirm -->
```sh
python3 -I -S -B run.py --user-state return-calls sales ~/calls.xlsx --source ads --apply PLAN_ID
```

### Due today or earlier
The oldest local date comes first. Choose tomorrow, in 3 days or next Monday. Won, invalid and rejected leads stop appearing until eligible again. The date is retained. No background jobs or notifications. Check the current version before using the example with version 0.

<!-- example: dueList -->
```sh
python3 -I -S -B run.py --user-state follow sales contacted 1 --expected 0 --next-contact 2027-01-04
python3 -I -S -B run.py --user-state list sales --due
```

### Import and check

Run `python3 -I -S -B run.py leads sales` yourself. It shares plugin storage and enables local import, review, follow-up and export for this desk only. Open the printed URL if needed.

Noninteractive synthetic example only — `python3 -I -S -B run.py leads sales --business geo --basis synthetic --source ads`. Existing tasks need no industry. Enter real permission references privately in the terminal.

The default source is `ads`. Keep a distinct stable name per ad account to prevent ID collisions, false duplicates or mistaken withdrawals. Import up to 5000 ad rows.

Check changes by source and ID. Updates are checked by default in the desk. Add `--confirm-updates` when applying in the CLI.

Refusals block linked customers across ad accounts. Only a person may reverse rejection based on staff notes. Download shorter date ranges when over the limit.

Process refusals and withdrawals first. Strict forms, tickets and ordinary imports still have a 500-row limit. Choose Other industry or pass `--business other` to try terms locally.

For CSV quoting errors, `line` identifies the start of the record. Mixed pages require both review selections. Back up before previewing `rescore TASK --add-topic WORD` or `--remove-topic WORD` on an existing task.

After confirmation append `--apply PLAN_ID`. Messages, notes and tags are checked. Use `list sales --possible-refusal` and verify flagged wording in the desk before contact.

Only a person can confirm or correct it. The decision holds for the same wording. Unconfirmed possible refusals are omitted from call sheets by default.

Approval in details confirms no refusal. Bulk approval leaves warnings open.

**Drop the file.** Try the synthetic [ad-leads.xlsx](../examples/ad-leads.xlsx). Your own ad form contributes 50 topic points. Intent, buying and promotional signals determine order.

Blank messages remain and exclusions go to unmatched. Choose `--keywords` for external sheets. Whether someone spoke, left details or was auto-detected never grants permission.

Select the worksheet with `--sheet NAME`. Hidden rows count. Limits are 256 ZIP entries, 32 MiB expanded and 240,000 cells.

Only cached formula results are read. Re-export long IDs as text at source. Reformatting cannot restore digits.

**Check columns.** Change the mapping and drop the file again. Source notes, creative titles and campaign names are retained, including a separate `campaign`. Staff notes and tags are labelled `staff_note`.

The supplied [third-party overview](https://www.xiao-ad.com/zx/1583.html) informed the Xiaohongshu headers. The official format is unverified. Names such as 客资编号, 推广计划 and 转化时间 for Ocean Engine, Tencent Ads and Baidu are guesses.

Without an ID, the first available platform ID, phone or WeChat ID and creation time produce a keyed pseudonym. If identity or creation time is missing and no ID can be generated, preview and receipt list skipped counts, positions and reasons. All incomplete, unidentifiable refusals or withdrawals, or precision risks stop the batch.

Keep identity fields, time and source stable. Changed values produce different IDs. Keep headers, sheet names, campaigns and free text free of personal data.

### Review and write back

**Create call sheet.** Open it from the queue and select today’s file. Check the suggested path. Name collisions get a suffix and existing files are never overwritten.

After approval in the exercise you can run `python3 -I -S -B run.py --state "${LEAD_DIR:?}" writeback leads examples/leads.csv --source ads --output ~/calls.xlsx`. Approved only by default. Choose either `--all` to add pending and unmatched or `--waiting-only` for approvals still waiting for contact.

New columns use the desk language or CLI `--lang zh|en|ko` (default Simplified Chinese). Duplicate headers get suffixes.

Match by source and ID. Check changed tags and notes for refusals first. Check phone, WeChat or identity changes separately.

Legacy records without separate digests are marked as unverifiable. Counts and original positions under `changed`, `contact_changed` and `unverified` describe rows written. Check `missing_approved` for approvals absent from this file and download a wider date range.

Unknown permission, refusals, withdrawals, rejections, expired or erased records, wrong sources, missing matches and duplicates are skipped. Both duplicate xs001 rows are skipped. Empty results create no file.

Only the selected header and eligible rows are copied in order as text, without formulas, styles or other worksheets. Approval grants no contact permission. Protect the copy with phones and delete after use.

### Recurring sheets and refusals

**Daily imports.** Each source and ID is added once. Check redacted changes in message, context, campaign, creative, notes and tags. Contact changes show row numbers only.

Blank values preserve old data and missing columns do nothing. Skipping changes still adds new rows and handles refusals. Confirmed changes rescore with the task rules and requeue undecided leads.

Review decisions, follow-up and notes remain. Use `list sales --updated` or Updated after review and check for assessments predating changes. For generated IDs, minute and second precision can match.

When several leads share the minute and seconds are missing, export the indicated rows with seconds or IDs.

**Before calling.** A whole refusal or withdrawal tag requires hold confirmation. Common explicit refusals in free text can be missed or misread. Confirmation rejects these leads with `staff_refusal` in history.

Writeback checks the fresh file independently. Matching mobile, WeChat or platform IDs link leads. Landlines and 400 numbers produce hints only.

List and detail show up to 30 linked IDs with status. The new same-customer column points to copy rows. Waiting only omits customers followed up elsewhere.

For multiple legacy versions, only a unique human decision wins. Resolve conflicting decisions first.

Automatic exclusion requires a clear request to stop contact or remove the person from a list or system. Ambiguous deletion, cancellation or complaint language and mixed requests for quotes or other channels prompt a check of the original message or notes. In details, confirm refusal to exclude or confirm no refusal to keep the review.

Reversing an exclusion clears the block for that exact lead, field and wording. Changed wording is checked again. Permission holds remain.

Only account-shaped WeChat IDs, mobile numbers or QQ numbers are used in the WeChat column. Platform IDs are checked for account syntax. Reimport original sheets to clear historical matches based on instructions such as “same as mobile”.

Old generated IDs are checked too. Conflicting identities stop the batch with row numbers.

**Check the call sheet.** The desk shows the task’s outstanding count before generation. Writeback checks the file again and registers new warnings even without reimport. Read the reported rows in the latest original as saved text may be older.

Page approval leaves warnings open. Other leads for the customer remain eligible and the check column identifies the flagged lead. Platform names such as wechat and weixin no longer link accounts.

Reimport the original to clean up old links.

Run `show sales 1` to get `note_version`. Check the original and replace `VERSION` with that value in `note-decision sales 1 allow --expected VERSION` for no refusal or `note-decision sales 1 stop --expected VERSION` for a refusal. Check again if stale.

Only a local operator may add `--include-possible-refusals` to `writeback` to include these rows with warnings. This does not confirm the warnings or bypass explicit refusals or holds. Using `--all` alone still omits them.

### Source summary

**Source summary.** Keep one source per account. Use the platform offset, typically +08:00 for Chinese platforms. Lists show minutes and abbreviated IDs.

Copy the full ID and check the offset in details. Check IDs before page review and undo if needed. Copy results show the saved path.

Import and review new rows first.

Open Source summary or run `summary sales` in the same store. Campaigns are grouped within accounts. Add `--group-by source` for account totals.

`--format csv --output report.csv` writes a new file in a private directory. `--since 2026-01-01T00:00:00+08:00 --until 2027-01-01T00:00:00+08:00` includes the start and excludes the end by creation time, falling back to intake time. Includes visible forms and excludes tickets and ordinary imports.

Missing campaigns appear as Unrecorded. `own_ad` counts own ads. Follow-ups are current states of approved leads.

Approval divides approvals by approvals plus rejections. With no reviews the desk shows “Not reviewed yet”, JSON uses null and CSV leaves the cell empty. Wins divide by all leads.

Each denominator under 30 triggers its own warning. Desk dates use the local time zone and include both endpoints. The last 7 or 30 days include today.

All clears dates. Check the first 96 characters of each message before confirming a page. Staff notes are labelled when the message is missing.

Larger counts alone cannot establish causality or return on spend.

### Terminal exercise

Synthetic data only. **No real platform export has been verified.** Start in a terminal at the source root. This exercise creates a task that keeps unmatched items.

Use only files you may process locally.

**Older stores.** After backup, preview unmatched records with `adopt-ads TASK --source ads`, then add `--apply PLAN_ID` to confirm. Mixed strict-form sources cannot be distinguished and are refused. Manually check originals and confirm reimport to bind older records for the first time.

0b32b21 can read and export summaries but ignores the flags, key and writeback. Use the new version for scoring and snapshots.

<!-- example: leadPreview -->
```sh
LEAD_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${LEAD_DIR:?}" create leads geo
python3 -I -S -B run.py --state "${LEAD_DIR:?}" intake leads examples/leads.csv --lead-sheet --source ads --basis synthetic
```

Preview `examples/leads.csv` for 5 rows, a trailing blank, 4 pending, 1 duplicate and 0 filtered. Row 5 has no message. Names, phones and WeChat columns are discarded. Check redaction on row 1 and missing offsets on rows 1–3. Copy the 64 characters of `plan_id`. Run the next line, paste it, then run the other three lines.

<!-- example: leadConfirm -->
```sh
read -r LEAD_PLAN
python3 -I -S -B run.py --state "${LEAD_DIR:?}" intake leads examples/leads.csv --lead-sheet --source ads --basis synthetic --apply "${LEAD_PLAN:?}" --confirm-batch
python3 -I -S -B run.py --state "${LEAD_DIR:?}" intake leads examples/leads.csv --lead-sheet --source ads --basis synthetic
python3 -I -S -B run.py --state "${LEAD_DIR:?}" intake-log leads
```

Expect 4 additions, then 0 new and 5 duplicates. Even with `--discard-unmatched`, ordinary inquiries from your own ads enter review.

- Only `--lead-sheet` detects XLSX/CSV/TSV automatically. Limit 12 MiB, 5000 rows, 128 columns. Use UTF-8, GB18030 or UTF-16 with BOM. For ambiguous encodings, or HTML, save as CSV UTF-8 with BOM. Split larger batches with headers and process withdrawals first. For local times supply the actual offset such as `--utc-offset=+09:00`. Preview again after changing the file, mapping or offset.
- Auto-detected fields are `source_id`, `text`, `context`, `region`, `language`, `published`, `permission`. For missing or competing headers, use the reported names in a UTF-8 file such as `{"text":"咨询原文"}` and pass it with `--mapping`. Rename identical headers first. Keep displayed headers free of personal data. Identity and contact columns cannot be mapped. Check dropped columns for custom permission fields.
- Only the operator adds `--confirm-batch` when saving without a permission column. Otherwise each row controls permission through `allowed`, `unknown` (including blank), `declined` or `withdrawn`. To withdraw, reuse task, source and original ID, keep an empty message column, preview and use `--confirm-holds`. Holds cover all versions. IDs must match `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`. Phone-like IDs are rejected. `XS001` and `xs001` differ. Snapshot `9f8844c` can read, review and export uppercase IDs but cannot withdraw them through strict intake. Use the new lead sheet.
- Recognized phones, labelled WeChat and QQ handles, emails and common links become `[contact removed]` in messages and context. Deduplication uses the resulting text and context. Check original rows manually for missed variants and mistaken numeric matches. Strict flows add only `possible_contact_rows` warnings for detected social handles. The `assess` tool rejects such handles in reasons.

- If the desk cannot identify an ID or message, or finds several matches, choose columns from the menus and reselect the file to preview. Identity and contact fields are excluded. JSON is under Advanced. When no headers match, check the encoding first. Korean Windows CP949 text may appear garbled. Save the original as CSV UTF-8 with BOM.
- Recognized consent fields such as 是否同意联系 apply per row. Y/N, true/false, 已同意, 已授权, 未同意, 未授权 and 不允许 are also recognized. Blanks are skipped. Unrecognized values stop the batch. Resolve every possible permission column before saving. Use the desk choices or map the permission field in the CLI. Only for unrelated columns, repeat `--not-permission "授权日期"` as needed. Exclusions appear in the preview and import log. Preview again after changes. The sole recognized permission field cannot be excluded.
- Reverse questions such as 是否退订, Do not contact and 수신거부 stop the whole batch. Yes indicates refusal. No and blank do not establish consent. In a copy of the original, first exclude people who refused or opted out, then remove these columns and export again. Mapping, exclusions and batch confirmation cannot bypass the check. A withdrawal in a normal status column still takes effect per row.
- 是否愿意被联系 and 可否回访 use per-row answers. 愿意 and 可以 grant permission. 不愿意 and 不可以 mean refusal. If a cell in a column about to be dropped equals an explicit refusal such as 不愿意, refused or 거부, confirm the column’s purpose. Longer sentences do not trigger this check. For unrelated headers with only yes/no, true/false or similar nonblank answers, check `boolean_columns` for possible consent fields before continuing.
- Blank records do not count toward 5000. CLI `row` values start at 1 after the header and include gaps for blanks. Unnamed columns must be empty. Refusals and withdrawals still apply. Full dates with hours and minutes may use Chinese date labels. Seconds can be omitted or single-digit. Date-only, time-only and invalid values are omitted and their rows listed. The desk and writeback use worksheet positions, also available as `sheet_row` on CLI intake. Check the prefilled local UTC offset against the export. Clear it to omit unzoned local times. This setting does not change IDs.
- Matching strips surrounding spaces, tabs, a leading apostrophe and wrappers like `="7312345678"`. Case and leading zeros survive. For scientific notation, set the original ID column to text and export again. Digit-only IDs are blocked only for common Chinese and Korean mobile patterns. Phone-like numbers with separators remain blocked.
- The importer tries to preserve budget and date ranges and labelled project, contract, SKU and model numbers. WeChat, QQ, KakaoTalk, Telegram, LINE, Douyin and Xiaohongshu detection uses clues such as 微信号是, ID, a colon or @. Unmarked letter-only handles, split numbers, 薇❤, 企鹅号 and standalone TG or V may escape detection. Check for misses and false positives.

<a name="desk"></a>

## Try the browser desk

Run from the development source root. This demo only accepts two bundled synthetic files and listens on loopback.

<!-- example: intakeDemo -->
```sh
python3 -I -S -B run.py intake-demo
```

1. Open the full local address from the terminal, including the random port and trailing `/intake`. Under **Inquiry export**, select **Preview batch**. Expect 13 input rows, 4 to add, 1 duplicate and 8 filtered. The review queue is still empty.
2. The confirmation panel shows a refusal on row 7 for `r1`. This adds one hold and hides zero records. Check the scope, tick the box and click **Confirm and save**. You can also cancel the preview and start again.
3. Open **Review queue** and filter by region `CA`. Inspect the text, context and 80 points for `g2`. Return, select record 2, change pending to approved and click **Review selected**. Open **Export approved** from the approved list. Expect one item. Downloading is optional.
4. Go back to the list, open **Form intake** and preview **Withdrawal list**. Inspect `g2` and `l1`. One approved record should be hidden. After confirmation the queue has 3 records with 0 approved. Previewing the original file again should add none.

![Checking additions, duplicates and updates on synthetic ads](media/intake-en.png)

Stop with `Ctrl+C` to discard the in-memory task. Downloads and pages already displayed remain. For logistics use `python3 -I -S -B run.py intake-demo logistics`. The first batch adds 3 records, with 1 duplicate and 9 filtered.

<a name="file"></a>

## Choose a local file or paste a table

This creates a separate practice store. Supply both `--intake-source` and `--intake-basis` to enable preview, save and confirmed holds. Omit `--allow-review` or `--allow-export` to disable review or cross-page downloads independently. With intake off, `desk` rejects uploads.

<!-- example: intakeDesk -->
```sh
DESK_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${DESK_DIR:?}" create sales geo --discard-unmatched
python3 -I -S -B run.py --state "${DESK_DIR:?}" desk sales --intake-source web --intake-basis synthetic --allow-review --allow-export
```

Choose `examples/inquiries.csv` and CSV, or select TSV and paste the two lines below. Use just one input. Confirm permitted use and preview. The pasted example adds one 100-point record. For custom headers, expand the mapping section and paste the JSON contents of the mapping file.

<pre>submission_ref	permission	service_request	region
demo_1	allowed	GEO quote	SG</pre>

The server holds one pending preview. A new preview, confirmation, cancellation, a five-minute timeout or changes to the same task and source invalidate it. A language switch can redisplay a valid preview. Expand the impact list when more than two references will be held. After `plan_changed`, preview again. If you missed the receipt, check the log before retrying.

Stop with `Ctrl+C`. This store persists. Run these checks in the same terminal to inspect batches and the queue. To restart, run only the last command from the previous block.

<!-- example: intakeDeskLog -->
```sh
python3 -I -S -B run.py --state "${DESK_DIR:?}" intake-log sales
python3 -I -S -B run.py --state "${DESK_DIR:?}" list sales
```

## Try a clean task

In a trusted source directory, run these commands in the same Bash or zsh session. `FORM_DIR` is a new private practice directory. This exercise reads [invented inquiries](../examples/inquiries.csv) from the repository. Preview is the default.

<!-- example: intakeStart -->
```sh
FORM_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${FORM_DIR:?}" create sales geo --discard-unmatched
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries.csv --source web --basis synthetic
```

Expect 4 new, 1 duplicate and 8 filtered out of 13. `new_holds` is 1 for declined reference `r1`. `would_hide` is 0. Inspect outcomes and scores in `rows`. The next snippet repeats the preview with the same arguments to extract `plan_id`. Use this shortcut only for the fixed synthetic exercise. With your own material, inspect the preview and pass that exact identifier to `--apply` manually.

Check `new_hold` in `rows`. Each new hold appears once with its input row, affected revisions and approved count. The CLI identifies data rows by number, excluding the header.

<!-- example: intakeApply -->
```sh
PLAN="$(python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries.csv --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; print(json.load(sys.stdin)["plan_id"])')"
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries.csv --source web --basis synthetic --apply "${PLAN:?}" --confirm-holds
python3 -I -S -B run.py --state "${FORM_DIR:?}" list sales --region CA
python3 -I -S -B run.py --state "${FORM_DIR:?}" review sales approved 2
python3 -I -S -B run.py --state "${FORM_DIR:?}" export sales
```

`CA` matches only record 2, `g2`. Intent adds 50 and the business context adds 30. The first export includes this one item. A fresh preview of the original file finds 0 new and 5 duplicates. Old previews cannot be reused. Preview the [withdrawal fixture](../examples/withdrawals.csv) next.

<!-- example: intakeWithdraw -->
```sh
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/withdrawals.csv --source web --basis synthetic
```

`new_holds` is 2. Both `would_hide` and `approved_to_hide` are 1. Confirmation hides `g2` from this source. `l1` did not match GEO, but future entries under this reference are also held in this task.

<!-- example: intakeConfirm -->
```sh
STOP_PLAN="$(python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/withdrawals.csv --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; print(json.load(sys.stdin)["plan_id"])')"
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/withdrawals.csv --source web --basis synthetic --apply "${STOP_PLAN:?}" --confirm-holds
python3 -I -S -B run.py --state "${FORM_DIR:?}" export sales
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake-log sales
```

The export now has 0 items, the queue has 3 and the log has 2 batches. `intake-log` lists time, source, counts, format and hashes for the latest 100 batches. It omits excerpts, filenames and permission notes. Hashes can be linked and the log has no tamper protection.

## File and field contract

Use UTF-8 with up to 1 MiB and 500 records. Supply CSV, tab-separated TSV, a JSON object or an array of objects. Values must be strings. No nested fields, evaluation of formulas, attachments or URL retrieval. When an extension is missing, use `--format csv`, `--format tsv` or `--format json`. Use `-` and specify the format for stdin.

Forms and tickets cannot skip invalid rows. For parseable batches, correct all reported rows and preview again. Customers may discuss logins or verification codes and use list or formula prefixes. Long numbers in references and URLs are exempt from phone checks. Body and context retain checks with exceptions for explicit product codes such as HS and HTS up to ten digits. Remove personal information first. Forms, tickets and selections still reject suspected phones and unlabelled long numbers. Valid year-month-day dates, date ranges, dates with times and short ranges with units such as 1200-1500 kg are allowed.

| Field | Default column | Required |
| --- | --- | --- |
| `source_id` | `submission_ref` | ✓ |
| `permission` | `permission` | ✓ |
| `text` | `service_request` | `allowed` |
| `context` · `region` · `language` · `published` · `url` | Same as field | — |

`--source` is a local form name matching `[a-z][a-z0-9_-]{0,29}`. The example `web` appears as `rune_form_web`. This local label does not establish platform access. Use a non-personal `submission_ref` matching `[a-z0-9][a-z0-9_-]{0,63}`. Never use account or contact identifiers. `published` needs a time zone. `url` is clean HTTPS text without a query or fragment.

Only `allowed` can reach scoring. Blank and `unknown` skip every row sharing the same reference in this batch. `declined` and `withdrawn` take precedence and block future imports of that reference. Every new hold requires `--confirm-holds`. Changes to the basis, input, rules, affected review history or a batch from the same source cause `plan_changed`. Preview again.

For custom headers, [map](../examples/inquiry-map.json) each internal field to the exact [source column](../examples/inquiries-zh.csv). Missing required fields, extra or duplicate columns and invalid values fail the whole batch. There is no guessing. Expect one new item scoring 80.

<!-- example: intakeMap -->
```sh
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries-zh.csv --source store --basis synthetic --mapping examples/inquiry-map.json
```

## Withdrawal scope

After confirmation, all form versions under the same database, task, source name and reference disappear from current lists, detail views, review, MCP and future exports. There is no restore action. SQLite retains evidence and history. Other tasks, sources, old backups, prior downloads and responses already returned are unaffected. Never open upgraded databases in `0.1.0`, which does not enforce these holds. The app cannot link different channels automatically.

Extra tables are created only on confirmation. Generic `import` does not interpret permission columns. The `rune_form_` prefix is reserved for this flow. Stop on sensitive data, unclear purpose, live permission or deletion requirements. Read the [security policy](../SECURITY.md#en).

**Upgrade conflicts**　An untracked legacy record using the same platform name in this task causes `source_conflict` at preview or apply. Stop and review the old records and exports. Those records have not been withdrawn. RUNE does not infer permissions or modify legacy review states. Use a fresh private store for practice.
