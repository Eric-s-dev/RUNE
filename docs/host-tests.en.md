[简体中文](host-tests.md) · **English** · [한국어](host-tests.ko.md)　·　[README](../README.en.md)

# Offline host checks

<a name="doctor"></a>

## Check RUNE locally first

Use `doctor` to start only RUNE subprocesses. It creates a private disposable directory under the source root and imports 12 pinned synthetic rows. The supplied `--state` is ignored. It executes the current interpreter with our entry point, uses the synthetic task only and cleans up on exit.

<!-- example: doctor -->
```sh
python3 -I -S -B run.py doctor
```

On success, `ok` is true, `records` is 5 and `ca_score` is 80. The [per-request metadata](https://modelcontextprotocol.io/specification/2026-07-28/basic) and [legacy handshake](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) flows check `task_info`, `list_items`, four read-only tools, a rejected review call and unchanged database bytes. Modern results carry `complete` in `resultType`.

Use `--host workbuddy` to check just one generated fragment. `previews_only` covers static configuration checks. `external_hosts_tested` stays false. No registration, host, network or model call occurs. On `doctor_write_boundary` or `doctor_mismatch`, pause setup and check versions, permissions and test results.

## Previous checks on installed clients

2026-12-17 KST · macOS arm64 · Python 3.9.6 · [Configuration matrix](agents.en.md) · [Local protocol check](guide.en.md#mcp) · [Probe](../tests/probe_macos.py)

Three installed CLIs started. Only Cursor Agent discovered all four default read-only tools in a disposable home. **Each host made zero business tool calls.** No model turn, sign-in, installation, persistent registration or live access occurred. IDEs, browser agents, subscriptions and other versions need separate checks.

| Host | Confirmed | Stopping point |
| --- | --- | --- |
| [Codex CLI](https://developers.openai.com/codex/mcp/) `0.178.0` | Process overrides via `-c`. Command and all arguments matched `mcp get`. [App Server](https://learn.chatgpt.com/docs/app-server) initialized over pipes | `mcpServerStatus/list` could not synchronize managed preferences. Recorded `managed_preferences_unavailable` and kept isolation in place |
| [Claude Code](https://code.claude.com/docs/en/mcp) `2.1.348` | `mcp get` recognized the temporary project `.mcp.json`, transport, binary and arguments | `pending_approval`. No trust or connection decision made on your behalf |
| [Cursor Agent](https://cursor.com/guides/coding-agent-mcp) `2026.12.15-99da7c2` | Temporary project `.cursor/mcp.json` gave `not_listed`. A separate disposable user fixture `~/.cursor/mcp.json` yielded `ready`. `mcp list-tools` returned all four required for `discovered` | No call. The cause of the empty project listing remains unknown. Desktop and cloud results may differ |

The exact expected set is `item`, `list_items`, `sources` and `task_info`. This session must omit `add_selection`, `review` and browser grant tools. Stop and inspect permissions if another tool appears. Vendor pages document interfaces. The results above came from local processes. The older Cursor [CLI page](https://cursor.com/docs/cli/mcp) redirected to a different product during this check. We checked CLI commands against the installed help and actual output.

## Optional reproduction

The regular suite runs project code only. These optional commands launch the selected **already installed and trusted** client. They require the macOS layouts allowed in the script, the system `sandbox-exec` utility and an existing Xcode Python. Read the script first. Confirm that `command -v` resolves to a trusted program. Run only the desired line. Skip on missing programs, an unfamiliar layout or absent sandbox. No download is needed.

<!-- example: hostChecks -->
```sh
/usr/bin/python3 -I -S -B tests/probe_macos.py codex "$(command -v codex)"
/usr/bin/python3 -I -S -B tests/probe_macos.py claude "$(command -v claude)"
/usr/bin/python3 -I -S -B tests/probe_macos.py cursor "$(command -v cursor-agent)"
```

1. Each run creates a separate temporary directory inside the project with disposable home and scratch paths and a minimal environment. The outer guard opens a temporary loopback listener only for isolation checks. The child must be denied reads and writes of an outside marker, a loopback bind and a connection to the test port. Failure prevents host launch.
2. The synthetic task `smoke` must contain five records. Project and temporary home fixtures are cleaned up together. No real profile is read. The script has no registration, upgrade, automatic approval or model turn step.
3. Read `guard`, `status`, `tools` and `calls` in the JSON. Exit 0 means a result was observed, which can include a pending approval. Exit 2 means the check could not safely complete. At `stopped` or `not_ready_stop`, preserve the restrictions and investigate. Never turn off protection, switch accounts or run an unisolated replacement.

## Remaining owner checks

If you later decide to enable a host, check data flow, costs, approvals and revocation first. Use a separate empty test environment and synthetic task only. After verifying the four read-only tools, decide whether to allow `task_info` and `list_items`. Filtering with `region=CA` should yield one 80-point record. Record version, scope and an actual call receipt. An external agent may send inputs to a model provider. These steps remain outside current authorization. Never commit logs containing paths, excerpts or credentials.
