[简体中文](milestones.md) · **English** · [한국어](milestones.ko.md)　·　[README](../README.en.md)

# Milestones and release checks

Build a free, open-source review tool for multiple regions and industries. Use each source only within its grant. Every adapter follows the same [project pricing policy](costs.en.md). The core runs without a model or account. A local agent can work on the same task when needed.

## 1　Offline core ready to try

Run `verify.py` and the GEO exercise in the [quick start](guide.en.md#preflight). Filter by `CA` for one item scoring 80. After review expect 5 total and 4 pending. Logistics keeps 3 from the same synthetic batch. Restarting the demo resets progress. See the [guide](guide.en.md) for persistent tasks, configuration, deduplication, evidence, backups and the local MCP check. The [test record](acceptance.md#en) lists the environment and limitations.

The [forms exercise](intake.en.md#desk) has a separate 13-row fixture. Confirm the refusal on row 7, approve `g2` and apply its withdrawal. Check that future exports and MCP queries exclude it.

The [ticket exercise](support.en.md#demo) uses 15 synthetic rows with multiple turns. GEO and logistics each match 3 tickets. Revisions need fresh review and withdrawals leave 2 in each task. Only a local operator confirms ticket intake. MCP clients can inspect and review within their permissions.

## 2　Host compatibility partly verified

[MCP](host-tests.en.md#observe) · On 2026-12-18 KST, Codex CLI `0.178.0` made 3 synthetic reads from the in-memory test server via `initialize` 2025-06-18 in an ephemeral model session.

The [macOS isolation check](host-tests.en.md#isolation) used `--fixture-only` to check local Codex and Claude Code signatures and the corresponding synthetic launch previews. Each run passed 15 internal calls without launching a host.

[Paired receipts](host-tests.en.md#pair) cover 15 local reads across five protocol versions. `host-check` detects mixed receipts, calls out of order, extra tools and timeouts.

The [built-in check](host-tests.en.md#doctor) compares RUNE CLI and MCP processes only. The following host probes were recorded separately in an earlier run.

In [isolated checks](host-tests.en.md), Cursor Agent discovered four read-only tools in a temporary home. Claude Code stopped for approval. Codex stopped at managed preference synchronization. None called a business tool. Other clients have [configuration references](agents.en.md) only. Test versions, deployment modes and subscriptions separately.

For the next trial, confirm scope and data flow for the exact version. With owner approval, inspect the tool list in isolation and call `task_info` once on a synthetic task. Compare the CLI result, verify absence of extra write permissions and test deactivation. This verifies one read. The [full three-call check](host-tests.en.md#pair) requires separate approval and a fresh session. Stop before account access, charges or changes to host settings.

## 3　Synthetic channel tests complete, zero live connections

[Intake rehearsals](channels.en.md#rehearse) cover three form routes and four support routes for both GEO and logistics. All 14 in-memory runs check approval, export, withdrawal, erasure and replay. Eight other routes stop at contract validation.

[Request and callback checks](channels.en.md#callbacks) cover nine reads and six event types with synthetic challenge, time-window, replay and payload conflict tests. No live callbacks are enabled.

Start with [browser inputs](browser.en.md) and [site restrictions](browser-access.en.md). People may submit non-personal excerpts they have permission to store. A single-page handoff requires explicit automation rights, a separate grant, rate limits, cancellation and audit. The handoff exercise used synthetic pages only. External browser agents remain unverified. One independent [public WebKit title check](title-bridge.en.md) stopped on refusal. The [TED category search](ted-search.en.md) used synthetic responses and loopback HTTP only. Social site automation is off. Stop on login, challenge, throttling or denial. Accounts may still face restrictions.

The [channel lab](channels.en.md) covers 15 contracts across 11 platforms. Nine fixed read paths and six event formats were exercised with synthetic data only. Recheck purpose, territory, scopes, resource ownership, quotas, cost, retention and deletion against the [evidence register](roadmap.md). Prioritize cleared form exports, inbound inquiries and [non-personal procurement notices](open-data.en.md). Applications and live tests require separate approval. Keep outbound actions disabled.

## 4　Source releases and independent review

[RUNE](https://github.com/Eric-s-dev/RUNE) distributes the complete offline source under `GPL-3.0-only`. Public history starts with a reviewed snapshot. History before that first public snapshot, user workspaces, account settings and exports stay private. Review every later commit before publication. There is no automatic updater or listed plugin. Maintainers check the following before each release.

1. Check ownership, licensing and third-party marks. Use the [coverage matrix](coverage.en.md) and [static analysis](reference-analysis.md) to separate documented claims, open questions and tested behavior.

2. Have an independent reviewer run the full suite in a fresh directory and check permissions, synthetic fixture provenance, failure handling and documentation. Recheck any follow-up commits.

3. Check candidate branches, tags, commit identities, Git objects and source archives. Exclude personal data, local paths, secrets, account configuration, original images, conversations, databases and business exports. Confirm the [offline boundary](../SECURITY.md#en).

4. Record the commit and checksums. After an authorized publication, confirm visibility, default branch and file inventory. Run offline acceptance again from the public source archive.
