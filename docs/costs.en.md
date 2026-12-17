[简体中文](costs.md) · **English** · [한국어](costs.ko.md)　·　[README](../README.en.md)

# Free use and third-party costs

**RUNE provides the complete source at no cost.** This includes the desk, CLI, MCP server, Skill, business profiles and adapters. The project has no platform tiers, per-lead fees, account charges or activation codes. See the [source repository](https://github.com/Eric-s-dev/RUNE).

## Check locally without paid services

Check Python and SQLite using the [README](../README.en.md). Run this line from the project root. No dependency installation, sign-up, host configuration or credentials are needed. It prints JSON to standard output without creating a database.

<!-- example: costCheck -->
```sh
python3 -I -S -B run.py sources
```

Look for `network: false`, `connected: []` and `access` at the top level. The read-only MCP tool of the same name returns the same fields. Selecting any available local contract leaves this policy unchanged.

<!-- example: costFields -->
```json
{
  "license": "GPL-3.0-only",
  "project_fee": 0,
  "platform_paywall": false,
  "project_registration_required": false,
  "offline_api_key_required": false,
  "offline_model_required": false,
  "hosting_required": false,
  "third_party_costs": "provider_dependent",
  "guides": {
    "zh": "docs/costs.md",
    "en": "docs/costs.en.md",
    "ko": "docs/costs.ko.md"
  }
}
```

Use the [local demo](../README.en.md) on an existing computer for import, rule-based scoring, deduplication, review and export. Open the desk only on loopback. The program does not call a model, read subscription credentials, switch to a paid API or provision cloud resources. Your own device, electricity, connectivity and existing subscriptions remain your expenses.

## Checks before connecting a platform

Public sources checked on 2026-12-17 KST. These are candidate routes. **11 platforms, 15 offline contracts, 0 live connections.** The first column links to regional scope, quotas, isolation and unknowns. Do not budget for free access or assume approval where pricing, use or regional eligibility is unconfirmed.

| Channel and scope | Provider requirement | Vendor cost or quota |
| --- | --- | --- |
| [Xiaohongshu](roadmap.md#xiaohongshu) | Merchants can receive [inbound support messages](https://miniapp.xiaohongshu.com/doc/DC897608) for their own mini program through a configured server. | Message pricing unverified. Budget for a callback server separately. |
| [Douyin](roadmap.md#douyin) | The mini app needs [video comment access](https://developer.open-douyin.com/docs/resource/zh-CN/mini-app/develop/server/basic-abilities/video-id-convert/video-review-data/comment-list) and a user grant for `ma.item.comment`. | Price and remaining quota unverified. |
| [WeChat](roadmap.md#wechat) | This path uses admin authorization for [Tencent Cloud Contact Center](https://cloud.tencent.com/document/product/679/88892). It covers only this intermediary. | Its [conversation callback](https://cloud.tencent.com/document/product/679/116644) requires the advanced support edition or an active trial of it. |
| [Kuaishou](roadmap.md#kuaishou) | Separate an owned form from [video catalog permissions](https://open.kuaishou.com/platformDocs/other/commonProblem). [Profile placement](https://open.kuaishou.com/docs/develop/functionAccessGuide/profileMount) has its own access and purpose limits. | Charges for both paths unverified. |
| [TikTok](roadmap.md#tiktok) | [Form mapping](https://ads.tiktok.com/resources/help/article/how-to-set-up-one-click-crm-integration-for-google-sheets?redirected=2) needs ad admin and spreadsheet access. The [video catalog](https://developers.tiktok.com/doc/tiktok-api-v2-video-list) needs a separate `video.list` grant. | [Ad spend](https://ads.tiktok.com/help/article/budget?lang=en) is separate. [Sheets API](https://developers.google.com/workspace/sheets/api/limits) has quotas but no additional charge. Catalog pricing unverified. |
| [Facebook](roadmap.md#facebook) | [Authorized lead forms](https://developers.facebook.com/documentation/ads-commerce/marketing-api/guides/lead-ads/retrieving) require `leads_retrieval` among other permissions. Verify Page and operator access. | Account for [ad costs](https://www.facebook.com/business/ads/pricing) separately. Read pricing unverified. |
| [Instagram](roadmap.md#instagram) | [Professional accounts](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/comment-moderation/) need comment permissions and the correct access level for their own media. | Read pricing unverified. Budget separately for any ads. |
| [Threads](roadmap.md#threads) | [Reading replies](https://developers.facebook.com/docs/threads/retrieve-and-manage-replies/) to owned posts requires `threads_basic` and `threads_read_replies`. | Price and available quota unverified. |
| [YouTube](roadmap.md#youtube) | Use [Google project credentials](https://developers.google.com/youtube/v3/getting-started) and OAuth for methods requiring user authorization. | `commentThreads.list` uses [one quota unit](https://developers.google.com/youtube/data/determine_quota_cost?hl=en) per page. This measures usage only. |
| [X](roadmap.md#x) | Only an authorized account’s own [mentions](https://docs.x.com/x-api/users/get-mentions) are in scope. Read grants required. | [Pay per use](https://docs.x.com/x-api/getting-started/pricing). Check credits, budget and rate limits separately. |
| [Reddit](roadmap.md#reddit) | [Data access](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy) needs prior approval. Commercial use requires explicit written approval. | [Data API terms](https://redditinc.com/policies/data-api-terms) reserve the right to charge. Verify Devvit event terms and pricing independently. |

Paying a provider unlocks no project features. Payment, visibility and sign-in do not establish permission for your purpose. Stop at sign-in prompts, challenges, denials, rate limits or uncertain scope. There is no automatic switch to a browser. See [channel exercises](channels.en.md) and [browser permissions](browser-access.en.md).

## Agents, models and hosting

1. **Coding agent.** [MCP](agents.en.md) does not enroll you in a subscription. A host may use plan allowances or send tool results to an external model. For example, [Codex limits](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan) vary by plan. Use the standalone desk or CLI for local-only review.
2. **Model APIs.** Local rules score items without a model. If you independently choose a hosted model, check the provider, data destinations and charges. For example, [ChatGPT and API billing are separate](https://help.openai.com/en/articles/9039756-billing-settings-in-chatgpt-vs-platform). [Pricing](https://developers.openai.com/api/docs/pricing) may vary by model, input and output. A subscription provides no general guarantee of API credits.
3. **Hosting.** No cloud host is required. A future callback server may incur [cloud charges](https://aws.amazon.com/ec2/pricing/on-demand/) for compute and transfer. Check storage, backups, domains and operations separately. Never expose the local desk to the internet.

<a name="license"></a>

## Modifications, distribution and fees

The [project notice](../NOTICE) specifies `GPL-3.0-only`. [LICENSE](../LICENSE) reproduces the [GNU GPL v3 English text](https://www.gnu.org/licenses/gpl-3.0.txt). The application examples at the end are generic. The project notice identifies the applicable version. Choose **License** in the desk footer or run this command from the project root to print the notice followed by the complete terms.

<!-- example: licenseCheck -->
```sh
python3 -I -S -B run.py license
```

- **In-house use.** Commercial use is allowed. Individuals and organizations generally need not publish private changes used internally. Network interaction without transferring a program copy generally does not trigger GPLv3 distribution obligations. Evaluate delivery of code to browsers separately.
- **Redistribution.** Copies of covered works may be sold. Preserve copyright, license and warranty notices and include the full terms. For a covered modification, mark changes and relevant dates and license the whole covered work under GPLv3. For non-source forms, provide corresponding source as specified in section 6. Some products also require installation information. See [GPLv3 sections 0, 2 and 4–6](https://spdx.org/licenses/GPL-3.0-only.html).
- **Project policy.** All platform code is free from this project. Third parties may charge for copies, support or hosting. This policy adds no restrictions to GPL and grants no rights to platform access or user data.
