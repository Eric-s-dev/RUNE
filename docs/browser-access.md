**简体中文** · [English](browser-access.en.md) · [한국어](browser-access.ko.md)　·　[README](../README.md)

# 网页访问依据与宿主核对

2026-12-17 KST · [离线操作](browser.md) · [MCP 配置参考](agents.md) · [各地区、应用权限与接口额度](roadmap.md)

**结论**　用户主动交给工作台且有权保存的公开、非个人片段，可以离线处理。页面可见、账号已登录、用户给了链接、浏览器具备读取功能，都不能单独证明可以自动读取或商业再利用。遇到用途或范围不明时停止，手动粘贴也需要许可。

## 11 个平台的浏览器路径均关闭

核对范围限公开资料。没有登入平台、申请权限、加载账号数据、测试真实采集或发送消息。下表不推定所有地区条款相同。未能核实的条款不构成授权。

| 平台与依据 | 本次能确认的范围与限制 |
| --- | --- |
| [抖音 / Douyin](https://www.douyin.com/draft/douyin_agreement/douyin_agreement_user.html?id=6773906068725565448) | 用户协议 2.4 对非商业使用和事先书面授权作出限制，5.1 明确涉及自动接入、收集与处理。看得到公开评论也不能推定商业采集获准。 |
| [小红书 / Xiaohongshu](https://miniapp.xiaohongshu.com/doc/DC638403) | 官方小程序开发者协议的公开索引第 4.4 条限制未经同意获取或处理用户数据。全文和[主站用户协议](https://pages.xiaohongshu.com/h5/terms)本次未能直读。此证据仅涵盖小程序场景，未核准笔记或评论抓取。 |
| [微信 / Weixin](https://gat.hunan.gov.cn/gat/ztzl2/qfqz/202404/t20240402_33268115.html) | 湖南省公安厅转载的微信安全中心公告明确限制外挂并提及分级处理。[个人帐号规范原页](https://weixin.qq.com/cgi-bin/readtemplate?lang=zh_CN&t=page/agreement/personal-account-specification)未直读。[腾讯云客服](https://cloud.tencent.com/document/product/679/88892)依赖管理员授权，不能据此访问个人号、群或朋友圈。 |
| [快手 / Kuaishou](https://open.kuaishou.com/platform/protocol) | 开放平台协议公开索引第 4.4 条限制未获许可的程序、自动化工具及数据取得和使用。不能由此推断对其他入口的许可。 |
| [TikTok · US](https://t.tiktok.com/legal/page/us/terms-of-service/en) | 美国条款限制自动提取、导出和抓取，有书面批准例外。其他地区适用的条款与授权需另核。 |
| [Facebook](https://about.fb.com/news/2021/04/how-we-combat-scraping/) | Meta 公开说明限制未经许可的自动收集，包括普通人可见的信息。[自动收集条款](https://www.facebook.com/legal/automated_data_collection_terms)跳转登录页，未继续。 |
| [Instagram](https://about.fb.com/news/2020/11/combating-clone-sites/) | Meta 公告记录针对未经许可自动采集公开资料的行动。它提供执法背景，未核实[当前完整条款](https://help.instagram.com/581066165581870)。 |
| [Threads](https://developers.facebook.com/docs/threads/retrieve-and-manage-replies/) | 回复接口需要相应应用权限。[补充条款入口](https://help.instagram.com/769983657850450)未直接核实。没有浏览器采集许可证据，不能套用其他 Meta 产品的条款。 |
| [YouTube](https://www.youtube.com/t/terms) | 服务条款对自动访问设限，列出公共搜索引擎按规则访问及事先书面许可例外。本工具没有取得这些许可。 |
| [X](https://x.com/en/tos) | 条款要求通过现有公开接口使用，并对未经明示书面许可的抓取和规避技术限制设限，适用法律另有要求的情形另核。 |
| [Reddit](https://redditinc.com/policies/user-agreement) | 用户协议限制访问、搜索和收集。按 robots.txt 有条件爬行的范围与抓取数据所需的事先书面同意不同。 |

[授权逻辑](../app/handoff.py)和[可选右键入口](../browser/bounds.js)拒绝这些平台的已知主域和部分别名。清单无法枚举所有域名。未列入清单的站点仍需逐个取得明确许可。对已有浏览器的其他工具、外部会话或其他数据库没有控制权。不能保证零封禁。

## 浏览器宿主与工具

以下均为文档能力。外部浏览器代理的真实网页读取为 0。[三款 CLI 隔离检查](host-tests.md)只涉及本地 MCP。无法由浏览器产品名称推断计划、费用、MCP 支持或敏感数据处理。

| 官方资料 | 能力与待验证项 |
| --- | --- |
| [agent-browser](https://agent-browser.dev/commands) · [Security](https://agent-browser.dev/security) | CLI 提供页面文本、URL 等读取命令。域名白名单、内容边界和输出长度能缩小范围。完整快照可能超出许可。未安装或运行。 |
| [Codex app](https://openai.com/index/codex-for-almost-everything/) | 官方介绍应用内浏览器和页面批注。不能据此推断 Codex CLI 可读取同一页面或选区。 |
| [Claude Code](https://code.claude.com/docs/en/chrome) | 厂商提供 Chrome 扩展集成。官方流程可能等待用户完成登录或验证。本项目在出现提示时终止，也不借用已登录会话。 |
| [Cursor 2.0](https://cursor.com/changelog/2-0) | 版本公告介绍内嵌浏览器、元素选择和 DOM 转交给 agent。整段 DOM 可能含无关数据，需验证能否只交出获准选文。 |
| [TRAE IDE · CN](https://docs.trae.cn/ide_browser-use) · [TraeWork](https://docs.trae.cn/work_browser-use) | 中国版 IDE 可用内置浏览器或外部 Chrome 扩展，需启用相应控制，Chat 智能体不能操作。工作版与海外版本另验。 |
| [WorkBuddy](https://www.workbuddy.cn/docs/workbuddy/From-Beginner-to-Expert-Guide/WorkBuddy-Zero-Cost-Skill-Top-10/Agent-Browser) | 指南介绍来自 SkillHub 的 Agent Browser 技能。技能安装状态、选区访问及工具交接均未验证。[桌面连接器和编程工具](agents.md#tencent)的传输说明不能证明浏览器能读取或获准使用页面内容。 |
| [Qoder IDE](https://docs.qoder.com/user-guide/chat/browser-agent) · [Qoder](https://docs.qoder.com/qoder/browser) | Agent 模式有浏览器能力，另有内置浏览器文档。未验证 CLI 与各版本能否只读一个可见区域。 |
| [Coder Agents](https://coder.com/docs/coder-agents/tools) · [MCP](https://coder.com/docs/coder-agents/bring-your-own-mcp-servers) | 与 Qoder 分开核实。文档覆盖工作区工具和自带 MCP，未确认通用浏览器选文桥。 |
| [DeepSeek Harness](https://github.com/deepseek-ai/deepseek-harness/blob/master/docs/subsystems/browser-use.zh.md) | 官方仓库说明 `dsh-browser-use` 需要显式启用实验性提供方，初始引擎为 Chromium。未安装，未验证当前环境。 |

## 后台浏览器候选与来源

- [Aside 官方文档](https://docs.aside.com/help/how-aside-works)介绍后台任务和可观察的活动面板，[开发者接口](https://docs.aside.com/help/developers)包含 CLI、MCP 和 REPL。核验过一份旧版签名 CLI 与本机技能的静态对应关系。无法确定原始下载渠道及对应的历史制品校验值，因此未执行。使用已有会话可能暴露登录状态，需要独立空白环境和来源明确的授权。

- [ego(lite)](https://lite.ego.app/) 是名称相近的候选。其 [Space](https://www.egolite.ai/document/en/docs/space) 可以分开任务标签页，但可能共享登录。macOS 版使用有界面浏览器。没有确认本机安装、无头运行、关盖后继续或与 RUNE 联调成功。

- [独立的 WebKit 标题核对](title-bridge.md)只针对欧盟采购固定链接。2026-12-18 KST 的一次匿名尝试未通过，未导入数据。没有对上面 11 个社交平台进行自动化测试。

## 浏览器自身的验证边界

本机 WebKit 实测了手动选文和固定合成 HTML。可选扩展依据 Chrome 的 [contextMenus](https://developer.chrome.com/docs/extensions/reference/api/contextMenus)、[tabs](https://developer.chrome.com/docs/extensions/reference/api/tabs)、[消息传递](https://developer.chrome.com/docs/extensions/develop/concepts/messaging)和[工作进程生命周期](https://developer.chrome.com/docs/extensions/develop/concepts/service-workers/lifecycle)。测试使用 JavaScriptCore 合成事件。Chrome 权限提示、菜单行为、工作进程退出时序和目标平台兼容性均未实测。

将来接入时，在无账号的独立环境中先用自有合成页面逐宿主验证。记录具体版本、计划、工具权限、可见区域读取、停止后拒绝入库、审计脱敏和数据去向。必须能禁止页面接触凭据、票据与工具，能在跳转或访问限制出现时立即停止。做不到这些时只保留经许可的手动入口。
