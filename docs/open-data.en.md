[简体中文](open-data.md) · **English** · [한국어](open-data.ko.md)　·　[README](../README.en.md)

# Procurement opportunities from TED notices

[Local parser](../app/eforms.py) · [Synthetic example](../examples/notice.xml) · [Checks](../tests/sources.py) · [General imports](guide.en.md#setup)

`notice-file` matches the procedure title from one operator-cleared eForms file against a task. Verification used hand-written synthetic excerpts only. No tender material was downloaded. A notice is an organizational opportunity. Eligibility, deadlines, contacts and permission to contact remain separate questions.

**[Restricted public title check](title-bridge.en.md)**　Optional macOS utility. One anonymous attempt returned `access_denied` with zero imports. Only synthetic loopback cases succeeded.

The separate [TED category search](ted-search.en.md) provides a request preview and synthetic demo. One live response failed local classification validation. Nothing was imported. The main program stays offline. The utility requires separate confirmation for a single public result.

## Reproduce locally

Open a terminal at the source root. These commands create separate persistent local state.

<!-- example: notice -->
```sh
NOTICE_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$NOTICE_DIR"
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" create rfq logistics
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" notice-file rfq examples/notice.xml --language ENG --synthetic
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" notice-file rfq examples/notice.xml --language ENG --synthetic
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" show rfq 1
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" desk rfq --allow-review
```

Expect `added=1` and then `duplicates=1`. Both `freight` and `quote` contribute 50 points. Open the printed loopback address, filter by platform `ted` and check title, date, identifier and status. Repeat imports preserve reviews. Stop with `Ctrl+C`. For a fresh run, start with a new directory. Replacing `ENG` with `FRA` selects the French title. The current logistics vocabulary filters that French sample. Start a new task to change the rules.

## Data boundary

- The [legal notice](https://ted.europa.eu/en/legal-notice) allows commercial and noncommercial reuse of procurement notices in the specified EU Official Journal supplement unless otherwise indicated. Check personal data, third-party content and other rights separately. Credit the source and indicate changes where applicable. Editorial material, logos, notices and metadata have separate terms.
- `--synthetic` requires an all-zero number before the year and uses `.invalid` for evidence. For future cleared, previously de-identified files, use `--permission-ref` with a short local permission reference instead. Begin with a lowercase ASCII letter. Use up to 40 lowercase ASCII letters, digits, underscores or hyphens. The flags are mutually exclusive. This is an attestation. The program cannot authenticate the grant. Never pass a secret.
- The parser extracts one procedure title in one language, publication ID, original publication date and optional main classification code. It constructs a citation per the [link convention](https://docs.ted.europa.eu/ODS/latest/reuse/download-direct.html) without visiting it. It does not extract contact fields or lot text. Sensitive text can escape detection, so pre-check the input and title. Dates retain original precision in `context` with no fabricated `published` or inferred geography. Time or region filters may exclude these records.

## Compatibility and errors

Field selection follows [eForms namespaces and project fields](https://docs.ted.europa.eu/eforms/1.15/schema/all-in-one.html), [publication details](https://docs.ted.europa.eu/eforms/latest/schema/notice-information.html) and the [competition codes](https://docs.ted.europa.eu/eforms/latest/reference/code-lists/competition.html). The subset accepts UTF-8 up to 512 KiB, UBL `2.3`, `ContractNotice` and `cn-standard` under `competition`. It requires one project with publication metadata. The example omits unrelated fields. Full XSD validation, signatures, authenticity, historical versions and regional coverage remain unchecked.

`notice_language_unavailable_or_ambiguous` means the selected title is missing or repeated. `synthetic_id_mismatch` means the ID conflicts with the selected mode. Stop on `unsafe_xml` or `xml_limit`. Do not override checks. [Search documentation](https://docs.ted.europa.eu/api/latest/search.html) describes unauthenticated access to published notices. [Pagination](https://docs.ted.europa.eu/ODS/latest/reuse/search-api.html) allows up to 250 notices and 10,000 fields per page. We stopped at a human verification screen in the interactive documentation. No search integration, rate or availability test was performed.
