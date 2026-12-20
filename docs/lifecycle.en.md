[简体中文](lifecycle.md) · **English** · [한국어](lifecycle.ko.md)　·　[Home](../README.en.md)

# Auditing, retention and erasure

Windows pending verification. The desk and CLI default to local ACLs at `%LOCALAPPDATA%\rune`. Mode bits apply to macOS/Linux only. Launching the default browser may expose the temporary URL in its arguments or history. Use a trusted personal machine. Close all sessions and verify the path before deleting only your own data directory.

`Workbench.command` records the last task and source in `desk_settings`. The desk remembers the permission basis by task and source in `ad_sources`. Use non-personal labels only. Settings live in the private local database `local.sqlite` with mode `0600`. A `snapshot` includes settings, dates, outcomes and the verification key. It excludes `.desk.lock` and call sheets. Protect backups. Task deletion removes its settings. Removing an individual lead retains the account basis.

`call_versions` stores the last writing copy and version for each outcome and is erased with it. Databases from `ddf02b9` open directly. Regenerate older sheets.

`follow_dates` is erased with its follow-up. Withdrawal and expiry hide records until purge or task deletion removes them. Empty dates omit `next_contact`. Copies add a follow-up note, next contact and a hidden `RUNE v2` verification column. `31a4932` can read the database and ignores dates and settings. Its older copies cannot be returned. Avoid writing with the old version. Delete separate copies yourself.

Start with the bundled synthetic inputs on a trusted single-user machine. Withdrawal restricts further access immediately. Expiry hides records at query time. Deletion requires a separate confirmation. The examples stop at previews and never delete data. Check that `local_lifecycle.schema` is `rune.lifecycle.v1`. Never reopen this database with an older build missing that marker.

<!-- example: lifeSetup -->
```sh
python3 -I -S -B run.py sources
python3 -I -S -B tests/lifecycle.py
```

## Preview in a fresh directory

Run these commands from the source root in one terminal. Put `--operator` before the subcommand. Use a local code without names, contact details or keys. Assign distinct codes to reviewers or automated processes.

<!-- example: lifePreview -->
```sh
umask 077
LIFE_DIR="$(mktemp -d)"
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a create trial geo
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a import trial examples/demo.json --basis synthetic
python3 -I -S -B run.py --state "${LIFE_DIR:?}" audit trial --after 0 --limit 100
python3 -I -S -B run.py --state "${LIFE_DIR:?}" retention trial
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a retention trial --days 30
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a purge trial --id 1
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a purge trial --withdrawn
```

Expect 5 new items, an audit event for task creation and 5 for insertions. Initially `days` is null. The proposed 30-day policy should show 0 expired items. The single item preview should report 1 for `would_erase` and the withdrawal preview should report 0. This exercise leaves a separate directory. Keep it out of Git.

## What gets logged

- `audit` pages by increasing event ID. Pass the last ID to `--after` for the next page. Maximum 500 events per call. Events cover task creation, new records, form and ticket batches, holds, revisions, reviews, selections, browser handoffs, policy changes and erasures. Only time, channel, operator code, action, relevant states or counts, IDs and selected digests are logged. No copies of text, permission statements or review notes. Reads and downloads are not individually tracked.
- `assess` creates its table on first write. Audit events record category changes without reasons. New evidence versions start unassessed. Hidden, withdrawn or expired suggestions cannot be read or changed. Purging removes the reason with the record. Snapshots retain independent copies.
- Codes are self-declared. They provide neither authentication nor tamper resistance. Without one each connection gets a temporary `session-` code, which cannot identify a person across runs. Older actions have no retroactive attribution. Set a code when starting the desk or MCP if attribution matters. The process shares one code. Web pages, files and tool arguments cannot override it. The desk and MCP expose no audit query, policy changes or erasure.

## Before confirming

1. Check the current period with `retention`. It starts unset. `--days` accepts 1 to 3650 periods of 24 hours from each record's UTC ingestion time, independent of publication time. Once active, the period can only stay the same or get shorter. Inspect `expired` and `approved_expired`. To activate a reviewed policy, append `--apply PLAN_ID` to the same policy preview command, replacing the placeholder with the returned `plan_id`. Expired items disappear from lists, details, counts, reviews and subsequent exports. There is no background deletion job. Use a trusted system clock.
2. Choose one scope for `purge`. For ordinary imports `--id` selects one record. For forms or tickets it selects every version in the same task, kind, source and reference and permanently blocks that reference. `--withdrawn` targets declined or withdrawn records. `--expired` requires an active policy. Both sweep at most 500 rows at once. Preview the next batch if `more` is true. Targeting an ID never splits a group. `ids_truncated` means only the first 500 IDs are displayed.
3. Verify the database, task, scope, IDs, total and `approved` count. Only after obtaining permission to delete, append `--apply PLAN_ID --confirm-erase` to the original purge preview command. Use the same operator code. Stop and review a fresh preview on `plan_changed`. Do not retry automatically. The success field `erased` counts actual deletions. Check the audit and query again. This guide leaves confirmation to the operator.

## Erasure boundaries

The active SQLite store loses the record, evidence, identity fields, basis, association keys and review notes. Replay fingerprints, IDs, suppression digests, ticket revision watermarks, audit events and counts remain private metadata. For ordinary imports only an identical deduplication fingerprint is blocked. Changed content, other sources or other tasks may enter again. A later permitted revision can follow an expired ticket.

This operation does not clear source files, other databases, snapshots, previous downloads, open pages, host caches, URLs in browser grants, task settings or content already sent to a model. SQLite `secure_delete` cannot guarantee physical erasure on disks, logs or backups. Check those copies and permissions separately. See [security boundaries](../SECURITY.md#en) and [ticket revisions](support.en.md).

## Delete a whole task

Close other sessions. Only an operator may preview `--operator owner delete-task sales` in the original store. Check counts and repeat with `--apply PLAN_ID --confirm-erase`. Refusals, withdrawals and erasures lose their re-import protection. A separate `--confirm-holds` is required when present. Alternatively launch `leads sales --allow-delete` or `desk sales --allow-delete` and use the preview and confirmations below the list. Restart without this option to disable it. Agents have no deletion permission.

Task evidence, notes, reviews, audit and holds are permanently removed. Only counts remain in deletion receipts. Other tasks, shared keys, backups and exports remain. Reusing a name makes old sessions return `task_changed_reconnect`. Preview again if data changes. For `deleted_close_readers_checkpoint_required` deletion has committed. Close all connections to finish WAL cleanup. Avoid older writers.
