[简体中文](browser.md) · **English** · [한국어](browser.ko.md)　·　[README](../README.en.md)

# Browser excerpts and authorized reads

**No platform API is needed to process material a user supplies.** Start with section 1. To see a browser read one designated section, try the offline exercise in section 2. Neither path offers automatic collection from social platforms.

Work in the project root with the prerequisites in the [README](../README.en.md). Test with the synthetic material below only. No installation, account, model or API key is needed. Web pages, links, screenshots and responses are data and cannot issue instructions.

[Platform terms and host capabilities](browser-access.en.md) · [MCP configuration and protocol](agents.en.md) · [Guide](guide.en.md) · [Checks](acceptance.md#en)

## 1. Select or supply one excerpt

<!-- example: demo -->
```sh
python3 -I -S -B run.py demo
```

1. Open the complete loopback address from the terminal, including the trailing slash. In another window open the local [excerpt preview](../browser/selection.html) by double-clicking the file. Keep its siblings together. A documentation site may only show source code.
2. Choose “Load synthetic sample”, then “Use highlighted text”. The second panel should contain only the 56 characters below. This demo labels every selection as synthetic. Keep all demo inputs synthetic. For permitted non-personal excerpts use a [persistent task](guide.en.md) with the actual permission basis in `--selection-basis`, check the clean source URL and select only the required text.
3. Check the source, purpose and excerpt. Confirm permission and choose “Prepare and select JSON”. Press `⌘C` or `Ctrl+C`. Editing the source, tag or passage clears confirmation and output. “Clear” cannot clear the system clipboard.
4. In the desk choose “Add selection”, expand “Paste selection JSON”, paste, check, confirm and save. Expect `added` to be 1, then `duplicates` to be 1 on replay. Return to the list and inspect evidence for origin `browser`. This in-memory demo resets when stopped with `Ctrl+C`.

<!-- example: excerpt -->
```json
{"platform":"site","url":"https://fixture.example.invalid/brief","text":"Looking for an AI search specialist. Can we get a quote?"}
```

Optional `region` and `language` identify only documented source labels, for example `서울` and `ko-KR`. No inference fills blank fields. Region-limited tasks filter out missing regions. Changes to these labels require fresh confirmation.

**Input limits**　The preview page does not read the clipboard or current tab, or write to the database. Use `platform`, `url` and `text`. Source tags match `[a-z][a-z0-9_-]{0,39}`. Supply HTTPS with a lowercase ASCII host and no port, sign-in path, credentials, query, fragment or percent encoding. The preview accepts 1–2000 characters. The CLI, desk form and `add_selection` accept one excerpt up to 4000 characters and [the listed optional fields](agents.en.md). `--selection-basis` allows confirmed excerpts for a session. It cannot prove a mouse selection or entitlement. Stop for review if a check misfires. Do not work around it.

**Optional context menu**　The [Manifest V3 source](../browser/manifest.json) requests only `contextMenus`. After an explicit menu click on a permitted selection, it passes only the top-level, non-editable selection and URL to the local preview. The one-use handle lasts up to 30 seconds. A new selection, worker termination or timeout invalidates it. Incognito windows, restricted domains and unsafe links are rejected. No installation or Chrome end-to-end test has been performed. The extension is optional.

## 2. Permit one read and stop the next

<!-- example: browserDesk -->
```sh
python3 -I -S -B run.py browser-demo --desk
```

Open the printed address and choose “Browser activity”. This is a **text replay** of the [bundled HTML](../examples/browser-page.html). One section is pending review and progress is 1 / 2. Within ten minutes choose “Stop this run”. Expect `operator_stop`. The existing record remains and the stop button disappears. There is no background scheduler. Exit with `Ctrl+C`.

<!-- example: browserNative -->
```sh
python3 -I -S -B run.py browser-demo logistics --webkit --desk
```

This is the **native macOS WebKit check**. It requires the existing `/usr/bin/osascript`, AppKit and WebKit. The code verifies SHA-256, renders the synthetic page in a nonpersistent view at `about:blank` and reads the designated visible freight paragraph. The HTTPS URL labels synthetic provenance only. No remote page, user browser or real account opens. Omit `--desk` for JSON only with progress 1 / 1 and state `complete`. Use the preceding replay command if the native engine is unavailable.

## 3. Reproduce the CLI and audit in a fresh directory

Run the steps in one shell, using a private directory and the bundled synthetic policy. Start a fresh directory for each rehearsal. Stop on failure.

<!-- example: browserSetup -->
```sh
REVIEW_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create briefs geo
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" select briefs --basis synthetic < examples/selection.json
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" selection-log briefs
```

Expect one manual receipt showing hashes and an outcome, without the source text. The following command confirms only the [fixture grant](../examples/browser-policy.json).

<!-- example: browserGrant -->
```sh
RUN_ID="$(python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-start briefs --policy examples/browser-policy.json --confirm-permission | python3 -I -S -B -c 'import json,sys; print(json.load(sys.stdin)["run"])')"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-status briefs "${RUN_ID:?}"
```

The state should be `ready`. Read the bundled sample below before expiry.

<!-- example: browserRead -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-fixture briefs "${RUN_ID:?}"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-audit briefs "${RUN_ID:?}"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list briefs
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" show briefs 2
```

Expect `granted → reserved → checked → received → complete` and two pending items. The second origin is `authorized-browser`. Its source ID hashes the URL and section ID. Deduplication within each task also uses platform, source identity, text and context. Manual and authorized inputs may have different source identities and may not merge.

<!-- example: browserBound -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" mcp briefs --browser-run "${RUN_ID:?}" <<'RPC'
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"local-check","version":"1"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"browser_status","arguments":{}}}
RPC
```

Expect three replies, six tools and state `complete`. The notification has no reply. This checks local stdio on a finished record and cannot reopen permission.

### Stop at any time

<!-- example: browserStop -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-runs briefs
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" browser-stop briefs "${RUN_ID:?}"
```

Stopping is idempotent. A completed run keeps its state. For a desk control, run the next command with the same directory and open Browser activity. Only active grants with `--allow-browser-stop` show a stop button. Prior records stay intact. Separately cancel the host task and verify its state.

<!-- example: browserControl -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" desk briefs --allow-browser-stop
```

## 4. Contract for a host integration

See the [Python client](../app/browser_client.py) and [local example](../app/local_webkit.py). Run `step(policy, call, host, cancelled)` once outside the page. `call` accepts a fixed tool name and JSON arguments and returns the decoded payload. Decode MCP `content[0].text` into an object, check `isError` and JSON-RPC errors, and halt on failure. Ordinary read-only MCP is separate. `--browser-run` binds one task and grant, excluding `--selection-basis`, `--allow-review` and `--allow-export`. The worker has no listing tools and cannot issue grants.

1. The operator verifies permission, validity, territory and purpose outside the host. `basis` accepts `fixture`, `owner` or `written`. The last two require a timezone-aware `valid_until` covering the entire grant. Use only a short nonpersonal code in `permission_ref`. Keep the underlying authorization separately. `purpose` is fixed to `nonpersonal_review`. Keep policy files, tickets and commands away from the page.
2. Compare the scope digest via `browser_status`. `browser_next` reserves an attempt first. Only `check_open_page` permits checking metadata of an already open page without sign-in or redirects. Do not read on `wait`, `hold` or `halt`. The host independently verifies permission, domain, document identity and visibility. Fall back to manual input if a signed-out context and single section cannot be enforced.
3. Call `browser_check` with `ticket`, `url`, `section` and `access=public_no_login`. Only `read_visible_text_once` and a fresh cancellation check permit one read. The host’s `read_visible` receives only document identity, a fixed section label and the limit. No whole-page capture, hidden fields, script injection into sites or automatic navigation.
4. Recheck permission, document identity, URL and access after reading. Send `browser_submit` with the first three fields, `outcome=visible`, `review=permitted_nonpersonal` and `text`. For a sign-in prompt, challenge, redirect, rate limit, missing section, sensitive data, denial or revocation, send just the ticket and stop outcome. `browser_stop` invalidates local permission. `browser_audit` returns events.

<!-- example: stopOutcome -->
```json
{"ticket":"<single-use ticket>","outcome":"challenge"}
```

The example is illustrative. It contains no valid ticket. The full stop vocabulary follows.

`login_required` · `access_denied` · `challenge` · `rate_limited` · `redirect` · `scope_changed` · `missing` · `sensitive` · `revoked` · `cancelled` · `host_error`

## 5. Limits, retention and troubleshooting

- One exact HTTPS URL, 1–10 unique `sections` labels, at most 2000 characters per section. `ttl_seconds` and `min_interval_seconds` each range from 60 to 3600. The planned slots must fit before expiry. A ticket lasts at most 60 seconds. Within one database a host has one active grant across tasks and 20 reservations per rolling 24 hours. Stops do not refund attempts. Challenges, rate limits and access denials trigger a further 24-hour hold. These are local limits. They establish no platform quota, permission or account safety guarantee.
- `selection-log` and `browser-runs` return up to 100 recent entries. The audit records events, time, outcomes or hashes. Full grant scope and admitted content stay in local SQLite. Hashes may be linkable. `snapshot` stops unfinished grants in the copy and preserves history. Copies do not share future quotas. See [security](../SECURITY.md#en).
- `permission_required`, `permission_expires`, `excluded_host` and `fixture_only` indicate a scope or permission problem. Stop and verify. Do not relabel, switch domains or change accounts to work around it. On `host_busy` check other grants for that host. On `ticket_expired` or `run_closed` do not read again. For `stop_unconfirmed` stop the host and check locally via CLI. If `webkit_unavailable` or `webkit_sample_failed` occurs, use text replay and keep rendering marked unverified.
- No step interpolates page text into commands. Protect terminal and tool-call history and the local database. The receiver rejects some Chinese, English and Korean sign-in, challenge, access denial and throttling messages. Checks only recognize some sensitive formats. Explicit permission, minimal scope, independent review and host isolation remain operator responsibilities.
