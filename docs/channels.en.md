[简体中文](channels.md) · **English** · [한국어](channels.ko.md)

# Platform contract walkthrough

[Lead sheets](intake.en.md#leads) · `intake --lead-sheet` · Synthetic only. No real platform export verified. Only the operator confirms permission. MCP cannot open file paths.

Assign each ad account a stable source. Use `summary sales` or `summary sales --group-by source --format csv`. Campaigns come from saved sheet fields. Results cover local visible forms and current outcomes. Small samples cannot establish effectiveness.

Drop XLSX into the lead desk. Own ads supply topic context by default. Distinguish missing messages from staff notes. Only the operator uses `adopt-ads` for migration or `writeback` for copies with phones. Keep both files away from agents. Approval grants no contact permission. Search notes or campaigns. Choose Create call sheet and optionally limit it to leads still waiting for contact. Check changed contacts and missing approvals. Only the local operator may use `--waiting-only` and `--lang zh|en|ko`.

Run `python3 -I -S -B run.py leads sales` yourself. It shares plugin storage and enables local import, review, follow-up and export for this desk only. Open the printed URL if needed. Noninteractive synthetic example only — `python3 -I -S -B run.py leads sales --business geo --basis synthetic --source ads`. Existing tasks need no industry. Enter real permission references privately in the terminal. The default source is `ads`. Keep a distinct stable name per ad account to prevent ID collisions, false duplicates or mistaken withdrawals. Import up to 5000 ad rows. Check changes by source and ID. Updates are checked by default in the desk. Add `--confirm-updates` when applying in the CLI. Refusals block linked customers across ad accounts. Only a person may reverse rejection based on staff notes. Download shorter date ranges when over the limit. Process refusals and withdrawals first. Strict forms, tickets and ordinary imports still have a 500-row limit. Choose Other industry or pass `--business other` to try terms locally. For CSV quoting errors, `line` identifies the start of the record. Mixed pages require both review selections. Back up before previewing `rescore TASK --add-topic WORD` or `--remove-topic WORD` on an existing task. After confirmation append `--apply PLAN_ID`.

Run from the repository root after checking Python in the [README](guide.en.md#preflight). All steps use bundled examples or the fabricated input below. No SDK, account, installation or external request is needed.

**Scope** · The program builds unsigned read plans, parses several response shapes, checks resources, timestamps and pagination, and deduplicates events. It never dispatches requests, registers callbacks or verifies a live grant. Custom samples produce diagnostics only and cannot enter a task. Keep real responses, credentials, conversations and personal data out.

**First-party forms**　[`intake` and withdrawals](intake.en.md#desk) handle manually provided, permitted non-personal tables. `contract` only checks synthetic platform responses. Keep these paths separate. `rune_form_web` identifies a local source chosen by the operator. It adds no connected platform. For offline checks see the channel instructions below and [`doctor`](host-tests.en.md#doctor).

**Support extracts**　[Ticket intake](support.en.md#file) groups operator-curated non-personal turns by revision and recognizes `customer`, `staff` and `system`. Verify permissions and roles at the source and remove raw conversations, attachments and identifiers. No online inbox, callback or sending capability.

Read `local_intake` in `sources` for formats and confirmation rules. `form_file` and `support_file` describe local file inputs. The live channel count stays unchanged.

## 1. Inspect coverage

<!-- example: inventory -->
```sh
python3 -I -S -B run.py sources
python3 -I -S -B run.py contract all
python3 -I -S -B run.py sources wechat --capability mini_program_inbox
python3 -I -S -B run.py contract tiktok --capability authorized_videos
```

Expect `connected` to be `[]` and `network` to be `false`. Inside `unavailable`, `offline_contracts` lists runnable local contracts. `pending` lists roadmap candidates. Replaying everything returns 15 results. The WeChat sample contains 3 events, 2 unique and 1 duplicate. The TikTok catalog contains 2 videos and provides no customer count.

Both CLI and MCP return `access` from `sources`. The values `project_fee: 0` and `platform_paywall: false` apply to every channel. Payment cannot unlock isolated checks or pending integrations. See [costs and permissions](costs.en.md) for provider requirements.

The first capability is the default. A covers submissions or inquiries, B interactions, C video catalogs and D restricted interactions. Only bundled samples in A and B can enter the demo. Links in the final column open the Chinese evidence register.

| Platform | Contract | Class | Evidence |
| --- | --- | --- | --- |
| `xiaohongshu` | `inbound_consultation` | A | [小红书](roadmap.md#xiaohongshu) |
| `wechat` | `wechat_customer_service`, `official_account_inbox`, `mini_program_inbox` | A | [WeChat · TCCC](roadmap.md#wechat) |
| `douyin` | `authorized_video_comments` | B | [抖音](roadmap.md#douyin) |
| `kuaishou` | `miniapp_submit` / `authorized_videos` | A / C | [快手](roadmap.md#kuaishou) |
| `tiktok` | `mapped_form_sheet` / `authorized_videos` | A / C | [TikTok](roadmap.md#tiktok) |
| `facebook` | `form_leads` | A | [Facebook](roadmap.md#facebook) |
| `instagram` | `owned_media_comments` | B | [Instagram](roadmap.md#instagram) |
| `threads` | `owned_post_replies` | B | [Threads](roadmap.md#threads) |
| `youtube` | `comment_view` | D | [YouTube](roadmap.md#youtube) |
| `x` | `own_mentions` | D | [X](roadmap.md#x) |
| `reddit` | `community_comment_event` | D | [Reddit](roadmap.md#reddit) |

WeChat uses Tencent Cloud Contact Center. Kuaishou starts with a merchant mini-app submission event. The first TikTok contract parses a Google Sheets response after Instant Form mapping. It accepts only `ROWS` in `Inbound!A1:B21` with merchant-defined columns `submission_ref` and `service_request`. TikTok’s native lead API and live sheet synchronization are unavailable.

### Inspect source paths and individual pages

Use `sources` or the MCP tool of the same name for per-platform `paths`. Check `browser_evidence` and `reference` for rights first. `user_selection` applies only to deliberately supplied, cleared, nonpersonal excerpts. All 11 platforms report `browser_automation` as `false` and `on_access_barrier` as `stop`. `fallback_scope` identifies an API or event to evaluate separately. There is no automatic switch. `live_region` and `live_quota` have no account-level verification.

<!-- example: contractTrace -->
```sh
python3 -I -S -B run.py sources douyin
python3 -I -S -B run.py contract douyin --trace
python3 -I -S -B run.py contract wechat --trace
python3 -I -S -B run.py contract tiktok --capability authorized_videos --trace
```

- `--trace` runs one bundled synthetic contract and cannot be combined with custom input. `steps` lists requests or events in sequence. The two Douyin pages advance `cursor` from 0 to 1 on the candidate path from the official table. Three WeChat `EVENT` entries include one duplicate and no request URL. TikTok video listing uses a read-only `POST` with pagination in the JSON body.
- The [request encoder](../app/adapters/wire.py) restricts the nine read contracts by host, path, parameter, method and cursor. Six event contracts check decoded payloads only. `dispatched` is `false`. The commands accept no account or secret. MCP returns only bundled summaries and accepts no external contract data.
- [Synthetic loopback tests](../tests/sources.py) send the path, headers and body for 17 pages only to a temporary local port. They check encoding, size, charset, redirects, authorization and quota errors. This verifies local protocol handling only. Update `READS` and page-level tests for new HTTP contracts. Stop and recheck the documentation on `endpoint_changed`, `request_scope_changed` or `unexpected_content_type`.

Local company lists use the company XLSX, CSV or TSV intake and retain source and row evidence. Use separate source codes for company records and ads when useful. The workbench does not visit company websites or initiate contact. [Company intake](intake.en.md#companies)

<a name="rehearse"></a>
### From a synthetic delivery to withdrawal

Use `rehearse` with the original profiles and bundled fixtures. It uses memory only, ignores `--state` and reads no stdin, user files or accounts. Inspect `local_checks` via CLI or MCP `sources`. Only a local operator can launch the diagnostics. MCP cannot call them.

<!-- example: rehearsal -->
```sh
python3 -I -S -B run.py rehearse all
python3 -I -S -B run.py rehearse wechat --capability mini_program_inbox --business geo
python3 -I -S -B run.py rehearse facebook --business logistics
python3 -I -S -B run.py rehearse douyin
```

1. Expect `rune.rehearsal.v1`, `contracts=15` and `business_runs=14` from the first command. Kuaishou, mapped TikTok sheets and Facebook exercise forms. Xiaohongshu and three WeChat routes exercise support. Each unique inquiry becomes a standalone synthetic one-turn ticket with a channel-specific reference. Each route runs GEO and logistics. The WeChat and Facebook examples each return one run. Douyin checks only the protocol. Eight `contract_only` routes have empty `runs`.
2. Check `added=1` and `points`. A repeated delivery skips the write. Identical records in a new delivery add nothing. Local approval yields one export. After withdrawal, the list and subsequent exports are empty and the old ID is inaccessible. Replay remains blocked after erasing the synthetic row in memory. Finally the exercise revokes its synthetic grant. Look for `committed_windows=3`, `visible_after_hold=0` and `replay_after_erasure_blocked=true`.
3. The [exercise](../app/rehearsal.py) pins full fixture digests and each permitted reference. A test clock controls application, resource, region, purpose, fields, validity and budgets. A window accepts only a complete bundled batch. The in-lock check, checkpoint, audit and intake share one transaction. Storage or audit failure rolls everything back. The checkpoint lasts only for this exercise and establishes no upstream cursor or delivery acknowledgement.
4. On `fixture_changed`, check the original profiles and samples. Stop on `grant_expired` or `grant_revoked`. Check order and content on `delivery_gap` or `checkpoint_conflict`. Never substitute live events. All results retain `authorization_verified=false`, `network=false` and `persisted=false`.

**Reading the counts**　`rehearse all` covers all seven class A routes, including three WeChat variants. `demo geo --channel all` picks one default per platform across A and B. Its eight examples use just one WeChat variant and include synthetic interactions from Douyin, Instagram and Threads. Do not add the two counts.

<a name="callbacks"></a>
### Check missing permissions and callback conditions

<!-- example: callbackChecks -->
```sh
python3 -I -S -B run.py contract xiaohongshu --trace
python3 -I -S -B run.py contract wechat --capability official_account_inbox --trace
python3 -I -S -B run.py sources facebook --capability form_leads
```

Each contract's `preparation` lists an `offline_path`, route-specific `required_checks` and shared `production_checks`. Read these alongside `requirements` and `auth_unimplemented`. Every route reports `live_ready=false`. Nine reads check an independent list of resources and fields on every page. Six event types check channel and context. Review [SCOPES](../app/adapters/wire.py) and [ROUTES](../app/adapters/readiness.py) together when adding endpoints.

`callback_check` uses fixed, public test values only. It takes no credentials or live callbacks and sends no response.

- [Xiaohongshu address verification](https://miniapp.xiaohongshu.com/doc/DC577113) exercises `get_challenge_only`. It checks the digest of sorted inputs and rejects a replaced challenge. Encrypted event signatures, decryption and merchant configuration remain unverified. Expect `post_verified=false`.
- [Tencent Cloud events](https://cloud.tencent.com/document/product/679/116644) and [IM security](https://cloud.tencent.com/document/product/269/1522) inform `tccc_query_only`. The test allows 60 seconds of clock skew in either direction. Channel and `RequestID` distinguish two unique deliveries and one retry among three attempts. Changing the payload under the same ID stops the check. The timestamp digest does not cover the body. A fixed sample is checked separately. There is no durable callback replay defense. Expect `body_authenticated=false` and `trusted_delivery_verified=false`.

## 2. Check filtering and deduplication

<!-- example: channelDemo -->
```sh
python3 -I -S -B run.py demo geo --channel all
```

Open the full loopback URL printed in the terminal. **Channel samples** shows 8 active contracts with 19 events or entries in total, including 3 redeliveries. The business rules evaluate the 16 remaining items, accepting 8 and filtering out 8. The other 7 contracts only show diagnostics. Select TikTok to see one record. Its details include `mapped_form_sheet`. Stop with `Ctrl+C` before the next command.

<!-- example: channelOne -->
```sh
python3 -I -S -B run.py demo logistics --channel wechat --capability official_account_inbox
```

This run shows synthetic logistics inquiries via the WeChat Official Account channel. Three callbacks yield two unique items and one match. Stopping the process clears the in-memory review history.

The channel demo and local imports use the same task [scoring rules](guide.en.md#scoring). `intent_ignore` affects only intent points. Event deduplication, permissions and channel availability stay unchanged.

## 3. Replay a synthetic response

<!-- example: roundTrip -->
```sh
python3 -I -S -B run.py contract douyin --example | python3 -I -S -B run.py contract douyin --synthetic-json -
```

`--example` prints a versioned fixture. Pass `-` after `--synthetic-json` for standard input or specify a regular local file. UTF-8 input is limited to 1 MiB, with 1–8 pages or events. A list page can contain at most 20 items locally. The Douyin fixture has two items across two pages. `continuation` is `false` because the fixture does not indicate a next page. This cannot establish completeness.

This Kuaishou example uses merchant-defined fields. The local harness supplies the binding in `context`. The event is in `body`. The `requirements` array lists prerequisites to verify, including project-defined labels. It cannot grant permission. `ZZ` is a test placeholder.

<!-- example: customForm -->
```sh
python3 -I -S -B run.py contract kuaishou --synthetic-json - <<'JSON'
{
  "format": "synthetic-v1",
  "purpose": "contract_test",
  "region": "ZZ",
  "platform": "kuaishou",
  "capability": "miniapp_submit",
  "resource": "fixture-form",
  "requirements": ["merchant_miniapp", "approved_form", "voluntary_submit"],
  "pages": [
    {
      "context": {"merchant_form": "fixture-form"},
      "body": {"detail": {"value": {
        "submission_ref": "demo-abc", "service_request": "GEO quote"
      }}}
    },
    {
      "context": {"merchant_form": "fixture-form"},
      "body": {"detail": {"value": {
        "submission_ref": "demo-abc", "service_request": "GEO quote"
      }}}
    }
  ]
}
JSON
```

Expect `received=2`, `unique=1`, `duplicates=1` and `persisted=false`. Changing only the second answer produces `identity_conflict`. Changing only the first `merchant_form` produces `context_mismatch`. Emptying the prerequisites array produces `scope_mismatch`. Errors go to stderr with exit code 2 and omit the message body. Restore the example to repeat the test.

## 4. Use from an agent

See the [MCP guide](guide.en.md#mcp). Use this object as the parameters of `tools/call`. Only `platform` and `capability` are accepted. Omit both for an inventory. A capability requires a platform. Only bundled samples run. Files, URLs and response bodies are rejected. A subscription to a host cannot grant platform access.

<!-- example: sampleTool -->
```json
{"name":"sources","arguments":{"platform":"tiktok","capability":"mapped_form_sheet"}}
```

The result’s `first_plan` describes the initial unsigned sample request or event. `authorization_verified=false` means no account was checked. The live capability check below should fail with `adapter_not_connected`.

<!-- example: offlineCheck -->
```sh
python3 -I -S -B run.py check facebook form_leads
```

## 5. Troubleshooting and extensions

| Error | Action |
| --- | --- |
| `unknown_platform` / `unsupported_scope` | Check the inventory for a pending or unknown capability |
| `unexpected_envelope` / `resource_mismatch` | Restart from the example and check the form, video or account binding |
| `credential_field` / `synthetic_only` | Discard this input and create a credential-free synthetic example |
| `cursor_loop` / `unexpected_page` | Check the previous cursor and remove pages following the last page |
| `rate_limited` / `quota_exhausted` / `permission_denied` | Synthetic errors stop the run. No retries or browser fallback |
| `isolated_contract` | Use only CLI or MCP diagnostics for this contract |

To extend the system, add a separate module beside the [Adapter definition](../app/adapters/common.py). Implement fixed `build` and `parse` functions. Declare the resource, prerequisites, page size and isolation policy. Update the [registry](../app/adapters/__init__.py), supply success and redelivery cases in [samples](../app/adapters/samples.py), and add permission, boundary, error, pagination and data minimization cases to [contract tests](../tests/contracts.py). Start with `isolated=True`. Leave unsubstantiated capabilities in [PENDING](../app/ports.py).

See [contributing](../CONTRIBUTING.md#en) and [verification](acceptance.md#en). Live access requires separate review of grants, regions, purpose, quotas, revocation and deletion. Passing a custom fixture cannot unlock it.
