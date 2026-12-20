[简体中文](title-bridge.md) · **English** · [한국어](title-bridge.ko.md)　·　[README](../README.en.md)

# Verify one known procurement title

Windows pending verification. Native title reading, the WebKit demo and Keychain require macOS. Windows disables account connections and live TED searches because the POSIX total timeout is unavailable. Practice offline with `python3 -I -S -B browser/ted_search.py --demo`.

An operator selects an English title cleared for reuse without personal information and its permanent Publications Office link. The separate [reader](../browser/eu_title.py) only checks that this page still displays that exact title. It cannot discover new prospects or grant permission to contact anyone. The default CLI, MCP and desk never invoke it.

**Observed on 2026-12-18 KST**　System WebKit 21624.2.5.11.8 on macOS 26.5.2 attempted one anonymous read of a closed historical notice. The first version returned `access_denied` and stopped with zero imports. That result cannot distinguish an HTTP refusal, a navigation failure or a response check. The revised diagnostics have only been tested on loopback. No real notice, address or digest is included here.

## Reproduce offline

Run from the source root. The two native tests need macOS, a graphical session and an existing Apple Xcode at `/Applications/Xcode.app`. Signature checks precede compilation of [this project’s Swift file](../browser/one_title.swift) into a private temporary directory. Missing tools skip native cases. Signature failures stop the check. Tests need no account or public internet.

<!-- example: titleScope -->
```sh
python3 -I -S -B tests/titlehost.py -v
python3 -I -S -B - <<'PY' | python3 -I -S -B browser/eu_title.py
import datetime, json
until = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=10)
print(json.dumps(dict(
    url="https://op.europa.eu/en/web/public-procurement/procurement-details/-/procurement/11111111-1111-1111-1111-111111111111",
    title="Synthetic freight quote", profile="logistics", permission_ref="fixture",
    valid_until=until.isoformat())))
PY
```

The tests read a synthetic loopback title and use this project’s client to launch an MCP stdio process. They check `add_selection`, `task_info`, `list_items`, `item` and the original evidence. Expect 8 tests with possible native skips. The second command prints only `preview`, `network: false` and `scope_digest`, without DNS. **Never confirm the fictional sample.**

`mcp TASK --ephemeral geo` or `mcp TASK --ephemeral logistics` starts an empty process-local task, ignoring `--state`. Adding an excerpt requires `--selection-basis`. Do not combine this mode with `--browser-run`. The task disappears on process exit. An external host may retain inputs and results. These checks run no external model. The single-title client explicitly passes `--discard-unmatched` to keep its original filter for keyword misses.

## Before any online attempt

1. Check the [Publications Office copyright notice](https://op.europa.eu/en/web/about-us/legal-notices/publications-office-of-the-european-union-copyright), [notice reuse terms](https://ted.europa.eu/en/legal-notice), [access instructions](https://op.europa.eu/robots.txt) and [fair use policy](https://ted.europa.eu/en/news/fair-usage-policy-on-ted). Confirm that the material falls within the reusable notices. Record attribution, changes, exceptions and expiration. Stop for third-party work, identifiable individuals or uncertain automation rights.

2. Supply one UTF-8 JSON object of at most 4096 bytes on stdin, with only the five example fields. `url` must match the exact HTTPS path and lowercase UUID format, without query or fragment. `title` must be the exact nonpersonal title up to 200 characters, excluding the site suffix. `profile` accepts `geo` or `logistics`. Use a local evidence label for `permission_ref`, up to 40 lowercase letters, digits, underscores or hyphens starting with a lowercase letter. Use a timezone-aware `valid_until` with 30 seconds to 1 hour remaining.

3. Review the offline preview against the input. Only with confirmed permission and no unresolved denial, append `--confirm-public-read DIGEST --operator TAG --guard-dir ABSOLUTE_PATH` to the same command with identical input. Use a non-identifying operator label and the same private absolute directory, mode `0700`, across attempts. Never rotate it to bypass a hold. The digest binds the input and confers no rights.

## Stops, audit and results

- `eu-title.jsonl` is locked before DNS and records operator label, time, scope digest and stage. These can be linkable. Allow one attempt per digest, at least 60 seconds after success and at least 24 hours plus manual review after failures. A busy, corrupt, full or incomplete journal stops the run. Controls apply to one journal and cannot prevent local tampering. Stop with `Ctrl+C` and do not retry. A request already in flight cannot be recalled.

- System WebKit loads one document in the background using a nonpersistent session. The reader compares the title and checks for barriers. It blocks site scripts, cookies, subresources and redirects. WebKit resolves the host independently of the public address precheck. There is no IP pinning. Declared sizes over 2 MB are rejected. Unknown lengths have no hard byte cap. The browser can receive the entire HTML document and system or network logs may remain. Stop on authentication, challenge, denial, rate limit or title drift. Enforcement risks remain.

- `verified` means one pending record in memory. `filtered` means no match. By default no text is printed. Only `--emit-selection` returns selection JSON for inspection. Once cleared, a manual [selection import](browser.en.md) will persist it to the chosen task. Never route around a restricted page. For a separately authorized use consider the [TED Search API](https://docs.ted.europa.eu/ODS/latest/reuse/search-api.html) or [cleared offline XML](open-data.en.md).
