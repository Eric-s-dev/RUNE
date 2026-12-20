# 渠道证据、权限与接入路线

**基线 2026-12-16 · 2026-12-18 复核小红书、微信回调和三条表单路径** · [中文操作](channels.md) · [English](channels.en.md) · [한국어](channels.ko.md) · [验收](acceptance.md#zh)

11 个平台，15 条本地契约，线上连接 **0**。本页解释每条路径从哪里取得数据，哪些条件仍未满足。只有平台公开说明和合成响应可供核对。没有登录后台、申请权限、验证配额、读取真实记录或开启投放。页面没有列出地区或限额时，按未知处理。平台对客户所在地区、开发者注册地、广告投放地和数据存放地可能有不同要求。

| 场景 | 默认样例 | 使用边界 |
| --- | --- | --- |
| 主动提交 | 快手自有小程序、TikTok 映射表、Facebook 表单 | 先核实表单、字段、使用目的及保留期。用户提交不等于同意营销 |
| 主动咨询 | 小红书商家小程序、腾讯云托管的三种微信客服渠道 | 限用户发起的文本。生产端验签、解密、重放保护与账户归属未接入 |
| 评论 / 回复 | 抖音授权作品、Instagram 自有媒体、Threads 自有帖子 | 互动仅作为待审上下文，不能直接算有效客户 |
| 目录 | 快手和 TikTok 的 `authorized_videos` | 只校验作品条目，不能从评论数推出咨询量 |
| 隔离 | YouTube、X、Reddit | 仅验证响应形状与错误。无外部正文输出、落库、合并、个人评分或外联 |

**阅读方法**　下文每项的“本地”指 [适配器](../app/adapters/__init__.py) 处理手工构造的协议样例。请求计划不含鉴权信息，不会发出。文档中的频率、页长、数据保存期、事件重投和本地测试上限分别计量。实际账户权利与剩余额度全都未知。标明“索引”的页面只核到了官方页面的公开搜索文本，准备生产接入前需重读原文。

**所有适配器的项目代码均免费。** [费用与权限](costs.md)区分第三方用量、广告、套餐与基础设施。隔离和待接入均属权限或实现边界，没有付费解锁入口。

## 中国平台

<a name="xiaohongshu"></a>
### 小红书

- **可核实的入口**　用户在自有小程序中向商家客服发消息。[接收消息与发送消息](https://miniapp.xiaohongshu.com/doc/DC897608)和[消息推送](https://miniapp.xiaohongshu.com/doc/DC577113)说明商家配置服务器、校验参数和加解密的前提。本次核对两篇全文。回调地址的 GET 挑战与加密的 POST 事件分开。[加解密链接](https://miniapp.xiaohongshu.com/doc/DC591932)描述基于用户会话密钥的开放数据，无法直接证明客服推送的完整解密流程。只用固定非秘密样例练习地址校验。回复超时 5 秒可触发重试，文档写明总共重试三次。入站事件每分钟额度未知。
- **地区与主体**　[认证规范](https://miniapp.xiaohongshu.com/doc/DC356986)索引列有中国境内主体条件，也出现境外签字要求。[开发者协议](https://miniapp.xiaohongshu.com/doc/DC638403)索引另提境外签约主体。境外企业能否开通特定行业小程序与客服推送仍待平台确认。
- **本地**　`inbound_consultation` 解析明文阶段的 `MsgType=text`，核对 `ToAppId`，按 `MsgId` 去重，按秒处理 `CreateTime`。只提取 `Content`，不保存发送者编号。拒绝密文、图片、错商家和冲突重投。没有运行回调服务器。
- **待接入**　[聚光投放资料](https://ad.xiaohongshu.com/next_help/docs/7ca75785819462dc4e37003f69bd837c)提供另一条自有投放方向，`inbound_form` 所需权限和线索响应未核清。未核到任意笔记、全站评论搜索或主动私信的获客许可。

<a name="douyin"></a>
### 抖音

- **权限**　[小程序能力](https://developer.open-douyin.com/docs/resource/zh-CN/mini-app/introduction/capabilities)、[用户授权](https://developer.open-douyin.com/docs/resource/zh-CN/mini-app/develop/api/open-interface/authorization/tt-show-douyin-open-auth)与[评论列表](https://developer.open-douyin.com/docs/resource/zh-CN/mini-app/develop/server/basic-abilities/video-id-convert/video-review-data/comment-list)要求申请能力、获得 `ma.item.comment` 授权并使用用户令牌、用户标识和转换后的作品 ID。品牌经营授权与用户授权需要分别核实。
- **地区与配额**　[主体 FAQ](https://developer.open-douyin.com/docs/resource/zh-CN/developer/join/issues)提到中国及海外地区的合格主体，同时对私立医疗等类别设有试点限制。入驻不代表某项接口已开通。每页 1–50，未查明固定日额度和 QPS。错误码 `28003017` 表示额度耗尽。
- **本地**　`authorized_video_comments` 以 URL 表中的 `/api/apps/v1/item/list_comment/` 建模。官方示例另写 `item_bc/list_comment`，需平台确认。单独编码 `item_id`，起始游标 0，依次检查 `err_no`、`data.extra` 和 `data.data.list`。删除作者字段，保留评论编号、正文与秒级时间。没有尝试备用地址。
- **待接入**　[搜索产品](https://developer.open-douyin.com/product/search)与[实验接口](https://developer.open-douyin.com/docs/resource/zh-CN/dop/ability/search-management/item-search)的开放描述存在差异。未核准任意竞品评论监控、全网搜索或 `inbound_form`。

<a name="wechat"></a>
### 微信

- **经授权的中间服务**　腾讯云联络中心（TCCC）的[微信客服接入](https://cloud.tencent.com/document/product/679/88892)需要企业微信管理员授权，授权可能改变原有客服管理方式。[公众号或小程序接入](https://cloud.tencent.com/document/product/679/76165)需要对应管理员授权。[会话事件回调](https://cloud.tencent.com/document/product/679/116644)限智能客服高级版或有效期内的相应试用，需配置回调并核对应用身份。未查到统一国家清单、回调日限额或每秒限额。
- **本地**　`wechat_customer_service`、`official_account_inbox`、`mini_program_inbox` 分开绑定渠道。校验合成的 `SdkAppid`、`CallbackCommand`、客服号与渠道。仅接受 `ChatBot.UserSendMsg` 和 `Human.UserSendMsg` 的 `TIMTextElem`，时间按毫秒。其他事件、主动联系或无法确认方向时拒绝。按 `MsgKey` 去重。[IM 安全说明](https://cloud.tencent.com/document/product/269/1522)的签名输入是令牌和秒级时间，不能单独确认正文或编号。已用合成数据演练 60 秒时间窗与 `RequestID` 冲突。真实回调的通道身份、完整性、重试语义和持久去重尚未验证。
- **未验证**　[公众号直连接收](https://developers.weixin.qq.com/doc/offiaccount/Message_Management/Receiving_standard_messages.html)和[企业微信客服读取](https://developer.work.weixin.qq.com/document/path/94670)本次未能读取原文，TCCC 证据只适用于该中间服务。个人号、群聊、朋友圈、会话存档、自动好友申请和发送均未接入。

<a name="kuaishou"></a>
### 快手

- **自有表单**　[注册与认证](https://open.kuaishou.com/docs/introduction/quickStartGuide/registrationProcess/login)需要提交主体等资料。[主页挂载规则](https://open.kuaishou.com/docs/develop/functionAccessGuide/profileMount)列出内测白名单、审核、用户主动操作、禁止单纯收集线索和站外引流等要求。这些是该挂载入口的约束。地区清单及业务后端额度未知。
- **本地**　`miniapp_submit` 按[表单组件](https://open.kuaishou.com/docs/develop/components/form/form.html)的 `bindsubmit` 和 `detail.value` 解析主动提交。两个字段名由示例商家设定。它是客户端表单事件，未提供广告主服务器线索查询或线上传输。磁力引擎的 `inbound_form` 仍待确认。
- **目录**　[查询视频](https://open.kuaishou.com/platformDocs/openAbility/contentManagement/searchForVideos.html)与[权限 FAQ](https://open.kuaishou.com/platformDocs/other/commonProblem)要求应用能力获批、用户授权 `user_video_info`。`authorized_videos` 校验 `result=1`、`video_list`，取最早创建作品的 `photo_id` 作为下一次查询候选。首请求不传游标。默认 20、每页最多 200。未确认日限额、QPS 或完整地区清单。没有读取评论或将评论数作为客户数。

## 国际平台

<a name="tiktok"></a>
### TikTok

同一品牌下有三条不同的路径，权限和计数不能互套。

1. **广告即时表单 → 指定工作表**　[TikTok 官方集成说明](https://ads.tiktok.com/resources/help/article/how-to-set-up-one-click-crm-integration-for-google-sheets?redirected=2)要求已创建的 Instant Form、Ads Manager 管理员、Google Drive 访问与目标表格编辑权。可把表单问题映射到自选列。当前没有创建表格、连接账户、测试投递或回传信号。广告市场、账户和行业的开通情况未知。
2. **已验证企业号线索**　[企业号获客条件](https://ads.tiktok.com/help/article/set-up-lead-generation-from-business-account?lang=en)包括通过验证、18 岁及以上、应用 25.9.0 或更新，以及合格注册地。[线索下载说明](https://ads.tiktok.com/resources/help/article/manage-and-download-collected-leads-from-lead-generation?lang=en)限定电脑浏览器，[FAQ](https://ads.tiktok.com/resources/help/article/lead-generation-faq?lang=en)说明采集后可用 90 天。这个期限不代表调用额度或本地保留许可。`business_lead_export` 和[商业 API 线索详情](https://business-api.tiktok.com/portal/docs/get-an-instant-form-lead-or-a-direct-message-lead/v1.3)缺少经核实的完整响应与细分权限，未实现。
3. **公开作品目录**　[Display API 入门](https://developers.tiktok.com/docs/en/display-api-get-started)列出 Login Kit、TikTok API 审批与初始化授权。单独的[作品列表](https://developers.tiktok.com/doc/tiktok-api-v2-video-list)端点要求 `video.list`。本地采用指南中的保守前提，额外记录 `user.info.basic`。`authorized_videos` 规划只读 POST，默认每页 10、最多 20。按[视频对象](https://developers.tiktok.com/doc/tiktok-api-v2-video-object)处理秒级创建时间，游标单位为毫秒。[速率限制](https://developers.tiktok.com/docs/en/tiktok-api-v2-rate-limit/)为该端点滑动一分钟默认 600 次。验证[错误码](https://developers.tiktok.com/doc/tiktok-api-v2-error-handling)，不读取互动者。[研究工具](https://developers.tiktok.com/doc/research-api-faq)不向商业用户提供这条获客途径。

**企业号获客的注册地**　依上述企业号页面按 ISO 地区代码整理，包含韩国。该表不可作为广告即时表单、商业 API 或 Display API 的准入清单。

| 组别 | 页面列出的注册地 |
| --- | --- |
| 北美 | CA、US |
| 欧洲及以色列 | AT、BE、BG、HR、CY、CZ、DK、EE、DE、FI、FR、GR、HU、IE、IL、IT、LV、LT、LU、NL、NO、PL、PT、RO、SI、SK、ES、SE、GB |
| 拉美 | AR、BR、CO、MX、PE |
| 亚太 | AU、KH、ID、JP、MY、NZ、PK、PH、SG、KR、TW、TH、VN |

**本地实现的表单路径**　`mapped_form_sheet` 仅对已映射后的 [Google Sheets values.get](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets.values/get) 建模，核对 [ValueRange](https://developers.google.com/workspace/sheets/api/reference/rest/v4/spreadsheets.values) 的行方向、固定范围 `Inbound!A1:B21` 和两列自定义表头。一次只验证这个窗口。无法从单份表格响应证明上游来源、是否缺行或是否存在第 22 行。未来需用专用文件和独立授权，Google 的[读取权限](https://developers.google.com/workspace/sheets/api/scopes)不能按单个标签页隔离。[Sheets 读取限额](https://developers.google.com/workspace/sheets/api/limits)默认每项目每分钟 300 次、每用户每项目每分钟 60 次。TikTok 上游同步额度未知。

<a name="facebook"></a>
### Facebook

- **权限**　[Meta 表单读取指南](https://developers.facebook.com/documentation/ads-commerce/marketing-api/guides/lead-ads/retrieving)要求 `leads_retrieval`。完整线索与广告层数据还列有 `ads_management`、`pages_read_engagement`、`pages_show_list`、`pages_manage_ads`，及能在广告账户与主页投放的人员所申请的主页或用户令牌。自定义线索访问管理器还会限制人员或 CRM 权限。订阅事件另涉及 `pages_manage_metadata`。本地用完整集合做保守断言，实际生产最小权限需按目标字段复核。
- **地区与配额**　该指南按主页计算 24 小时调用额度，公式为 200 × 24 × 该主页近 90 天产生的线索数。未核实具体投放市场、行业、主页资格或额度余量。
- **本地**　`form_leads` 规划 `GET /v27.0/{form_id}/leads`，复核 `form_id`，只选自定义问题 `service_request` 的回答。缺该题跳过，同题多次定义报错。`field_data` 可能含姓名、电话与邮件，不能在外部诊断、日志和收件回执中回显。没有提交广告、申请表单或调用 CRM。

<a name="instagram"></a>
### Instagram

[独立命令](connect-instagram.md)支持自有媒体互动审核，待实测。

- **权限**　采用 [Instagram Login](https://developers.facebook.com/docs/instagram-platform/instagram-api-with-instagram-login/comment-moderation/) 的专业账号路径，令牌需覆盖 `instagram_business_basic` 与 `instagram_business_manage_comments`。管理者自有或管理且已加入应用的账号可走 Standard Access，服务外部专业账号需要 Advanced Access。其他登录方式的授权名称不能混用。
- **地区与配额**　[媒体评论](https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-media/comments)每次最多 50 条，仅顶层，不能按时间戳过滤。[平台限流](https://developers.facebook.com/docs/graph-api/overview/rate-limiting/)的非消息接口按应用和应用用户组合，滚动 24 小时为 4800 × 过去 24 小时展示次数。未查到该接口完整地区清单。应用审批、媒体归属、广告关联限制和实际额度均未核实。
- **本地**　`owned_media_comments` 按 `graph.instagram.com` 的 `/{media_id}/comments` 解析 `id,text,timestamp`，不取用户名或子回复。响应可能不回显媒体 ID，生产时还要校验发起请求的授权上下文。

<a name="threads"></a>
### Threads

- **权限与范围**　[回复权限](https://developers.facebook.com/docs/threads/retrieve-and-manage-replies/)要求 `threads_basic` 和 `threads_read_replies`。[帖子回复与会话](https://developers.facebook.com/documentation/threads/retrieve-and-manage-replies/replies-and-conversations)直接列出了 `/{thread_id}/replies` 的顶层回复查询。[字段文档](https://developers.facebook.com/documentation/threads/retrieve-and-manage-replies/retrieve-replies)中的 `/me/replies` 返回本人写的回复，不能用来替代收到的回复。
- **地区与配额**　[Threads 概览](https://developers.facebook.com/docs/threads/overview/)列明应用与应用用户组合的滚动 24 小时额度为 4800 × 过去 24 小时展示次数，还有 CPU 与总耗时约束。每日 1000 条是回复发布额度。未核实地区、应用审核与读权限的实际额度。
- **本地**　`owned_post_replies` 同时校验根帖、直接父帖与所有权，丢弃本人的回复和无文字条目。官方帖子回复页列出了所选字段。尚未核对真实返回形状，缺失所有权标记时保守拒绝。三种 Meta 路径按[游标说明](https://developers.facebook.com/docs/graph-api/results/)只读 `after`，需要 `next` 同时存在，绝不访问响应 URL。按[错误处理](https://developers.facebook.com/docs/graph-api/guides/error-handling/)区分权限、限流和应用阻断。

<a name="youtube"></a>
### YouTube

- **权限与范围**　[commentThreads.list](https://developers.google.com/youtube/data/reference/rest/v3/commentThreads/list)允许对指定公开视频的公开已发布评论使用 Google 项目 API key。授权请求另列 `youtube.force-ssl`。[独立命令](connect-youtube.md)仅核对公开视频状态，未实测。`postId` 社区帖子路径处于受限试点，未纳入。
- **地区与配额**　该视频查询每页 1–100，默认 20。[配额表](https://developers.google.com/youtube/data/determine_quota_cost?hl=en)列出每页 1 单位。除另列的搜索和上传外，默认项目共用每日 10,000 单位，太平洋时间午夜重置。实际配额、地区和视频是否允许评论需另核实。
- **本地隔离**　`comment_view` 只校验 [指定视频的顶层评论](https://developers.google.com/youtube/v3/docs/commentThreads)与[纯文本和发布时间](https://developers.google.com/youtube/v3/docs/comments)，忽略回复，处理 `nextPageToken` 和[额度错误](https://developers.google.com/youtube/data/reference/rest/v3/errors)。[开发者政策指南](https://developers.google.com/youtube/terms/developer-policies-guide)对聚合和衍生指标有明确限制。不得据此把评论并入跨平台营销名单。

<a name="x"></a>
### X

- **权限**　[提及时间线](https://docs.x.com/x-api/users/get-mentions)支持 OAuth 2.0 用户令牌及 `tweet.read`、`users.read`。本设计仅考虑授权主体自己的提及，排除任意账号监测、私信和全站搜索。
- **地区与配额**　[限速表](https://docs.x.com/x-api/fundamentals/rate-limits)列出 `GET /2/users/{id}/mentions` 的应用级 450 次/15 分钟、用户级 300 次/15 分钟。两者不可相加。页长 5–100。[按用量计费](https://docs.x.com/x-api/getting-started/pricing)另需核实额度、预算和产品资格。未核到完整地区清单，未产生付费调用。
- **本地隔离**　`own_mentions` 校验 `result_count`、`next_token`、文本与时间。即使 HTTP 成功，出现部分错误也拒绝整批。[平台外匹配限制](https://docs.x.com/developer-terms/more-on-restricted-use-cases)对同意和可合理预期的用途有专门规定。此项目保守禁用身份关联、个人画像与营销触达。

<a name="reddit"></a>
### Reddit

- **权限与用途**　[Responsible Builder Policy](https://support.reddithelp.com/hc/en-us/articles/42728983564564-Responsible-Builder-Policy)要求事先获批。商业使用需要明确书面同意，[开发平台说明](https://support.reddithelp.com/hc/en-us/articles/14945211791892-Developer-Platform-Accessing-Reddit-Data)要求签约。[Devvit 规则](https://developers.reddit.com/docs/devvit_rules)还涉及外部导流、受限行业、删除传播和应用审核。不能把社区安装等同于获客用途批准。
- **地区与配额**　未查到此 Devvit 事件的完整地区清单或事件配额。[Data API Wiki](https://support.reddithelp.com/hc/en-us/articles/16160319875092-Reddit-Data-API-Wiki)的每 OAuth 客户端 100 次/分钟按约 10 分钟窗口平均，仅适用于符合免费条件的 Data API 使用。它不能推导出商用额度或 Devvit 事件限制。
- **本地隔离**　`community_comment_event` 根据[触发事件目录](https://developers.reddit.com/docs/capabilities/server/trigger-events)和[迁移指南](https://developers.reddit.com/docs/guides/migrate/public-api/basics)校验安装社区上下文、限定帖和评论。只接受经过平台安全检查阶段的 `CommentCreate` 事件形状，拒绝 `CommentSubmit`。缺少可选的评论快照也停止解析。本地没有运行 Devvit、部署触发器或读取任何帖子。

## 下一步与停止条件

1. **先审业务场景**　优先验证用户主动提交的自有表单和客服询问，分别核实业务目的、授权文案、行业、注册地、数据流向和撤回方式。为 GEO 和物流分别保留有效、模糊、重复与明确拒绝样本。不得用询价词代替用户同意。已有[本机表单导入与撤回练习](intake.md#desk)和[客服工单修订与重审](support.md#demo)，逐次确认后写入，限制仅在当前库的任务、输入类型、来源和编号范围内生效。同编号的表单和工单须分别撤回。尚未接收线上回调，未验证实际授权、撤销传递或数据删除。
2. **再审生产读取**　获准后才设计真实传输。授权记录要绑定平台、应用、受控账户、资源、字段、有效期、地区、用途和配额，支持失效与撤销。密钥与模型隔离。回调校验来源、签名、时间窗、重放和解密。就地最小化数据，原始返回不入日志。仅在存储成功后推进游标。上线前验证隔离、删除、到期清理、速率预算及错误停机。不得在受限时切换网页采集。
3. **单独评估组织采购需求**　[欧盟 TED 公告搜索](https://docs.ted.europa.eu/api/latest/search.html)另有公开再利用说明。已实现[离线 eForms 标题导入](open-data.md)，仅用自制合成 XML 验证。在线交互文档遇人机验证即停止。独立的[分类查询工具](ted-search.md)已有一次线上响应，停在本地分类校验，未导入。
4. **保留人工边界**　当期不进行账户登录、购买额度、真实查询、SDK 安装、投放、发送或发布。对任何主动联系另行审查，审核通过只代表本地业务判断。不得承诺无风控、无封禁、分钟级发现或成交效果。

## RSS / Atom 工程预留

目前 `feed-file` 只接收已获许可的本地 XML，`feed` 与网络工作进程均固定返回 offline_build。尚未交付在线功能。代码中保留单次 HTTPS 读取实现，后续上线前要求操作者核对发布者允许自动访问及商业处理的范围、频率、站点规则和撤回办法。政策文件应仅由受信任操作者维护，包含来源别名到 task、精确 url、allow 和 basis 的映射。没有通配、跟随链接、重定向、环境代理、Cookie 或凭据传递。限制公网 IPv4、443、证书与主机名检查、地址固定、响应格式及大小、超时、每库同主机至少间隔 900 秒。发布者更严的限制优先。未验证真实 DNS/TLS、许可、时效或站点兼容，测试替身与回环服务不能构成上线证据。

## 已停止的步骤

首个公开源码版本 [v0.1.0](https://github.com/Eric-s-dev/RUNE/tree/v0.1.0) 已发布。当前 `0.2.0-dev.20261221` 为开发版，下载入口指向 `main`，未发布新版。REA 和 SDK 未安装。插件仅在隔离环境用本地来源验证。此前[本机三个 CLI 的隔离检查](host-tests.md)与本轮自有子进程验证分开记录。未改宿主设置、登录平台、索取凭据、收集真实线索、投放或发送消息。生产读取和下一版本的发布仍待独立审查及明确授权。

浏览器接入单独见[平台条款与宿主证据](browser-access.md)。现有 [选文与单页授权](browser.md) 不提升任何平台的接通状态，也不会在接口权限不足时回退到自动浏览。
