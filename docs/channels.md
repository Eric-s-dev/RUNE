**简体中文** · [English](channels.en.md) · [한국어](channels.ko.md)

# 平台契约实操

[广告线索表](intake.md#leads) · `intake --lead-sheet` · 仅用合成数据，未用真实平台导出验证。仅由用户确认许可，MCP 不读取文件路径。

广告账号按稳定来源隔离，汇总用 `summary sales` 或 `summary sales --group-by source --format csv`，计划来自表中已保存的字段。结果只反映本机可见表单的审核与当前跟进。禁止把小样本当成有效性证明。

广告表可直接拖入 XLSX。自家广告默认已有业务背景，空留言和客服备注须分开看。仅操作人可运行 `adopt-ads` 迁移或用 `writeback` 生成带电话的副本。不要把原表或副本交给 agent。审核不授权联系。 在列表点「生成带电话的表」，可选只写待联系。备注和计划名可搜索。请核对联系方式变化和缺少的已通过编号。 仅本机操作人可用 `--waiting-only` 和 `--lang zh|en|ko`。

仅由本人运行 `python3 -I -S -B run.py leads sales`。默认与插件共用目录，打开本次可导入、审核、跟进和导出的本地工作台，不改插件权限。未自动打开时复制终端地址。非交互示例 `python3 -I -S -B run.py leads sales --business geo --basis synthetic --source ads` 只用于合成练习。已有任务无需行业。真实许可依据请在终端输入。来源默认 `ads`，每个广告账号固定一个名称，避免编号碰撞、误去重或误撤回。广告表每次最多 5000 行。累计表按来源和编号更新，先核对差异。工作台默认勾选更新，CLI 确认时加 `--confirm-updates`。同一客户跨广告账号关联，拒绝联系会拦住关联电话。只有人能纠正客服备注造成的排除。 超过上限按日期分段下载，先处理拒绝与撤回。严格表单、工单和普通导入仍限 500 行。 新建时选“其他行业”或传 `--business other`，可在本地试词。CSV 引号错误的 `line` 是该条记录的起始行。混合状态页的两个审核选项均需选择。 在已有任务上用 `rescore TASK --add-topic WORD` 或 `--remove-topic WORD` 预览，先备份，确认后加 `--apply PLAN_ID`。

从仓库根目录运行。先按 [README](guide.md#preflight) 检查 Python 环境。所有步骤只用仓库自制样例或下面的虚构输入。没有 SDK、账户、安装或外部请求。

**边界**　程序能生成不带凭据的读取计划，解析多种协议形状，核对资源、时间与分页，按事件去重。没有发送请求、注册回调或验证真实授权。自制样例只能返回统计，无法导入任务。不要把真实响应、凭据、聊天记录或个人数据放进来。

**自有表单入口**　[`intake` 与撤回](intake.md#desk)处理人工提供、已获许可的非个人表格。`contract` 只检查合成平台响应，两个入口不能互相替代。`rune_form_web` 是操作者指定的本地来源，不计入已连接平台。渠道和宿主的离线检查分别见下文和[`doctor`](host-tests.md#doctor)。

**客服摘要入口**　[工单导入](support.md#file)将人工整理的非个人多轮询问按版本合并，识别 `customer`、`staff` 与 `system`。接入前需在源端核实授权和角色，移除原始会话、附件与身份字段。没有在线收件箱、回调或发送功能。

用 `sources` 的 `local_intake` 读取格式和确认条件。`form_file` 和 `support_file` 仅指本地文件入口，不增加线上渠道数。

## 1. 确认接入范围

<!-- example: inventory -->
```sh
python3 -I -S -B run.py sources
python3 -I -S -B run.py contract all
python3 -I -S -B run.py sources wechat --capability mini_program_inbox
python3 -I -S -B run.py contract tiktok --capability authorized_videos
```

`connected` 应为 `[]`，`network` 为 `false`。`unavailable` 下的 `offline_contracts` 可以本地运行，`pending` 只有路线图。全部回放返回 15 项。微信样例读取 3 个事件，2 条唯一，1 条重复。TikTok 目录为 2 条作品，不代表客户。

CLI 和 MCP 的 `sources` 均返回 `access`。`project_fee: 0` 与 `platform_paywall: false` 适用于全部渠道。隔离校验和待接入的路径无法付费解锁。[费用与权限](costs.md)列出各服务商的前提。

每个平台第一项是默认值。A 为主动提交或咨询，B 为互动，C 为作品目录，D 为受限互动。仅 A、B 的仓库内置样例可进入演示。最后一列链接到中文证据表。

| 平台 | 契约 | 类别 | 文档依据 |
| --- | --- | --- | --- |
| `xiaohongshu` | `inbound_consultation` | A | [小红书](roadmap.md#xiaohongshu) |
| `wechat` | `wechat_customer_service`, `official_account_inbox`, `mini_program_inbox` | A | [WeChat · TCCC](roadmap.md#wechat) |
| `douyin` | `authorized_video_comments` | B | [抖音](roadmap.md#douyin) |
| `kuaishou` | `miniapp_submit` / `authorized_videos` | A / C | [快手](roadmap.md#kuaishou) |
| `tiktok` | `mapped_form_sheet` / `authorized_videos` | A / C | [TikTok](roadmap.md#tiktok) |
| `facebook` | `form_leads` | A | [Facebook](roadmap.md#facebook) |
| `instagram` | `owned_media_comments` | B | [Instagram](roadmap.md#instagram) |
| `threads` | `owned_post_replies` | B | [Threads](roadmap.md#threads) |
| `youtube` | `comment_view` | D | [YouTube](roadmap.md#youtube) |
| `x` | `own_mentions` | D | [X](roadmap.md#x) |
| `reddit` | `community_comment_event` | D | [Reddit](roadmap.md#reddit) |

微信经腾讯云联络中心转接。快手第一项是商家小程序表单提交事件。TikTok 第一项是即时表单映射后的 Google Sheets 响应，只接受 `Inbound!A1:B21` 的 `ROWS` 和 `submission_ref`、`service_request` 两列。表头由商家配置。没有实现 TikTok 原生线索 API 或同步表格。

### 检查输入方式和逐页请求

`sources` 或 MCP 同名工具提供每个平台的 `paths`。先看 `browser_evidence` 和 `reference`，核实许可。`user_selection` 仅适用于主动提供且允许使用的非个人片段。全部 11 个平台的 `browser_automation` 都是 `false`，`on_access_barrier` 为 `stop`。`fallback_scope` 提示可单独研究的官方接口或事件，不自动切换。`live_region`、`live_quota` 没有任何账户实测值。

<!-- example: contractTrace -->
```sh
python3 -I -S -B run.py sources douyin
python3 -I -S -B run.py contract douyin --trace
python3 -I -S -B run.py contract wechat --trace
python3 -I -S -B run.py contract tiktok --capability authorized_videos --trace
```

- `--trace` 只对单个内置合成契约生效，不与自定义输入合用。`steps` 按顺序列出请求或事件。抖音两页的 `cursor` 从 0 到 1，固定走官方表格中的候选路径。微信的三次 `EVENT` 包含一次重复投递，不生成请求 URL。TikTok 的作品列表通过只读 `POST` 将分页值放入 JSON 正文。
- 9 个读取契约由[请求编码器](../app/adapters/wire.py)限定域名、路径、参数、方法与分页字段。6 个事件契约只检查已解码载荷。`dispatched` 为 `false`。命令不接收账号和密钥。MCP 只返回内置汇总，外部输入不能通过它进入契约测试。
- [合成回环测试](../tests/sources.py)把 17 页的路径、请求头和正文仅送到临时本机端口，校验 JSON 编码、大小、字符集、跳转、授权和配额错误。此测试只证明本机协议处理。扩展 HTTP 契约时须更新 `READS` 和逐页回归用例。遇到 `endpoint_changed`、`request_scope_changed` 或 `unexpected_content_type` 时停下核对官方文档。

本机企业名单使用 XLSX、CSV 或 TSV 的企业入口，保留来源和原始行证据。企业资料与广告来源可以使用不同代号。工作台不会访问企业官网或发起联系。[企业名单导入](intake.md#companies)

<a name="rehearse"></a>
### 从合成事件到撤回

用 `rehearse` 测试内置样例在两个业务中的完整流程。只打开内存库，忽略 `--state`，不读取标准输入、用户文件或账户。需要原版业务配置。通过 CLI 或 MCP 的 `sources` 查看 `local_checks`。这些诊断只能由本地操作者启动，MCP 无调用权限。

<!-- example: rehearsal -->
```sh
python3 -I -S -B run.py rehearse all
python3 -I -S -B run.py rehearse wechat --capability mini_program_inbox --business geo
python3 -I -S -B run.py rehearse facebook --business logistics
python3 -I -S -B run.py rehearse douyin
```

1. 首条应返回 `rune.rehearsal.v1`、`contracts=15`、`business_runs=14`。快手、TikTok 映射表和 Facebook 走表单，小红书及微信三条入口走客服。每个唯一客服事件生成一张合成单轮工单。不同渠道使用独立编号。每条路径各测 GEO 与物流。微信和 Facebook 示例各返回一组。抖音示例只验证协议，`contract_only` 路径共八条，`runs` 为空。
2. 核对 `added=1` 和 `points`。同批次重投不再写入，新批次同编号同正文不再新增。通过后导出一条，撤回后当前列表与后续导出均为空，旧编号无法读取。仅在本次内存库中清除样例后，再次投递仍被阻止。最后撤销合成授权。查看 `committed_windows=3`、`visible_after_hold=0` 和 `replay_after_erasure_blocked=true`。
3. [演练程序](../app/rehearsal.py)固定校验完整样例摘要和每条允许的编号。它在模拟时钟下验证应用、资源、地区、用途、字段、有效期和预算。每个窗口只接收完整内置批次。锁内复核与进度、审计、入库共用一次事务。写入或审计失败时回滚。这里的进度只在进程内有效，不代表真实上游游标或回调确认。
4. `fixture_changed` 时核对原始配置和样例，`grant_expired` 或 `grant_revoked` 时停止，`delivery_gap` 或 `checkpoint_conflict` 时核对顺序与内容。不要替换为实际投递。所有结果保持 `authorization_verified=false`、`network=false`、`persisted=false`。

**如何看数量**　`rehearse all` 逐项验证 A 类的 7 条路径，包括微信的三个入口。`demo geo --channel all` 则从 A、B 两类中按平台选默认样例，共 8 项，其中微信只选一个入口，另有抖音、Instagram 和 Threads 的合成互动。两项指标不能相加。

<a name="callbacks"></a>
### 核对授权缺口和回调条件

<!-- example: callbackChecks -->
```sh
python3 -I -S -B run.py contract xiaohongshu --trace
python3 -I -S -B run.py contract wechat --capability official_account_inbox --trace
python3 -I -S -B run.py sources facebook --capability form_leads
```

每项契约的 `preparation` 给出本地路径 `offline_path`、专项条件 `required_checks` 和通用条件 `production_checks`。与 `requirements` 和 `auth_unimplemented` 一起检查。所有路径均为 `live_ready=false`。9 条读取逐页核对独立的资源和字段清单，6 类事件校验固定渠道与上下文。新增端点须同步审查 [SCOPES](../app/adapters/wire.py) 和 [ROUTES](../app/adapters/readiness.py)。

`callback_check` 只对内置测试值计算摘要，不接收令牌或真实回调，也不响应平台请求。

- [小红书地址验证](https://miniapp.xiaohongshu.com/doc/DC577113)只练习 `get_challenge_only`。校验固定的排序摘要，拒绝替换挑战值。加密消息的签名、解密及商家配置仍待独立核实，`post_verified=false`。
- [腾讯云会话事件](https://cloud.tencent.com/document/product/679/116644)与 [IM 安全说明](https://cloud.tencent.com/document/product/269/1522)对应 `tccc_query_only`。秒级时间允许前后 60 秒，本地按渠道和 `RequestID` 验证 3 次投递、2 条唯一请求、1 次重复。相同编号改正文会停止。时间签名未覆盖正文，另用固定样例做对照。无持久回调防重放，`body_authenticated=false`、`trusted_delivery_verified=false`。

## 2. 检查筛选与去重

<!-- example: channelDemo -->
```sh
python3 -I -S -B run.py demo geo --channel all
```

打开终端中的完整本机地址。点击「渠道样例」可看到 8 个选用的契约。它们合计 19 个原始事件或条目，其中 3 个是重复投递。16 条进入业务规则，8 条入选，8 条不相关。其余 7 个契约只显示样例统计。点击 TikTok，筛选结果为 1 条，查看详情可见 `mapped_form_sheet`。按 `Ctrl+C` 停止后再运行下一条。

<!-- example: channelOne -->
```sh
python3 -I -S -B run.py demo logistics --channel wechat --capability official_account_inbox
```

这次只查看公众号的物流询问。3 个回调去重后保留 2 条，业务筛选后 1 条。入口仍为合成数据。停止进程后内存中的操作记录会清空。

渠道演练与本地导入共用任务的[评分规则](guide.md#scoring)。`intent_ignore` 只影响需求词计分，不改变事件去重、授权或渠道可用状态。

## 3. 回放合成响应

<!-- example: roundTrip -->
```sh
python3 -I -S -B run.py contract douyin --example | python3 -I -S -B run.py contract douyin --synthetic-json -
```

`--example` 输出一个版本固定的输入包。`--synthetic-json` 后面可用 `-` 从标准输入读取，也可给出一个本机普通文件路径。UTF-8 输入最多 1 MiB，每包 1–8 页或事件。列表页本地最多 20 项。以上面的抖音样例为例，两页合计两条，`continuation` 为 `false`。这只说明样例未指明下一页，不能证明数据完整。

下面的快手例子使用自定义表单字段。`context` 是由本地测试提供的绑定条件，`body` 才是待解析事件。`requirements` 列的是待核对前提，部分为项目自定的描述，不能拿来申请权限。`ZZ` 是测试占位值。

<!-- example: customForm -->
```sh
python3 -I -S -B run.py contract kuaishou --synthetic-json - <<'JSON'
{
  "format": "synthetic-v1",
  "purpose": "contract_test",
  "region": "ZZ",
  "platform": "kuaishou",
  "capability": "miniapp_submit",
  "resource": "fixture-form",
  "requirements": ["merchant_miniapp", "approved_form", "voluntary_submit"],
  "pages": [
    {
      "context": {"merchant_form": "fixture-form"},
      "body": {"detail": {"value": {
        "submission_ref": "demo-abc", "service_request": "GEO quote"
      }}}
    },
    {
      "context": {"merchant_form": "fixture-form"},
      "body": {"detail": {"value": {
        "submission_ref": "demo-abc", "service_request": "GEO quote"
      }}}
    }
  ]
}
JSON
```

预期 `received=2`、`unique=1`、`duplicates=1`、`persisted=false`。只改第二条正文会得到 `identity_conflict`。只改第一个 `merchant_form` 会得到 `context_mismatch`。清空前提数组会得到 `scope_mismatch`。错误输出到标准错误流，退出码为 2，不打印正文。恢复原样即可复跑。

## 4. 在 agent 中使用

先看 [MCP 指南](guide.md#mcp)。将以下对象作为 `tools/call` 的参数。只有 `platform` 和 `capability` 两个可选字段。不提供任何字段可列出范围。指定能力时还须指定平台。只运行仓库内置样例，不接受文件、网址或响应正文。使用订阅的宿主也不会获得平台访问权。

<!-- example: sampleTool -->
```json
{"name":"sources","arguments":{"platform":"tiktok","capability":"mapped_form_sheet"}}
```

读取结果中的 `first_plan` 只展示首个请求的固定样例参数或事件描述。`authorization_verified=false` 说明没有验证账号。下面的线上能力检查应当失败，返回 `adapter_not_connected`。

<!-- example: offlineCheck -->
```sh
python3 -I -S -B run.py check facebook form_leads
```

## 5. 排错和扩展

| 错误 | 处理 |
| --- | --- |
| `unknown_platform` / `unsupported_scope` | 核对发现列表，检查是否只有路线图 |
| `unexpected_envelope` / `resource_mismatch` | 从内置样例重新开始，核对绑定的表单、视频或账号 |
| `credential_field` / `synthetic_only` | 停止使用该输入。重新构造无凭据的虚构样例 |
| `cursor_loop` / `unexpected_page` | 核对上一页游标。最后一页之后不得追加数据 |
| `rate_limited` / `quota_exhausted` / `permission_denied` | 合成错误按设计停止。没有重试或网页回退 |
| `isolated_contract` | 该契约仅可在命令行或 MCP 检查统计 |

扩展时在 [Adapter 定义](../app/adapters/common.py)旁新增独立模块，写固定的 `build` 和 `parse`，声明资源、前提、页长和隔离要求。将能力加入[注册表](../app/adapters/__init__.py)，在[合成样例](../app/adapters/samples.py)中添加正例和重复投递，在[契约测试](../tests/contracts.py)中加入权限、越界、错误、分页和输出最小化测试。默认先选 `isolated=True`，没有依据的能力只加入 [PENDING](../app/ports.py)。

见[贡献说明](../CONTRIBUTING.md#zh)和[验收](acceptance.md#zh)。真实接入另需独立审核授权、地区、用途、限额、撤销和删除。外部样例通过校验也不会解除限制。
