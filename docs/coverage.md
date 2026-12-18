**简体中文** · [English](coverage.en.md) · [한국어](coverage.ko.md)　·　[README](../README.md)

# RUNE 功能覆盖与验证范围

本版只验证合成资料在本机的处理。先运行[空库演示](../README.md#guided)，再查[验收记录](acceptance.md#zh)和[发布条件](milestones.md)。界面截图来自[自己的合成工作台](media/desk-zh.png)。

## 现在能做什么

| 状态 | 能力 | 验证范围 |
| --- | --- | --- |
| **已实现** | [导入与去重](guide.md#plan) | GEO、跨境物流和自定义地区与业务规则。CSV、JSON、手动选文、离线 RSS / Atom 和合成采购 XML。按任务去重，保留正文或上下文变化的版本。 |
| **已实现** | [本机表单与撤回](intake.md) | 上传或粘贴 CSV、TSV、JSON，预览和确认后写入。拒绝或撤回按任务、来源和编号隐藏所有版本。可另行[预览和清除](lifecycle.md)，旧副本仍可被读取。 |
| **已实现** | [客服工单修订](support.md) | 用合成摘要验证角色过滤、客户发言顺序、版本去重、替换后重审和撤回。需要操作者确认权限与完整性。未接入真实客服系统。 |
| **已实现** | [工作台与审核](../README.md#guided) | 查看来源、正文、词条与分项分数，批量通过、排除或退回待审。更改只写本地，原记录和审核历史保留。 |
| **已实现** | [导出](guide.md#export) | CLI 和工作台可跨页导出已通过记录的 JSON 或 CSV。MCP 单独授权后可返回限量 JSON。本页摘要可包含待审记录。摘要仍含摘录，不是匿名数据。 |
| **部分实现** | [工具与宿主](agents.md) | 已验证本机 CLI 和 MCP 标准输入输出。宿主配置示例与既往探测有独立标注。未安装 Skill、未打包插件，未验证跨套餐运行。 |
| **部分实现** | [浏览器输入](browser.md) | 用户主动提供选文、固定 HTML 单页演练、停止、限速和本地审计。真实 agent 浏览器适配留在路线图中。登录、权限、验证码或频率限制出现时应停止。 |
| **未接入** | [社交渠道](channels.md) | 11 个平台、15 个离线契约、0 个线上连接。请求与响应仅用本地合成数据测试，线上权限、地区、额度、费用、可用性和风控均待核实。 |
| **未实现** | 外联与平台监测 | 无账号登录、多账号运行、定时采集、通知、点赞、关注、评论、私信、加好友、预约或营销发送。审核通过也没有这些权限。 |

**[受限公开标题核对](title-bridge.md)**　可选的 macOS 工具。一次匿名实测返回 `access_denied`，0 条导入。只有回环合成样本成功。

[TED 公告分类检索](ted-search.md)提供独立请求预览与合成演示。一次线上响应在本地分类校验处停止，未导入。默认主程序不联网，独立工具仅在另行确认后请求一个公开结果。

## 参考场景逐项核对

以下 12 项沿用原始参考图的顺序，将功能需求与验证结果分开。只保留经过抽象的场景，未收录原图、私人对话、商业报价或账号资料。界面条数不能用于估算独立客户数量。

| 编号 | 参考功能 | 未验证范围 | RUNE 实现 |
| --- | --- | --- | --- |
| [P01](#p01) | 任务详情、审核数量、地区和触发词 | 来源发现、用户活跃度与独立人数 | **部分实现** · 可看规则、计数、证据和审核状态，按正文或昵称屏蔽。没有头像下载、平台任务运行状态或活跃度推断。 |
| [P02](#p02) | 按昵称、签名、地区、需求筛选，批量操作和下载 | 原界面的图标行为与输出格式 | **部分实现** · 四种筛选、输入热度、刷新、分页、批审和页面 JSON 均可用。另可导出通过记录。地区取自输入，无 IP 推断。 |
| [P03](#p03) | 抖音、小红书、快手的关键词和按作品查看需求 | 线上账号权限、时效和转化 | **部分实现** · 支持词表、起止时间和来源链接。三方只有合成契约回放。无账号、实时监测、自动互动或收费系统。 |
| [P04](#p04) | 时间范围、触发词、屏蔽词及排序 | 平台上的活动周期和采集频率 | **部分实现** · 可配置地区和词表，按发布时间筛选、排序。不推断用户活跃时间。 |
| [P05](#p05) | 需求、热度、地区、发布时间和来源链接 | 来源跳转、二维码和删除操作 | **部分实现** · 可查看证据、精确时间、热度、命中词和纯文本链接，手动复制。可退回或排除，CLI 可删除本库记录。无二维码或自动跳转，不保证物理擦除。 |
| [P06](#p06) | 跨地区、多来源的业务咨询 | 跨平台覆盖率和合作关系 | **部分实现** · 多语工作台和合成渠道样例。没有播放视频、连接平台或托管营销。 |
| [P07](#p07) | 按询价意图筛选和说明匹配原因 | 模型使用与外联机制 | **部分实现** · 可按规则解释询价和分数，有操作示例。没有自动联系、激活或销售授权系统。 |
| [P08](#p08) | 推荐、地址、价格等可配置的意图类别 | 购买概率与成本节省 | **部分实现** · 可替换业务词和意向词，展示需求证据。没有付费墙和效果测算。 |
| [P09](#p09) | 近期需求、关键词建议和人工跟进记录 | 实时性、回复率和转化率 | **部分实现** · 可筛时间，为新任务调整词表，保留审核备注。无私信、自动推荐和自动跟进。 |
| [P10](#p10) | 按地区与语言切换业务规则 | 地区支持范围、线上合同与计费 | **待核实** · 本版可配置地区、语言字段和行业，不用版本划分收费。无合同管理或续约验证。 |
| [P11](#p11) | 过滤、证据历史、预约和回访的边界 | CRM、合规证明和政策适用性 | **部分实现** · 可查原文和审核历史。无客户画像、预约、回访、外联和政策背书。 |
| [P12](#p12) | TikTok、Facebook、Instagram、YouTube 的来源格式、需求筛选和互动 | 线上权限、持续运行和获客成本 | **部分实现** · 四个渠道均有离线契约。作品目录和隔离样例不进入评分队列。没有 Cookie 登录、账户导入或自动互动。 |

## 对应测试

可从 [CLI 与工作台](../tests/check.py)、[合成契约](../tests/contracts.py)、[端到端导出](../tests/exports.py)和[手册实操](../tests/guides.py)查找下列用例。它们只验证本项目。用 `python3 -I -S -B verify.py --full` 运行全部用例。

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

## 不能从截图得出的结论

[公开资料与 REA 适用性分析](reference-analysis.md)说明证据范围。没有原产品可执行文件、服务端行为或业务结果的独立证据。未运行 REA。RUNE 按明确规则评分，未评估同义词泛化、跨语种准确率或转化概率。

X、Reddit 和 Threads 来自补充需求。详见[权限和配额](roadmap.md)、[浏览器限制](browser-access.md)、[本机停止与审计测试](../tests/browser.py)及[项目许可](../LICENSE)。平台限制可能随地区和时间变化。遇授权或风控要求立即停止，不保证账号不受限制。
