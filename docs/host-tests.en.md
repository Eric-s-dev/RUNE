[简体中文](host-tests.md) · **English** · [한국어](host-tests.ko.md)　·　[README](../README.en.md)

# Host trials and offline checks
We ran `plugin.py plugin` with isolated synthetic storage and measured the entire UTF-8 `tools/list` response line including newline under `2025-11-25`. Adding read-only `preview_profile` changed the default from 6 to 7 tools and 4820 to 7661 bytes. Assessment alone gives 8 tools and 8822 bytes. All options give 14 tools and 13835 bytes. Standalone workspace and single-task defaults remain 5 and 4. Host installation results below cover earlier versions. No external host ran for this measurement.

<a name="doctor"></a>

## Check RUNE locally first

Use `doctor` to start only RUNE subprocesses. It creates a private disposable directory under the source root and imports 12 pinned synthetic rows. The supplied `--state` is ignored. It executes the current interpreter with our entry point, uses the synthetic task only and cleans up on exit.

<!-- example: doctor -->
```sh
python3 -I -S -B run.py doctor
```

On success, `ok` is true, `records` is 5 and `ca_score` is 80. The [per-request metadata](https://modelcontextprotocol.io/specification/2026-07-28/basic) and [legacy handshake](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle) flows check `task_info`, `list_items`, four read-only tools, a rejected review call and unchanged database bytes. Modern results carry `complete` in `resultType`. `records` counts the default list. Another 4 items are `unmatched`, giving a `total` of 9.

Use `--host workbuddy` to check just one generated fragment. `previews_only` covers static configuration checks. `external_hosts_tested` stays false. No registration, host, network or model call occurs. On `doctor_write_boundary` or `doctor_mismatch`, pause setup and check versions, permissions and test results.

<a name="pair"></a>
## Compare both sides of local calls

Run from the source root. The bundled client starts the [synthetic server](../tests/host_session.py) without a business database. The first command starts five fresh processes, one for [per-request discovery](https://modelcontextprotocol.io/specification/2026-07-28/server/discover) and four for [legacy initialization](https://modelcontextprotocol.io/specification/2025-11-25/basic/lifecycle). Each session checks the tool list, waits for each of the three responses in step 3 below, closes stdin and waits for a clean exit within 12 seconds.

<!-- example: hostPair -->
```sh
python3 -I -S -B run.py host-check
python3 -I -S -B run.py host-check --pair 2025-11-25 | python3 -I -S -B run.py host-check --verify-pair
python3 -I -S -B run.py host-check --preview codex
```

- Expect `successful_calls=15` and `external_hosts_tested=false` from the first command and `paired=true` from the second. The third prints a private fragment containing absolute paths. Replace `codex` with any [host identifier](agents.en.md) to see its format. No fragment is executed or registered.
- Run `--pair 2025-11-25` separately for an example. For a separately authorized client test, fill in `client` from actual responses. Use sorted tool names, the negotiated version and observed counts. Put each `probe_mark` in call order into `marks`. Copy the single stderr receipt from normal shutdown into `server`. Omit logs, paths, text and settings. Pass the pair via stdin to `--verify-pair`, up to 4096 bytes.
- `rune.host-call.v1` checks consistency only. The synthetic server alone adds random markers. A digest detects mixed sessions. An entire pair can be replayed or fabricated and cannot prove origin, freshness or identity. Missing stderr leaves the result unverified. On `server_receipt_mismatch`, `client_observation_mismatch` or `host_check_timeout`, stop and check scope, order and shutdown.

<a name="isolation"></a>
## Check signatures and isolation on macOS

Optional. You need a trusted native executable, the system `sandbox-exec` and an existing Xcode Python. Check the path first. Run only the line for a program you already have and keep `--fixture-only`. This mode does not launch a host, read accounts, write settings or send requests. Skip if no trusted build is available. This mode does not verify the Cursor JavaScript bundle.

<!-- example: macFixture -->
```sh
/usr/bin/python3 -I -S -B tests/probe_macos.py --fixture-only codex "$(command -v codex)"
/usr/bin/python3 -I -S -B tests/probe_macos.py --fixture-only claude "$(command -v claude)"
```

1. The probe checks the absolute path, package layout, Apple signature, team and identifier. The sandbox permits execution of Python and its launcher only, with networking denied. The parent opens a temporary loopback listener to verify that the child cannot bind, connect or read or write a synthetic marker outside its directory. The host executable receives no execution permission in this policy.
2. The private temporary directory contains a launch preview check restricted to the test target `tests/host_session.py`. RUNE’s own client and server compare five sessions and receipts over pipes. On 2026-12-18 both local programs yielded `guard=passed`, `status=fixture_only`, `fixture_sessions=5`, `fixture_calls=15`, `host_started=false` and `calls=0`. A signature check cannot establish product version or connection permissions.
3. Stop on `host_signature_unverified`, `isolation_failed`, `unexpected_preview` or `unexpected_fixture_report`. Never retry by removing the flag. The client launch procedure below requires separate permission.

<a name="observe"></a>
## Codex CLI field check

On 2026-12-19 we queried Codex 0.178.0 via `mcpServerStatus/list` in an isolated `CODEX_HOME`. The standard entry points exposed 5 tools for `mcp`, 4 for `mcp TASK` and 6 for `plugin`. Discovery only, with no model or business calls. RUNE now sends `ttlMs` and `cacheScope` as required by the [2026-07-28 schema](https://github.com/modelcontextprotocol/modelcontextprotocol/blob/main/schema/2026-07-28/schema.ts) and has no client workaround. The three calls below used `initialize` through a relay to `tests/host_session.py`. They establish only the synthetic server’s behavior.

On 2026-12-18 KST, Codex CLI `0.178.0` made three read-only calls itself in one ephemeral model session using synthetic data only. The model used the existing login online with a read-only command sandbox. A process override selected the in-memory fixture. After discovery it ran `task_info {}`, `list_items {"region":"CA"}`, then `item {"id":4}`. Five pending, one CA match, item 4 `g4` scored 80.

Protocol `2025-06-18`. Client JSON events and the shutdown receipt matched via `--verify-pair`, with `paired=true`, `successful_calls=3` and `errors=0`. The config hash stayed unchanged and no registration remained. Business stores, other versions, other hosts, IDEs and cloud integrations remain untested. Live source connections remain at zero. The network-denied checks below predate this run.

## Follow-up on 2026-12-18 KST

- Both native CLIs passed checks for Apple signature, team and program identifier. The sandbox denied external marker reads and writes, binding and loopback connections. The synthetic task held 5 items. The current harness also pins the profile and fixture file digests. Customized copies cannot seed a host check.

- Codex `0.178.0` recognized the process configuration and initialized. `mcpServerStatus/list` returned `-32603` during managed preference synchronization. The documented `mcpServer/tool/call` requires a configured server on a thread. No thread, weaker isolation or tool call followed.

- The Claude Code `2.1.349` application bundle was checked separately. It recognized the disposable project and stopped at `pending_approval`. No approval or sign-in. The current script accepts this signed bundle layout too. Cursor Agent remains at the earlier discovery stage. Its JavaScript bundle was not independently authenticated, so it was not run again. Node’s signature covers the runtime only.

- For [Google Antigravity CLI](https://antigravity.google/docs/cli/mcp/) `1.5.32` the isolated probe checked version and local help only. `agy mcp` listed management operations and showed no direct business tool command. It did not load RUNE.

## Check client calls with synthetic data

1. First run this self-test. Project tests act as clients for two protocols. They exercise discovery without calls, valid reads, invalid input, unauthorized writes and an empty work directory. These checks cannot establish that an external host completed the calls.

<!-- example: observedCalls -->
```sh
python3 -I -S -B tests/offline.py -k read_only_host_session
```

2. In a separately authorized, network-denied client sandbox only, point a verified client temporarily at [the test server](../tests/host_session.py). Use an absolute Python executable with separate arguments `-I`, `-S`, `-B` and the absolute path to `tests/host_session.py`. No state directory. Additional arguments are refused. The in-memory database becomes read-only after seeding. Stop on trust, login, billing or persistent connection prompts.

3. Discover the four read-only tools, then call `task_info {}`, `list_items {"region":"CA"}` and `item {"id":4}` from the client. Expect five pending records, one regional result and item 4 with evidence `g4` scoring 80. Normal stdin EOF emits only counters, checks and a digest to stderr. Check `checks_complete=true`, `errors=0` and `successful_calls=3` alongside results visible in the client. Forced termination may leave no receipt.

4. `external_host_verified=false` is intentional. Client names are self-declared. A receipt shows only that the server handled the expected calls. For independent acceptance verify client version, launch isolation, returned values and both sides of the exchange. Keep local paths and conversations private.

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

If you later decide to enable a host, check data flow, costs, approvals and revocation first. Use a separate empty test environment and synthetic task only. With approval for one call only, check the four read-only tools, call `task_info` once and end the session. Expect `checks_complete=false` and record only a single call. A full exercise requires separate approval and a fresh session starting with discovery, followed by `task_info`, `list_items` and `item` in order. Filtering with `region=CA` should yield one 80-point record. Record version, scope and an actual call receipt. An external agent may send inputs to a model provider. These steps remain outside current authorization. Never commit logs containing paths, excerpts or credentials.
