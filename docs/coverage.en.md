[简体中文](coverage.md) · **English** · [한국어](coverage.ko.md)　·　[README](../README.en.md)

# RUNE capabilities and test coverage

This build was checked with synthetic inputs on a local machine. Start with the [empty workspace](../README.en.md#guided), then see the [test record](acceptance.md#en) and [release gates](milestones.en.md). The [sample view](media/desk-en.png) shows our own desk and fixtures.

## What works today

| Status | Capability | Scope checked |
| --- | --- | --- |
| **Implemented** | [Import and deduplication](guide.en.md#plan) | GEO, logistics and custom regional or business rules. CSV, JSON, manual excerpts, offline RSS / Atom and synthetic procurement XML. Deduplication is per task. Changed text or context yields a new version. |
| **Implemented** | [Local forms and withdrawals](intake.en.md) | Upload or paste CSV, TSV or JSON, preview and confirm. Refusals and withdrawals hide all revisions by task, source and reference. [Preview and erase](lifecycle.en.md) separately. Old copies remain readable. |
| **Implemented** | [Support revisions](support.en.md) | Synthetic extracts test role filtering, turn order, deduplication, fresh reviews after replacement and withdrawals. Operators verify scope and completeness. No live support integration. |
| **Implemented** | [Desk and review](../README.en.md#guided) | Inspect sources, original text, matches and score components. Approve, reject or reopen in batches. Local changes retain the source and review history. |
| **Implemented** | [Export](guide.en.md#export) | CLI and desk export approved JSON or CSV across pages. Explicitly enabled MCP returns bounded JSON. The separate page summary may include pending items. Summaries include excerpts and may be identifying. |
| **Partial** | [Tools and hosts](agents.en.md) | Local CLI and MCP stdio tested. Host configuration examples and prior probes are labelled separately. No installed Skill, packaged plugin or cross-plan validation. |
| **Partial** | [Browser input](browser.en.md) | User-provided excerpts and a fixed single-page HTML exercise cover stopping, throttling and local audit. Live agent-browser integration is on the roadmap. Stop at login, permission, challenge or rate limits. |
| **Unconnected** | [Social platforms](channels.en.md) | 11 platforms, 15 offline contracts and 0 live connections. Requests and responses are tested with synthetic data locally. Live permissions, regions, quotas, fees, availability and enforcement remain unverified. |
| **Unavailable** | Outreach and monitoring | No account sign-in, multi-account execution, scheduled collection, notifications, likes, follows, comments, direct messages, friend requests, appointments or marketing sends. Review grants none of these permissions. |

**[Restricted public title check](title-bridge.en.md)**　Optional macOS utility. One anonymous attempt returned `access_denied` with zero imports. Only synthetic loopback cases succeeded.

The separate [TED category search](ted-search.en.md) provides a request preview and synthetic demo. One live response failed local classification validation. Nothing was imported. The main program stays offline. The utility requires separate confirmation for a single public result.

## Reference scenarios

These 12 scenarios follow the order of the reference images. The table separates requested capabilities from verified results. Original images, private conversations, quotes and accounts are excluded. Screen totals cannot establish unique customer counts.

| ID | Reference function | Unverified | RUNE behavior |
| --- | --- | --- | --- |
| [P01](#p01) | Task details, review counts, regions and triggers | Discovery, user activity and distinct people | **Partial** · View rules, counts, evidence and review status. Block terms in text or alias. No avatar downloads, remote task state or activity inference. |
| [P02](#p02) | Filter by alias, bio, region and inquiry, then review or download | Original icon actions and output formats | **Partial** · All four filters, supplied heat, refresh, paging, bulk review and page JSON work. Approved export is separate. Region is supplied, never inferred from IP. |
| [P03](#p03) | Douyin, Xiaohongshu and Kuaishou inquiries by keyword or work | Account permissions, latency and conversions | **Partial** · Term lists, date ranges and source links work. Only synthetic contracts for these platforms. No accounts, real-time monitoring, automated engagement or billing. |
| [P04](#p04) | Time windows, triggers, exclusions and sorting | Platform activity and collection frequency | **Partial** · Configure regions and terms, filter and sort by publication time. User activity is not inferred. |
| [P05](#p05) | Inquiry, heat, region, publication time and source links | Navigation, QR codes and deletion | **Partial** · Read evidence, timestamps, heat, matched terms and plain-text links. Copy manually. Reopen or reject locally. The CLI can erase local records. No QR, automatic navigation or guaranteed physical erasure. |
| [P06](#p06) | Multi-region, multi-source inquiries | Platform coverage and partnerships | **Partial** · Multilingual desk and synthetic channel examples. No video inspection, live connection or managed marketing. |
| [P07](#p07) | Screen price inquiries and explain the match | Model usage and outreach mechanisms | **Partial** · Rules explain price inquiries and scores, with worked examples. No automatic contact, activation or commercial license service. |
| [P08](#p08) | Custom intents such as recommendations, addresses and prices | Purchase probability and cost savings | **Partial** · Replace business and intent terms and inspect evidence. No project paywall or performance estimates. |
| [P09](#p09) | Recent demand, keyword suggestions and review notes | Freshness, reply rates and sales conversions | **Partial** · Filter by time, configure new tasks and keep review notes. No direct messaging, automatic suggestions or follow-up. |
| [P10](#p10) | Industry rules across languages and regions | Live availability, contracts and billing | **Unverified** · Set regions, language fields and industries locally. No paid editions, contract management or renewal verification. |
| [P11](#p11) | Filtering, evidence history, booking and follow-up boundaries | CRM capabilities, compliance and policy applicability | **Partial** · Inspect evidence and review history. No personal profiles, appointments, follow-up, outreach or policy endorsement. |
| [P12](#p12) | Sources, screening and engagement for TikTok, Facebook, Instagram and YouTube | Live permissions, uptime and cost per acquisition | **Partial** · Offline contracts exist for all four. Catalogs and isolated samples stay out of scoring. No cookie login, account import or automated interaction. |

## Regression checks

Find these checks under [CLI and desk](../tests/check.py), [contracts](../tests/contracts.py), [end-to-end export](../tests/exports.py) and [guide exercises](../tests/guides.py). They verify only this project. Run `python3 -I -S -B verify.py --full` for all checks.

- <a name="p01"></a>**P01**　`Review.test_screening` · `Browser.test_loopback`
- <a name="p02"></a>**P02**　`Review.test_search_fields` · `Workflow.test_desk_selection_and_bulk_review`
- <a name="p03"></a>**P03**　`Contracts.test_registry_is_offline_and_all_samples_are_executable` · `Review.test_no_vendor`
- <a name="p04"></a>**P04**　`Review.test_fractional_precision_and_time_ranges` · `Review.test_profiles_and_evidence`
- <a name="p05"></a>**P05**　`Review.test_author_work_and_arrival` · `Review.test_versions_and_review`
- <a name="p06"></a>**P06**　`Workflow.test_guided_from_empty` · `Contracts.test_registry_is_offline_and_all_samples_are_executable`
- <a name="p07"></a>**P07**　`Review.test_profiles_and_evidence` · `Walkthrough.test_quick_start`
- <a name="p08"></a>**P08**　`Review.test_screening` · `Documentation.test_license_and_provider_disclosures`
- <a name="p09"></a>**P09**　`Review.test_versions_and_review` · `Review.test_fractional_precision_and_time_ranges`
- <a name="p10"></a>**P10**　`Review.test_profiles_and_evidence` · `Workflow.test_guided_from_empty`
- <a name="p11"></a>**P11**　`Review.test_invalid_rollback` · `Review.test_no_vendor`
- <a name="p12"></a>**P12**　`Contracts.test_catalogs_are_not_leads` · `Contracts.test_youtube_quota_and_video_identity`

## What the images cannot establish

The [public references and REA analysis in Chinese](reference-analysis.md) explain the limits of the evidence. We have no independent proof of the reference product’s runtime, server behavior or business results. REA was not run. RUNE scores by explicit rules. Synonym handling, cross-language accuracy and conversion probability have not been benchmarked.

X, Reddit and Threads were additional requests. See [permissions and quotas in Chinese](roadmap.md), [browser restrictions](browser-access.en.md), [local stop and audit tests](../tests/browser.py) and the [project license](../LICENSE). Conditions can vary over time and by region. Stop at approval or access controls. Account restrictions remain possible.
