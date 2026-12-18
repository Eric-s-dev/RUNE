[简体中文](browser-access.md) · **English** · [한국어](browser-access.ko.md)　·　[README](../README.en.md)

# Browser access evidence and host checks

2026-12-17 KST · [Offline walkthrough](browser.en.md) · [MCP settings reference](agents.en.md) · [Regions, app grants and API quotas](roadmap.md)

**Decision**　Public, nonpersonal excerpts supplied by a user with permission to store them can be processed offline. Visibility, a signed-in account, a supplied link or browser capability cannot establish permission for automation or commercial reuse. Stop if purpose or scope is unclear. Manual input also requires permission.

## Browser collection is disabled for all 11 platforms

Only public material was checked. No sign-ins, permission requests, account data, real collection tests or messages. Terms may vary by region. Unverified terms do not grant access.

| Platform and evidence | Verified scope and limits |
| --- | --- |
| [抖音 / Douyin](https://www.douyin.com/draft/douyin_agreement/douyin_agreement_user.html?id=6773906068725565448) | User terms 2.4 limit use and address prior written authorization. Section 5.1 restricts automated access, collection and processing. Public comments do not establish commercial permission. |
| [小红书 / Xiaohongshu](https://miniapp.xiaohongshu.com/doc/DC638403) | The indexed developer agreement for mini programs restricts obtaining or processing user data without consent in 4.4. The full text and [main site terms](https://pages.xiaohongshu.com/h5/terms) were not directly readable. Evidence is specific to mini programs. No approved extraction of posts or comments was established. |
| [微信 / Weixin](https://gat.hunan.gov.cn/gat/ztzl2/qfqz/202404/t20240402_33268115.html) | A Weixin Security Center notice reproduced by Hunan public security restricts plug-ins that interfere with Weixin and describes graduated sanctions. The [personal account rules](https://weixin.qq.com/cgi-bin/readtemplate?lang=zh_CN&t=page/agreement/personal-account-specification) could not be read directly. [Tencent Cloud customer support](https://cloud.tencent.com/document/product/679/88892) requires administrator authorization. It grants no personal chat, group or Moments access. |
| [快手 / Kuaishou](https://open.kuaishou.com/platform/protocol) | The indexed open platform agreement 4.4 restricts unauthorized software, automated tools and acquisition or reuse of data. This does not confer access elsewhere. |
| [TikTok · US](https://t.tiktok.com/legal/page/us/terms-of-service/en) | US terms restrict automated extraction, export and scraping, with an exception for written approval. Other regions require separate review. |
| [Facebook](https://about.fb.com/news/2021/04/how-we-combat-scraping/) | Meta describes restrictions on unapproved automation even for publicly visible information. The [collection terms](https://www.facebook.com/legal/automated_data_collection_terms) led to sign-in. Review stopped there. |
| [Instagram](https://about.fb.com/news/2020/11/combating-clone-sites/) | Meta documents enforcement against unapproved automated extraction of public profile information. This is enforcement context. The [current full terms](https://help.instagram.com/581066165581870) were not verified. |
| [Threads](https://developers.facebook.com/docs/threads/retrieve-and-manage-replies/) | The replies API requires applicable app permissions. The [supplemental terms](https://help.instagram.com/769983657850450) could not be verified directly. No browser collection permission was established. Other Meta terms cannot be assumed to apply. |
| [YouTube](https://www.youtube.com/t/terms) | The terms restrict automated access, with specific exceptions for conforming public search engines and prior written permission. This project has no such approval. |
| [X](https://x.com/en/tos) | Terms require available published interfaces and restrict scraping without express written permission and circumvention of technical limits, subject to applicable law. |
| [Reddit](https://redditinc.com/policies/user-agreement) | The user agreement limits access, search and collection. Conditional crawling under robots.txt is distinct from prior written consent for scraping. |

The [grant logic](../app/handoff.py) and [optional context menu](../browser/bounds.js) reject known primary domains and some aliases. The list cannot be exhaustive. Every other site still requires explicit permission. These controls cannot govern unrelated browser tools, external sessions or separate databases. No guarantee against account restrictions is possible.

## Browser hosts and tools

These are documented capabilities. No external browser agent read a live page. [Three isolated CLI checks](host-tests.en.md) covered only local MCP. A browser product name cannot establish plan eligibility, cost, MCP support or data handling.

| Official reference | Capability and remaining checks |
| --- | --- |
| [agent-browser](https://agent-browser.dev/commands) · [Security](https://agent-browser.dev/security) | The CLI documents text and URL commands. Domain allowlists, content boundaries and output caps can narrow scope. Full snapshots may exceed permission. No installation or execution. |
| [Codex app](https://openai.com/index/codex-for-almost-everything/) | OpenAI describes an in-app browser and page annotations. This does not establish access to the same page or selection from Codex CLI. |
| [Claude Code](https://code.claude.com/docs/en/chrome) | Anthropic documents Chrome extension integration. The vendor flow may pause for human login or verification. This project stops on such prompts and never reuses authenticated sessions. |
| [Cursor 2.0](https://cursor.com/changelog/2-0) | The release announcement covers an embedded browser, element selection and DOM handoff. DOM data may include unrelated information. Verify excerpt-only transfer. |
| [TRAE IDE · CN](https://docs.trae.cn/ide_browser-use) · [TraeWork](https://docs.trae.cn/work_browser-use) | The Chinese IDE documents its built-in browser and external Chrome integration with separate controls. The Chat agent cannot operate the browser. Test Work and international versions separately. |
| [WorkBuddy](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/WorkBuddy-Zero-Cost-Skill-Top-10/Agent-Browser) | The guide describes the Agent Browser skill from SkillHub. Installation, selection access and tool handoff remain unverified. The [desktop connector and coding tool](agents.en.md#tencent) transport documentation establishes neither browser access nor permission to use page content. |
| [Qoder IDE](https://docs.qoder.com/user-guide/chat/browser-agent) · [Qoder](https://docs.qoder.com/qoder/browser) | Agent Mode documents browser operations. A separate guide covers the built-in browser. Single-section access across editions and CLI is unverified. |
| [Coder Agents](https://coder.com/docs/coder-agents/tools) · [MCP](https://coder.com/docs/coder-agents/bring-your-own-mcp-servers) | This is distinct from Qoder. The docs cover workspace tools and bring-your-own MCP. No general selection bridge was confirmed. |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/browser-use.zh.md) | The project documents `dsh-browser-use` with explicitly enabled experimental providers targeting Chromium initially. Neither installation nor runtime was verified. |

## Background browser candidates and provenance

- [Aside](https://docs.aside.com/help/how-aside-works) describes background tasks and observable activity. [Developer interfaces](https://docs.aside.com/help/developers) include CLI, MCP and REPL. Static checks linked an older signed CLI to the local skill. Its original download channel and corresponding historical artifact checksum were not verified, so it was not launched. Existing sessions can expose signed-in state. Require an isolated fresh environment and specific source permissions.

- [ego(lite)](https://lite.ego.app/) is a possible name match. A [Space](https://www.egolite.ai/document/en/docs/space) can separate task tabs but may share login state. The macOS product uses a visible browser. Local installation, headless operation, closed-lid execution and RUNE integration are unverified.

- The [standalone WebKit check](title-bridge.en.md) is limited to a permanent EU procurement link. The single anonymous attempt on 2026-12-18 KST failed and no data was imported. No automation tests were made against the 11 social platforms.

## What was tested in the browser

Local WebKit exercised manual selection and fixed synthetic HTML. The optional extension follows Chrome documentation for [contextMenus](https://developer.chrome.com/docs/extensions/reference/api/contextMenus), [tabs](https://developer.chrome.com/docs/extensions/reference/api/tabs), [messaging](https://developer.chrome.com/docs/extensions/develop/concepts/messaging) and [worker lifetime](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/lifecycle). JavaScriptCore tests used synthetic events. Chrome permission prompts, menu behavior, worker shutdown timing and target platform compatibility remain unverified.

For a future integration, first use an isolated signed-out environment and an owned synthetic page. Record the version, plan, tool permissions, visible-section limits, refusal after stop, log redaction and data destinations. Verify that the page never sees credentials, tickets or tools and that redirects or access barriers end the task. If these conditions cannot be enforced, keep only permitted manual entry.
