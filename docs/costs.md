**简体中文** · [English](costs.en.md) · [한국어](costs.ko.md)　·　[README](../README.md)

# 免费使用与第三方费用

**RUNE 免费提供完整源码。** 工作台、CLI、MCP 服务器、Skill、业务配置和平台适配器均可自由获取。项目不收取按平台、按线索或按账号的费用，也不需要激活码。查看[源码仓库](https://github.com/Eric-s-dev/RUNE)。

## 如何在本机免费验证

按 [README](../README.md) 检查 Python 和 SQLite 环境，在仓库根目录运行下面一行。无需安装依赖、注册账号、配置宿主或提供凭据。该命令只向标准输出写入 JSON，不创建数据库。

<!-- example: costCheck -->
```sh
python3 -I -S -B run.py sources
```

查看顶层 `network: false`、`connected: []` 和 `access`。通过 MCP 调用同名只读工具也会看到同一组字段。指定任何已有本地契约时，结果中的项目政策相同。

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

已有电脑上直接运行[本地演示](../README.md)，就能完成导入、规则评分、去重、审核和导出。仅用本机回环地址打开工作台。程序不会调用模型、读取订阅密钥、自动改用付费 API 或开通云资源。电脑、电力、网络和你已订阅的工具仍按自己的安排计费。

## 各平台接入前要核对什么

2026-12-17 KST 核对公开资料。下表列的是候选路径，当前 **11 个平台、15 个离线契约、0 个真实连接**。第一列链接到地区、配额、隔离和未验证项。只要价格、业务用途或地区资格没有确认，就保留未知，切勿按免费或已获批做预算。

| 渠道与详细依据 | 第三方访问前提 | 第三方费用或配额 |
| --- | --- | --- |
| [小红书](roadmap.md#xiaohongshu) | 商家接收用户发给自有小程序的[客服消息](https://miniapp.xiaohongshu.com/doc/DC897608)。需开通并配置服务器。 | 消息费率未核实。另核算回调服务器。 |
| [抖音](roadmap.md#douyin) | 自有小程序须申请[视频评论能力](https://developer.open-douyin.com/docs/resource/zh-CN/mini-app/develop/server/basic-abilities/video-id-convert/video-review-data/comment-list)，并取得用户的 `ma.item.comment` 授权。 | 价格和实际剩余额度未核实。 |
| [微信](roadmap.md#wechat) | 本项目参考的是[腾讯云联络中心](https://cloud.tencent.com/document/product/679/88892)的管理员授权路径。只讨论该中间服务。 | 其[会话回调](https://cloud.tencent.com/document/product/679/116644)要求智能客服高级版或有效的高级版试用。 |
| [快手](roadmap.md#kuaishou) | 区分自有表单和[作品目录授权](https://open.kuaishou.com/platformDocs/other/commonProblem)。[主页挂载](https://open.kuaishou.com/docs/develop/functionAccessGuide/profileMount)另有准入和用途限制。 | 两条路径的实际费用均未核实。 |
| [TikTok](roadmap.md#tiktok) | [表单映射](https://ads.tiktok.com/resources/help/article/how-to-set-up-one-click-crm-integration-for-google-sheets?redirected=2)需广告管理员和表格访问权。[作品目录](https://developers.tiktok.com/doc/tiktok-api-v2-video-list)另需 `video.list`。 | [广告预算](https://ads.tiktok.com/help/article/budget?lang=en)另计。[Sheets API](https://developers.google.com/workspace/sheets/api/limits)无额外费用，仍有配额。目录费率未核实。 |
| [Facebook](roadmap.md#facebook) | 读取[授权表单](https://developers.facebook.com/documentation/ads-commerce/marketing-api/guides/lead-ads/retrieving)需 `leads_retrieval` 等权限，另查主页与人员资格。 | [广告费](https://www.facebook.com/business/ads/pricing)单独核算。读取费率未核实。 |
| [Instagram](roadmap.md#instagram) | [专业账号](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/comment-moderation/)读取自有媒体评论，需相应权限和访问级别。 | 读取费率未核实。另行投放需核算广告费。 |
| [Threads](roadmap.md#threads) | 读取自有帖子的[回复](https://developers.facebook.com/docs/threads/retrieve-and-manage-replies/)需 `threads_basic` 和 `threads_read_replies`。 | 费率与实际可用额度未核实。 |
| [YouTube](roadmap.md#youtube) | 使用 [Google 项目凭据](https://developers.google.com/youtube/v3/getting-started)，涉及用户授权时还需 OAuth。 | `commentThreads.list` 每页 [1 个配额单位](https://developers.google.com/youtube/data/determine_quota_cost?hl=en)。这是限额计量，无货币含义。 |
| [X](roadmap.md#x) | 只考虑[获授权账号收到的提及](https://docs.x.com/x-api/users/get-mentions)，需对应读取权限。 | [按用量计费](https://docs.x.com/x-api/getting-started/pricing)。另查点数、预算及速率限制。 |
| [Reddit](roadmap.md#reddit) | [数据访问](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy)须先获批，商业用途须明确书面批准。 | [Data API 条款](https://redditinc.com/policies/data-api-terms)保留收费权。Devvit 事件需另核条款和费用。 |

外部服务费不会解锁项目功能。付款、网页可见或账户登录都不能代替用途授权。遇到登录、验证、拒绝、限流或授权不明时停止。项目不自动改走浏览器。参见[渠道演练](channels.md)和[浏览器权限](browser-access.md)。

## Agent、模型与托管

1. **Coding agent。** 连接 [MCP](agents.md) 不会替你开通订阅。宿主可能消耗套餐额度或将工具结果发送给外部模型。例如 [Codex 的用量限制](https://help.openai.com/en/articles/11369540-using-codex-with-your-chatgpt-plan)因计划而异。只在本机审核时直接开工作台或使用 CLI。
2. **模型 API。** 本地规则评分不使用模型。如果在项目外选用云模型，先确认供应商、数据去向和计费。例如 [ChatGPT 和 API 分开计费](https://help.openai.com/en/articles/9039756-billing-settings-in-chatgpt-vs-platform)，[模型价格](https://developers.openai.com/api/docs/pricing)可能按模型、输入和输出量变化。不要把订阅当作通用 API 额度。
3. **托管。** 当前不需要云主机。未来另设回调服务时，计算资源和流量可能产生[云服务费](https://aws.amazon.com/ec2/pricing/on-demand/)。另查存储、备份、域名和运维成本。请勿把本机工作台暴露到公网。

<a name="license"></a>

## 修改、分发与费用

[项目声明](../NOTICE)指定 `GPL-3.0-only`。[LICENSE](../LICENSE) 为 [GNU GPL 第 3 版英文原文](https://www.gnu.org/licenses/gpl-3.0.txt)。许可证末尾的示例属于通用说明。项目适用版本以项目声明为准。可在工作台页脚打开「开源许可」，也可在仓库根目录运行下列命令，先显示项目声明，再显示许可全文。

<!-- example: licenseCheck -->
```sh
python3 -I -S -B run.py license
```

- **内部使用。** 允许商业使用。个人或组织内部修改自用通常无需向公众公布修改。单纯网络交互且不转交程序副本，通常不会触发 GPLv3 的分发义务。向浏览器交付程序代码等情况需要另行判断。
- **再分发。** 受 GPL 约束的副本可以收费。保留版权、许可、无担保声明和协议全文。传递受约束的修改版时，注明修改及相关日期，按 GPLv3 授权整个受约束作品。传递非源码形式时，按第 6 条提供对应源码，某些产品还须提供安装信息。请参阅 [GPLv3 第 0、2、4 至 6 条](https://spdx.org/licenses/GPL-3.0-only.html)。
- **项目政策。** 本项目免费提供所有平台代码。第三方再分发、支持或托管可能收费。该政策没有在 GPL 上附加限制，也不授予平台访问权或用户数据使用权。
