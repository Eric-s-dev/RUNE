[简体中文](intake.md) · **English** · [한국어](intake.ko.md)　·　[README](../README.en.md)

# Permitted form exports and withdrawals

Turn a minimal export from your own form or incoming inquiry into a review queue. Verify the purpose and remove personal information, authentication data and extra columns before use. Use only permitted non-personal material. Permission flags are operator assertions. RUNE cannot verify entitlement. Approval never contacts anyone.

## Try a clean task

In a trusted source directory, run these commands in the same Bash or zsh session. `FORM_DIR` is a new private practice directory. This exercise reads [invented inquiries](../examples/inquiries.csv) from the repository. Preview is the default.

<!-- example: intakeStart -->
```sh
FORM_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${FORM_DIR:?}" create sales geo
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries.csv --source web --basis synthetic
```

Expect 4 new, 1 duplicate and 8 filtered out of 13. `new_holds` is 1 for declined reference `r1`. `would_hide` is 0. Inspect outcomes and scores in `rows`. The next snippet repeats the preview with the same arguments to extract `plan_id`. Use this shortcut only for the fixed synthetic exercise. With your own material, inspect the preview and pass that exact identifier to `--apply` manually.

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
