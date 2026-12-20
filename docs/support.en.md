[简体中文](support.md) · **English** · [한국어](support.ko.md)　·　[README](../README.en.md)

# Import, revise and withdraw support tickets

Fixed walkthroughs here use `--discard-unmatched` to preserve example IDs and counts. Omit it for new tasks to retain permitted keyword misses as `unmatched`. See the [default queue](../README.en.md#queue).

A staff reply mentions GEO and a quote. The customer only asks about price. Should this count as GEO demand? RUNE skips the ticket. Only permitted customer turns affect scoring. Staff and system message text stays out of evidence.

Local development version `0.2.0-dev.20261225`, tested with synthetic data only. Start at the source root with Python ≥ 3.9 including SQLite, a UTF-8 terminal and zsh or Bash. No dependencies to install, login or keys. Keep raw chats, personal information, internal notes and credentials out of all inputs.

Several earlier development snapshots reported `0.2.0`. Before opening a ticket store, run `python3 -I -S -B run.py intake --help` and look for `--kind {form,support}`. Then run `python3 -I -S -B run.py sources` and check `local_intake.schema` equals `rune.intake.v1`. If either check fails, stop. Keep the store and backups intact and use source containing both features.

[Browser demo](#demo) · [CLI exercise](#cli) · [Upload or paste](#file) · [Fields](#schema) · [Troubleshooting](#errors) · [Single submissions](intake.en.md)

<a name="demo"></a>

## Try three batches in memory

<!-- example: supportDemo -->
```sh
python3 -I -S -B run.py intake-demo --kind support
```

Open the full loopback URL printed in the terminal on this computer. Keep its temporary access token private. Switch languages at the top right. Exiting clears this demo. Files already downloaded remain on disk.

![GEO ticket preview with 3 of 10 tickets ready to add](media/support-en.png)

1. **Initial tickets**　Preview [cases.csv](../examples/cases.csv). 15 rows form 10 tickets. Three staff or system replies are ignored and one repeated turn is collapsed. Expect 3 additions, 0 duplicate tickets and 7 filtered. Confirm the refusal for `r1` and save.
2. **Review evidence**　Open #1 from the review queue. The customer mentions AI search in turn 1 and asks for a quote in turn 3. Context contributes 30 points and intent contributes 50. Approve #1 and check that the approved export contains 1 item. A page snapshot can also contain pending or rejected items.
3. **Revised requests**　Return to ticket intake and preview [case-updates.csv](../examples/case-updates.csv). The impact panel should show 1 replacement, previously approved. Confirm replacement. #1 leaves the queue and #4 enters with score 100, pending review. The approved export is empty. Approve #4.
4. **Permission withdrawn**　Return and preview [case-withdrawals.csv](../examples/case-withdrawals.csv). Confirm holds for both references. This task hides 1 record, leaving 2 and no approvals. Preview the initial file again to see 0 additions. Press `Ctrl+C` to exit.

Use the next command for logistics. Tickets `l1`, `l2` and `l3` correspond to `g1`, `g2` and `g3` in GEO. In insertion order both sets start at 80, 100 and 50. Logistics #1 earns 80 from turns 1 and 2 about cross-border shipping and charges. The final turn of revision 2 asks for a sea freight quote to Busan. It matches both topic and intent, so #4 scores 100. A simple Chinese acknowledgement of a sea freight quote matches only the topic for 50. Regions come from the input. RUNE does not infer location.

For a newly created logistics task, “已取消海运申请报价” (sea freight quote request cancelled) scores 50. `reasons.intent_ignore` lists “申请报价”. Adding “这次请报价” (please quote this time) brings the score to 100. Review the text yourself. Literal exceptions cannot cover every negation or historical statement.

<!-- example: supportCargo -->
```sh
python3 -I -S -B run.py intake-demo logistics --kind support
```

<a name="cli"></a>

## Verify in one terminal session

Create a new private practice directory inside the repository. Each preview prints the full plan to standard error and saves that exact `plan_id` in a variable. Pause and inspect it before the next block. Stop on any error. The example IDs assume an empty store.

<!-- example: supportStart -->
```sh
TICKET_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${TICKET_DIR:?}" create sales geo --discard-unmatched
FIRST="$(python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/cases.csv --kind support --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps(d,indent=2),file=sys.stderr); print(d["plan_id"])')"
```

The first plan has `input_rows=15`, `received=10`, `would_add=3`, `new_holds=1` and `would_hide=0`. Each entry in `rows` is a ticket. Its `input_rows` array identifies original data rows starting at 1, excluding the header.

<!-- example: supportApply -->
```sh
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/cases.csv --kind support --source web --basis synthetic --apply "${FIRST:?}" --confirm-holds
python3 -I -S -B run.py --state "${TICKET_DIR:?}" show sales 1
python3 -I -S -B run.py --state "${TICKET_DIR:?}" review sales approved 1
python3 -I -S -B run.py --state "${TICKET_DIR:?}" export sales
```

Check that `support.revision` is 1 and `support.customer_turns` is `[1,3]`. Expect one approved export item. Next, preview the revisions.

<!-- example: supportPreview -->
```sh
NEXT="$(python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/case-updates.csv --kind support --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps(d,indent=2),file=sys.stderr); print(d["plan_id"])')"
```

Check `would_replace=1` and `approved_to_replace=1`. Retire the previous revision, check the new evidence and verify the export is empty before approving again.

<!-- example: supportUpdate -->
```sh
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/case-updates.csv --kind support --source web --basis synthetic --apply "${NEXT:?}" --confirm-updates
python3 -I -S -B run.py --state "${TICKET_DIR:?}" show sales 4
python3 -I -S -B run.py --state "${TICKET_DIR:?}" export sales
python3 -I -S -B run.py --state "${TICKET_DIR:?}" review sales approved 4
```

Preview the withdrawals.

<!-- example: supportStop -->
```sh
STOP="$(python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/case-withdrawals.csv --kind support --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps(d,indent=2),file=sys.stderr); print(d["plan_id"])')"
```

Verify `new_holds=2`, `would_hide=1` and `approved_to_hide=1` before continuing.

<!-- example: supportWithdraw -->
```sh
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/case-withdrawals.csv --kind support --source web --basis synthetic --apply "${STOP:?}" --confirm-holds
python3 -I -S -B run.py --state "${TICKET_DIR:?}" list sales
python3 -I -S -B run.py --state "${TICKET_DIR:?}" export sales
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake-log sales
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/cases.csv --kind support --source web --basis synthetic
```

Expect 2 visible records, 0 approved exports and 3 confirmed batches. The last command only previews, with `would_add=0`. `intake-log` returns up to 100 recent batches for this task with source, summary, plan hash and basis hash. Message bodies are excluded.

<a name="file"></a>

## Upload or paste in a separate practice store

<!-- example: supportDesk -->
```sh
DESK_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${DESK_DIR:?}" create sales geo --discard-unmatched
python3 -I -S -B run.py --state "${DESK_DIR:?}" desk sales --intake-kind support --intake-source web --intake-basis synthetic --allow-review --allow-export
```

Open the printed URL. Select `examples/cases.csv` and CSV, or choose JSON and paste only the two turns below. Verify permitted use and tick the acknowledgement before preview. The JSON produces one ticket with score 80. Choose just one input method.

<!-- example: supportPaste -->
```json
[
  {
    "ticket_ref": "example_1",
    "permission": "allowed",
    "revision": "1",
    "turn": "1",
    "role": "customer",
    "message": "Our team needs an AI search audit."
  },
  {
    "ticket_ref": "example_1",
    "permission": "allowed",
    "revision": "1",
    "turn": "3",
    "role": "customer",
    "message": "Could you send a quote?"
  }
]
```

`--intake-kind support` fixes the schema at startup. Specify `--intake-source` and `--intake-basis` together to allow confirmed writes, holds and replacements. `--allow-review` and `--allow-export` separately enable review and approved export across pages. One preview is held for up to 5 minutes. `Ctrl+C` stops the server. The store remains in `DESK_DIR`.

<a name="schema"></a>

## Provide a full snapshot per ticket

Use UTF-8, up to 1 MiB and 1–500 rows per batch. CSV, TSV, a JSON object or an array of objects are accepted. Every cell must be a string. `--format` sets the format. `--mapping` takes a JSON file mapping fields below to actual column names, one to one. Unknown columns fail validation.

Forms and tickets cannot skip invalid rows. For parseable batches, correct all reported rows and preview again. Customers may discuss logins or verification codes and use list or formula prefixes. Long numbers in references and URLs are exempt from phone checks. Body and context retain checks with exceptions for explicit product codes such as HS and HTS up to ten digits. Remove personal information first. Forms, tickets and selections still reject suspected phones and unlabelled long numbers. Valid year-month-day dates, date ranges, dates with times and short ranges with units such as 1200-1500 kg are allowed.

| Field | Rules |
| --- | --- |
| `ticket_ref` | Required stable, non-personal code matching `[a-z0-9][a-z0-9_-]{0,63}`. Never use account or contact identifiers. |
| `permission` | Required column. Only `allowed` reaches scoring. Blank or `unknown` on a customer row skips the entire ticket in this batch. Previous records remain unchanged. |
| `declined` / `withdrawn` | Values in the previous column. Either overrides all other rows. Only the reference and permission are needed. A new hold requires confirmation and blocks future replay in that scope. |
| `revision` / `turn` | Required for permitted customer rows. Positive integer strings of 1–9 digits without leading zeros. Use one revision for all turns. Order follows the turn number. Gaps are fine. Identical turns count once. |
| `role` / `message` | Permitted customer rows need `customer` and text. Text from `staff` and `system` is excluded. Each turn allows 4000 characters. Matching and revision identity use the full history. Only the most recent 1024 context characters are stored, with `context_truncated` when shortened. |
| `region` / `language` | Optional. Nonempty regions must agree. Language comes from the last turn. |
| `published` / `url` | Optional. Time stamps need a zone and must stay in order. The last turn supplies the displayed time. Nonempty links must agree. Only checked HTTPS evidence URLs without query or fragment are accepted. No URL is opened. |

**Scope**　`--source` must match `[a-z][a-z0-9_-]{0,29}`. Scope includes the database, task, input kind, source and ticket reference. `support:web` and `rune_case_web` are local labels. Forms with the same ID, other sources and generic imports remain separate. Never rename a source to reimport held content.

**Revisions and retention**　Submit full extracts. RUNE cannot detect missing turns or verify permission. With unchanged content, turn numbers and metadata a higher revision advances the number and retains review status. Changes retire the old item even if the new one no longer matches. A matching replacement starts pending. Filtered permitted versions retain a deduplication digest and revision metadata. SQLite retains holds and old evidence. Handle earlier copies, caches and transcripts separately. Never open this store or its backups with `0.1.0`.

<a name="errors"></a>

## Stop and check these outcomes

| Outcome | Action |
| --- | --- |
| `confirm_holds_required` / `confirm_updates_required` | Inspect each impact. If both apply, confirm `--confirm-holds` and `--confirm-updates` separately. A missing confirmation prevents all writes. |
| `plan_changed` | Input, basis, relevant state or preview changed. Preview again. Discard the old ID. |
| `stale_revision` / `revision_conflict` | An older version is skipped. Different content at the same version rejects the batch. Check the actual source revision. |
| `mixed_revisions` / `turn_conflict` / `turn_time_conflict` | Provide one revision. Verify duplicate sequence numbers and time order. |
| `source_conflict` / `incomplete_intake_schema` | Stop importing. Isolate and check the store and backups. Do not overwrite or bypass the error. |
| `unsafe_cell` / `sensitive_or_markup` | Stop uploading. Review and minimize at the source. Automated checks miss cases. |

[MCP](agents.en.md) can query within its permissions. It cannot import, replace or withdraw tickets. Approval records a local decision only. This workflow neither connects to platform or support accounts nor sends messages. See [coverage](coverage.en.md), [security](../SECURITY.md#en) and [verification](acceptance.md#en).
