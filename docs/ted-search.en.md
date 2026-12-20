[简体中文](ted-search.md) · **English** · [한국어](ted-search.ko.md)　·　[README](../README.en.md)

# Check one public procurement category

Windows pending verification. Native title reading, the WebKit demo and Keychain require macOS. Windows disables account connections and live TED searches because the POSIX total timeout is unavailable. Practice offline with `python3 -I -S -B browser/ted_search.py --demo`.

**Status**　The [separate command](../browser/ted_search.py) builds a request, validates a response and can emit a single structured candidate. One live response failed local classification validation. Nothing was imported. Use = for the [CPV tree](https://ted.europa.eu/en/simap/cpv). TED gives 30000000 and 30* as equivalents. No node-only syntax was confirmed. Evidence retains the actual eight-digit match. The main program, desk and MCP cannot trigger it. The previous refusal of the [browser title check](title-bridge.en.md) still stands. Do not use this command to look up a restricted page.

## Offline demonstration

Use Python 3.9+ and a POSIX shell at the source root. These commands use synthetic data, persist the task in a new private directory and export to the terminal. Check each step before continuing.

<!-- example: tenderReview -->
```sh
umask 077
TENDER_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$TENDER_DIR"
python3 -I -S -B browser/ted_search.py --demo
python3 -I -S -B run.py --operator demo-a --state "${TENDER_DIR:?}" create rfq tenders --profiles examples/tenders.json
python3 -I -S -B browser/ted_search.py --demo --emit-selection | python3 -I -S -B run.py --operator demo-a --state "${TENDER_DIR:?}" import rfq - --format json --basis synthetic
python3 -I -S -B browser/ted_search.py --demo --emit-selection | python3 -I -S -B run.py --operator demo-a --state "${TENDER_DIR:?}" import rfq - --format json --basis synthetic
python3 -I -S -B run.py --state "${TENDER_DIR:?}" show rfq 1
python3 -I -S -B run.py --state "${TENDER_DIR:?}" export rfq
python3 -I -S -B run.py --operator demo-a --state "${TENDER_DIR:?}" review rfq approved 1 --expected pending
python3 -I -S -B run.py --state "${TENDER_DIR:?}" export rfq
python3 -I -S -B run.py --state "${TENDER_DIR:?}" audit rfq
```

Expect `network=false`, `added=1`, `duplicates=1` and `score=50`. Export starts empty and contains one record after approval. The audit lists operational metadata. Repeat with a new directory. Old state remains. The [sample profile](../examples/tenders.json) matches the procurement categories `63521000` and `79340000`. The second is broad. A matched code earns topic points only. It establishes neither a direct inquiry nor specific demand for GEO.

## What is verified

- The [official search API](https://docs.ted.europa.eu/api/latest/search.html) permits unauthenticated queries for published notices. The 2026-12-18 KST review covered documentation, including the [schema](https://api.ted.europa.eu/api-v3.yaml), [query syntax](https://ted.europa.eu/en/help/search-browse), [classification](https://eur-lex.europa.eu/eli/reg/2002/2195/2022-07-10/eng), [notice types](https://docs.ted.europa.eu/eforms/1.15/reference/code-lists/competition.html) and [pagination limits](https://docs.ted.europa.eu/ODS/latest/reuse/search-api.html).

- `POST /v3/notices/search` is a read-only query. It asks for the latest version, scope `ACTIVE`, type `cn-standard`, first page and at most one notice. Only `publication-number`, `publication-date`, `notice-type` and `classification-cpv` are requested. Returned links are discarded. The evidence URL is built from a validated publication number. The performance location is a search filter only. No buyer geography is inferred. The summary combines category and type. No notice title is requested.

- [Synthetic tests](../tests/ted.py) use loopback HTTP to check wire bytes, simulate TLS and network failures, and cover timeouts, unexpected fields, redirects, size limits, replay, approval and export. Result order, freshness, regional applicability, coverage, supplier eligibility, contacts and conversion remain unverified.

## Separate approval and stop conditions

1. Check purpose, attribution, exceptions, expiration and local requirements under the [reuse terms](https://ted.europa.eu/en/legal-notice) and [fair usage policy](https://ted.europa.eu/en/news/fair-usage-policy-on-ted). Only consider a new, independent use. Stop on unresolved restrictions. Never pursue a restricted target or contact anyone on this basis.

2. `python3 -I -S -B browser/ted_search.py` accepts one UTF-8 JSON object up to 4096 bytes on stdin. Only four fields are allowed. Use a nonzero eight-digit string for `cpv`, verifying the code separately. Use an uppercase three-letter EU member code for `country`. Set `permission_ref` to a local reference of up to 40 lowercase letters, digits, underscores or hyphens starting with a letter. Supply a timezone-aware ISO `valid_until` with 30 seconds to 1 hour remaining. Preview only, no DNS lookup.

3. Only in a separately permitted test, append `--confirm-public-search DIGEST --operator TAG --guard-dir ABSOLUTE_PATH` to identical input, taking `scope_digest` from the preview. Share `eu-title.jsonl` in the same `0700` directory as the title check. It records a label, time, digest and status without the response. One attempt per digest. Leave at least 60 seconds after success and 24 hours plus manual review after failure. Stop if interrupted, busy or corrupt. Never switch journals to bypass a restriction.

4. The request uses one fixed HTTPS path at `api.ted.europa.eu`. It checks all IPv4 candidates, pins the first public address and verifies the certificate, hostname and peer. Common proxy or custom trust environment variables trigger a stop. Check system network policy separately. Socket operations use 5-second timeouts and a 15-second process alarm bounds the attempt. Only JSON up to 64 KiB is accepted. No compression or redirects. `http_forbidden`, `rate_limited`, `unexpected_fields`, `invalid_count` and all other errors stop without retries.

5. A default receipt of `projected` or `empty` omits identifiers. If one candidate is needed, choose `--emit-selection` during that single approved invocation. Review the output before persisting it via the [import guide](guide.en.md#plan) with its actual basis. Do not repeat the request or commit live results as examples.
