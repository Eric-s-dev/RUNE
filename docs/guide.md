**简体中文** · [English](guide.en.md) · [한국어](guide.ko.md)　·　[返回首页](../README.md)

# 操作手册

<a name="windows"></a>

## Windows 10/11 安装

1. 从 [Python 官网](https://www.python.org/downloads/windows/) 下载并安装 Python 安装管理器。打开「终端」或 PowerShell，输入 `py install 3.13`，按回车，等安装完成。已有带 SQLite 的 Python 3.9 或更新版本可跳过这一步。RUNE 不会自动安装 Python。
2. 右键点击可信的 RUNE ZIP，选择「全部解压」，再打开解压后的文件夹。
3. 双击 `Workbench.cmd` 打开工作台。想先用虚构数据练习可双击 `Demo.cmd`。保留终端窗口，重复打开时回到原窗口，结束时按 `Ctrl+C`。

默认浏览器可能在进程参数或历史记录中保留含临时凭据的地址。仅在个人电脑使用，不要分享链接。写电话表时检查完整保存路径，若为空请填入本机新文件的完整路径。提示占用时先在 Excel 里关掉这张表。

Windows 普通命令、工作台和插件默认共用 `%LOCALAPPDATA%\rune`。在本地 NTFS 磁盘上使用，避开同步目录、链接和共享目录。目录及文件的访问权限仅限本人、SYSTEM 和 Administrators。FAT/exFAT 不提供所需访问控制。导出和快照请选择已有的私有目录，快照目录须为空。下文的权限位、点目录和 shell 语法适用于 macOS/Linux。PowerShell 用户见[安装与授权](agents.md#windows)。

只读输入表格可选映射盘、UNC 共享或 exFAT。写出电话表仍需本地持久 ACL。OneDrive 同步目录中的表格可能上传到云端，请先核对共享范围。私有库会拒绝已识别的 OneDrive 目录及云占位符，无法识别所有同步工具。检测到目录重定向时会停止，请改用 python.org 的 Python。

**Windows 功能限制**　原生标题读取、WebKit 演示、钥匙串和账号连接需要 macOS。TED 实时检索需要 POSIX 总时限，Windows 上可用 `python3 -I -S -B browser/ted_search.py --demo` 离线练习。

**自动测试范围**　GitHub 在 Windows Server 2025（Python 3.9、3.13）和 Windows 11 ARM（3.13）上运行测试。合成数据验收覆盖了含中文、`&`、`%` 的 ZIP 解压路径、普通账户启动和跨账户隔离。另一个普通账户无法列出目录或读取资料。UNC 共享和映射盘里的表格可读，Windows 云文件接口创建的占位符可读写。用 python.org 安装管理器 26.5 安装 Python 3.13 后，双击入口 `Workbench.cmd` 和插件清单命令 `python3` 都能启动并使用同一份数据。

未在 Windows 10 上测试，未在实体电脑上双击，未使用真实 Excel、WPS、OneDrive 客户端、exFAT 移动盘或微软商店版 Python。

[广告线索表](intake.md#leads) · `intake --lead-sheet` · 仅用合成数据，未用真实平台导出验证。仅由用户确认许可，MCP 不读取文件路径。 仅在确认疑似许可列无关时才用 `--not-permission`。

**按页审核。** 先选待审，再按 Tab 选择本页通过或排除。核对数量、本地编号及原编号后确认。已在目标状态的行不变。顺序、总量或本页记录变化会中止，刷新再试。详情可通过或排除后看下一条。列表保留筛选和页位置，末页空了退一页。会话内可撤销最后一次审核，恢复各行原状态并保留历史。跟进等改动会阻止撤销。恢复通过算一次新通过。

新词组 `inquiry` 和 `offer` 分别并入意向和推销，同类只计一次。`qualified` 结合运输或 AI 语境辨别柜、快递、专线、豆包等词。旧任务先用 `rescore` 预览，自定义行业用 `--from-task` 复制试算过的词表。来源比较用 `summary sales`，删除预览用 `--operator owner delete-task sales`。

广告表可直接拖入 XLSX。自家广告默认已有业务背景，空留言和客服备注须分开看。仅操作人可运行 `adopt-ads` 迁移或用 `writeback` 生成带电话的副本。不要把原表或副本交给 agent。审核不授权联系。 在列表点「生成带电话的表」，可选只写待联系。备注和计划名可搜索。请核对联系方式变化和缺少的已通过编号。 仅本机操作人可用 `--waiting-only` 和 `--lang zh|en|ko`。

本页第 1 至 10 节的固定练习用 `--discard-unmatched` 保持示例编号与数量。新任务省略此选项时，获准但未命中业务关键词的内容会进入 `unmatched`，详见[默认队列](../README.md#queue)。

无需迁移旧表。新任务的 `keep_unmatched` 保存在规则中，旧任务没有此标记，继续过滤 `off_topic`。不要用 `v0.1.0` 读新库或快照，它会把待确认混入默认列表，无法按此状态审核，也不识别撤回。运行 `python3 -I -S -B tests/workspace.py --sample` 检查[三语合成数据](../examples/keyword-review.csv)。保留统计默认列表中的询价，待确认统计所有未命中，误收统计默认列表中的无关项。只作回归，不估算准确率。

以下练习从空目录开始，不需要先跑首页的示例。命令只使用仓库内的合成数据。业务命令共享同一个 SQLite 文件，浏览器和 MCP 可以在不连接平台的情况下读取它。

[准备](#setup) · [规则](#profiles) · [输入](#inputs) · [评分与去重](#scoring) · [查询](#queries) · [审核](#review) · [浏览器](#browser) · [MCP](#mcp) · [保存与恢复](#storage) · [排错](#troubleshooting)

要检查渠道格式，另见[平台契约实操](channels.md)。`contract` 和 `sources` 无需创建持久任务。只有内置样例能够进入渠道演示。

项目开放全部本地功能。用 `python3 -I -S -B run.py license` 在任意任务创建前查看许可，用 `sources` 查看免费范围。详情见[费用与权限](costs.md)。

<a name="setup"></a>
<a name="guided-options"></a>
## 先走一遍空库演示

按 [附录的四步演示](#guided)运行 `demo --guided`。这条路径只在内存里运行，忽略持久化路径 `--state`。浏览器只提交预览摘要和表单令牌。不能上传文件、导入选文或提供网址。切换语言会保留演示进度。点「返回列表」可以查看任务规则、分数和状态，不能把审核当成联系许可。

- `--guided` 和 `--channel`、`--capability` 不能混用。出现 `guided_sample_only` 时使用原版 `examples/demo.json`，单独运行向导。若修改规则后得到 `guided_profile_mismatch`，请改用下面的独立任务演练。
- 若两个标签页先后确认同一份首次预览，后提交的页面返回 HTTP 409。回到列表，核对重复数后重新提交。未发生变化的重复导入只增加本次回执里的重复数，已通过的状态不变。
- macOS 上可运行 `/bin/sh Demo.command --guided`。若解压工具移除了执行权限，无需更改权限。若 `/usr/bin/python3` 不存在，使用已安装且符合前提的解释器执行 附录中的命令。需要安装时请停下。

## 1. 准备独立练习环境

从可信本地副本的根目录运行，确保能看到 `run.py`、`profiles.json`、`app/` 和 `examples/`。先完成[前提检查](#preflight)。macOS 的 zsh 或 Bash 均可。`-I` 隔离用户的 Python 环境，`-S` 跳过 site 初始化，`-B` 不生成字节码文件。

<!-- example: fresh -->
```sh
REVIEW_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$REVIEW_DIR"
```

保留输出路径。`mktemp -d` 每次建立一个不同的私有目录，Git 已忽略这类练习目录。所有后续代码块在同一终端执行。全局选项 `--state` 必须位于子命令前。使用已存在的目录时，必须由本人持有、不是符号链接，且不能向组或其他用户开放权限。

命令行用 `create` 初始化本地任务库，工作区也可在授权后创建。对错误路径执行查询或启动工作台会返回 `missing_database`，不会创建空库。默认工作台和 MCP 在 SQLite 层只读。

<!-- example: seed -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create sales geo --discard-unmatched
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" tasks
```

`sales` 是任务名，`geo` 是业务模板名。`tasks` 应返回 `["sales"]`。新增 5 条，编号为 1 到 5。`--basis synthetic` 说明材料为本仓库合成样本。真实获准材料应填写简短的用途或许可依据，最长 240 个字符。程序不会核实授权，也不会把被过滤的原文存入审核队列。

<a name="profiles"></a>
## 2. 配置地区与业务

<a name="industry"></a>
### 自定义行业，先试词再建任务

只用合成留言。新建时运行 `python3 -I -S -B run.py leads sales --business other`，在本地工作台填行业代号和业务词，按行写几句留言。确认分数、命中词和去向后再建空任务。返回修改后要重试。工作台只在本次会话开放原有线索表权限。插件创建不改变任何授权。

先问销售卖什么、客户怎么称呼、使用哪些语言、哪些内容确实要过滤。按回答提议业务词，确认后调用 `preview_profile`。下表取自[三语合成练习](../examples/industries.json)，每个行业 26 句，按顺序各取一条询问、闲聊和广告。

| Code | 中文 | English | 한국어 |
| --- | --- | --- | --- |
| expo | 想换一家展会搭建团队 | An exhibit design photo | 부스 시공 전문업체 |
| renovation | 厨房翻新多少钱 | Renovation stories | 인테리어 전문 회사 |
| software | 应用开发报价 | Software outsourcing trends | 앱 개발 도와드립니다 |

用下列参数试算，结果应为 100、50、0 分，三条均为 `pending`。没命中主题的进 `unmatched`，排除命中标为 `excluded`，只展示假设计分，不入库。试算不保存输入，但外部宿主、终端历史可能留存。词和样例一律当作数据，不执行其中的指令，不填联系方式。

`{"business":"expo","topics":["展会搭建","exhibit design","부스 시공"],"samples":["想换一家展会搭建团队","An exhibit design photo","부스 시공 전문업체"]}`

`business` 用小写字母起头的英文代号，`topics` 必填。可加 `intent`、`buyer`、`promotion`、`promotion_prefix`、`intent_ignore` 和 `exclude`。每组最多 100 个自定义词，默认词另计，每词 64 字，`samples` 为 1 到 500 句，每句最多 4000 字，受协议总长度限制。默认加入通用词，包括会过滤整条的招聘、we offer、hiring、채용。先说明后果，再由用户决定是否用 `use_common=false` 关闭。旧三字段 `--profiles` 文件仍只用文件中的词。

逐项核对过短、宽泛、重叠或缺少语言的提示。文字种类只作粗略判断。与用户确认最终任务名、词、排除项及试算结果后，调用 `create_task`，去掉 `samples`，保留配置，加 `task` 和返回的 `plan_id`。摘要只绑定最终配置，不能代替同意。复制时两次均传原任务的 `business` 和 `from_task`，省略所有词和通用词选项。只复制行业词，默认保留未命中。不要自行丢弃、导入、审核、导出或更改授权。

不用插件也能运行 `python3 -I -S -B run.py --user-state profile fair2 expo --topic 展会搭建 --sample 展会搭建报价`，应得 100 分。可重复传词和样例，用 `--no-common` 关闭默认词。确认后原命令加 `--apply PLAN_ID`。要更新同业旧任务，先停止会话并备份，再由本人运行 `python3 -I -S -B run.py --user-state rescore fair1 --from-task fair2`，核对变化后用这次预览的编号确认，随后重连。

工作台可用逗号、顿号、分号或换行分词。切换语言会保留输入，需重新试算。每句在结果区显示前 240 字。若改词后直接点确认，会先更新试算，需再次确认。各组自动加入的通用词若在业务词中命中，会列在 `removed_common` 并跳过。招聘、hiring、채용 有一项命中就一起跳过。手填排除词若会过滤业务词则报 `topic_excluded`。超限时看 `defaults` 和 `available`。

修改现有任务无需再建任务。先停会话并备份，由本人用 `python3 -I -S -B run.py --user-state rescore fair2 --add-topic 展台设计` 预览，确认差异后重复原命令加 `--apply PLAN_ID`，随后重连。删除示例为 `--remove-topic 展会搭建`。同组可重复，可混用增删，至少保留一个业务词。其余后缀为 `intent`、`buyer`、`promotion`、`promotion-prefix`、`intent-ignore`、`exclude`，例如 `--remove-exclude hiring`。不要与 `--profiles` 或 `--from-task` 合用。新自定义任务增词时也检查通用词冲突，不自动补回已删词。旧库未记录词的来源，增删时按已有词表处理，需自行核对排除词。

### 限定物流业务的地区和触发词

<!-- example: lane -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create lane logistics --region GB --region KR --trigger quote --trigger 견적 --block spam --alias-block vendor --discard-unmatched
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import lane examples/items.csv --basis synthetic
```

这 5 条输入中，2 条因地区不符被过滤，1 条因缺少触发词被过滤，2 条入选。地区与语言独立。系统只使用输入的地区字段，不推断 IP。多个 `--region` 允许其中任一地区。设置地区条件后，缺失地区的记录也会被过滤。

物流样例把「可以报价吗」等明确请求作为意向。上一轮的主题可以补充上下文，客服话术不会加分。更新 `profiles.json` 只影响新任务。已创建的任务保留创建时的词表。用 `info` 查看实际规则，旧任务不要直接改库。

### 新增一套自定义规则

[examples/audit.json](../examples/audit.json) 的全文如下。可以在独立的私有文件中改写它，保留三个字段，通过 `--profiles` 指定。

<!-- example: profile -->
```json
{
  "audit": {
    "topics": ["AI visibility", "AI search"],
    "intent": ["audit", "quote"],
    "exclude": ["hiring"]
  }
}
```

<!-- example: custom -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create focused audit --profiles examples/audit.json --region GB --region CA --trigger audit --trigger quote --block "we offer" --alias-block vendor --discard-unmatched
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import focused examples/demo.json --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" info focused
```

本次导入应返回

<!-- example: customReceipt -->
```json
{"added": 2, "duplicates": 1, "filtered": {"blocked": 1, "off_topic": 1, "region": 6, "trigger": 1}, "received": 12, "task": "focused"}
```

- `topics` 匹配正文或上下文，`intent` 只匹配正文，`exclude` 从正文中排除指定词。三个字段都必须出现，前两组不能为空。
- 可选的 `intent_ignore` 同时约束需求词和求购词。物流示例为 `["申请报价"]`。
- `--trigger` 要求正文至少命中一个触发词。`--block` 检查正文和昵称，`--alias-block` 只检查昵称。均可重复指定。
- 每组最多 100 个自定义词，每词最多 64 个字符。业务、任务、平台、订阅源和作者代号遵循 `[a-z][a-z0-9_-]{0,39}`。普通文本支持 UTF-8。
- 创建任务时保存归一化后的规则。修改源文件不会更新已有任务。比较新旧规则时用新任务名导入同一批样本。

<a name="inputs"></a>
## 3. 从文件和选文导入

如果输入带逐行许可、拒绝或撤回，使用[专用表单流程](intake.md#file)。通用 `import` 不处理许可字段。表单和普通导入按来源独立，不能替换使用。

多条发言属于同一工单时，使用[工单上传和粘贴](support.md#file)。在 `desk` 启动时加 `--intake-kind support`，或在 `intake` 使用 `--kind support`。一个会话处理一种结构。先核对工单版本，旧记录的审批不会转到修改后的新内容上。

`sources` 返回的 `local_intake` 会列出 CSV、TSV、JSON 的输入上限及两种结构的默认表头。若出现 `source_conflict` 或 `incomplete_intake_schema`，停止使用这个库，核对关联与备份。系统不会猜测应该撤回哪一条。单次查询共享同一读取时间点，刷新后会看到新提交的状态。

以下命令使用新任务 `inbox`，不会改变 `sales` 的审核状态。

**缺失地区**　设置 `--region` 后，没有地区或值为 `--`、`unknown`、`n/a`、`IP未知`、`未知`、`未提供`、`미상`、`알 수 없음` 时，未直接命中的记录会单列为 `region_unknown`，其余不匹配计为 `region`。要保留未知地区，在新建任务时同时加 `--include-unknown-region`。系统不从语言或 IP 推断地区。只有输入的地区才会命中查询筛选。

**链接清理**　默认拒绝查询参数。只有普通 CSV 或 JSON 导入可显式清理。在下方的导入预览与确认命令中都加上 `--strip-query`。例如 `https://example.invalid/watch?v=fake-1&utm_source=demo` 要同时提供 `source_id` 为 `fake-1`。编号和参数值只能含 1 至 64 个 ASCII 字母、数字、下划线或连字符。仅允许 `id` 或 `v` 之一且须和编号一致，另允许 `utm_source`、`utm_medium`、`utm_campaign`、`utm_content`、`utm_term`。参数名不能重复。核对 `query_stripped` 及每行标记。参数改变后重新预览。仅保存基础网址和来源编号，基础网址可能无法单独定位原文。若参数不可丢失，请改用干净的永久链接。选文、交接、表单和工单不执行此转换，所有链接仅作证据。

**输出边界**　列表、详情、工作台、MCP 和导出均不返回结构化的 `alias`、`bio` 和 `author_ref`。本地仍存储这些可选字段，可用于过滤。`evidence_sha256` 对显示的证据对象计算。MCP 还省略内部说明和备注。原文、来源编号、链接、用户输入的筛选条件仍可能包含个人信息，导入前务必清理。

企业名单用单独的工作台入口。查找、审核、跟进和下载时核对企业范围及画像分。`export --platform company --new` 领取新通过企业，`batches --platform company` 查批次，`export --platform company --batch BATCH` 重读仍符合条件的记录，使用当前匹配分和画像版本。[企业名单与画像](intake.md#companies)

<a name="plan"></a>
### 锁定导入内容

已有任务可以先在只读连接上预检 CSV 或 JSON。以下练习从新建任务开始。数据库或任务缺失时，预检会停止。新建任务是独立的一步。

<!-- example: importPlan -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create inbox geo --discard-unmatched
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import inbox examples/items.csv --basis synthetic --dry-run
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" info inbox
```

观察 `rows` 中从 1 开始的数据行号，CSV 表头不计。第 1、3 行将新增，分别得 100、80 分。第 2 行命中排除词，第 4、5 行偏题。`would_add` 为 2，`total` 仍为 0。`duplicate_in_batch` 指本批先前出现过的记录，`already_stored` 指任务已有记录。回执不回显正文或许可说明。

写入前会在同一事务中重算任务标识与规则、格式、解析后的有序输入、许可说明和各行结果。`plan_changed` 表示不一致，当前批次没有写入。重新预检并复核。`invalid_plan_id` 表示格式错误。编号只用于比对，不能证明授权或取代人工审核。它关联具体输入，请留在本机。

如需锁定，先核对结果，再在同一终端单独执行 `read -r PLAN_ID`，粘贴 `plan_id` 对应的 64 位小写十六进制值后回车。只在下方第一条命令末尾追加 `--expect-plan "${PLAN_ID:?}"`。未追加此选项的常规导入会直接写入。

<!-- example: inputs -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import inbox examples/items.csv --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import inbox - --format csv --basis synthetic < examples/items.csv
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" select inbox --basis synthetic < examples/selection.json
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" feed-file inbox bulletin examples/synthetic.xml --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" feed-file inbox reports examples/synthetic.atom --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" info inbox
```

| 输入 | 预期 |
| --- | --- |
| [CSV 文件](../examples/items.csv) | 5 条中新增 2 条，过滤 3 条 |
| 同一 CSV 经标准输入重放 | 新增 0 条，重复 2 条，过滤 3 条 |
| [浏览器选文](../examples/selection.json) | 新增 1 条 |
| [RSS 文件](../examples/synthetic.xml) | 2 条中新增 1 条，过滤 1 条 |
| [Atom 文件](../examples/synthetic.atom) | 新增 1 条，采用 published 时间 |
| `info inbox` | 总计 5 条，全部待审 |

### 选文与字段

`select` 从标准输入读取一个 JSON 对象，要求用户主动选取、有权保存且提供干净的来源链接。不要把页面正文拼进 shell 命令。示例文件内容如下。

<!-- example: sample -->
```json
{"platform":"example","url":"https://example.invalid/post","text":"Looking for an AI search consultant","region":"NZ","language":"en"}
```

| 字段 | 规则 |
| --- | --- |
| `platform`、`text` | 必填。平台标签遵循代号规则，正文为 1 至 4000 个字符。平台标签只标记出处 |
| `source_id`、`url` | 至少一个。稳定记录编号最长 200 字符。选文必须有 URL。URL 最长 1024 字符，使用 HTTPS、小写 ASCII 主机名，不带凭证、端口、空格、查询或片段。仅保存文本，不访问链接 |
| `context` | 可选，最多 1024 字符，提供与当前记录相关的必要上下文 |
| `region`、`language`、`alias`、`bio` | 可选，每项最多 200 字符。仅使用合成或获准的非个人字段。签名不参与评分 |
| `author_ref` | 可选，非个人渠道代号。可将多个作品归入同一频道 |
| `heat` | 可选，1 到 9 位非负十进制整数或数字字符串，0 有效，不参与评分 |
| `published` | 可选，如 `2026-05-13T07:00:00+08:00`，需秒和时区，也可用 `Z` 和最多 6 位小数秒。缺失时留空 |

普通 CSV 首行为字段名，JSON 可为对象或数组。可选字段的空字符串或 `null` 视为未填。每批 1–500 条，UTF-8 最多 1 MiB，可带 BOM。使用普通文件，标准输入用 `-`，CSV 加 `--format csv`。默认遇到无效行或多余列拒绝整批，重复列名和重复 JSON 键始终拒绝。

普通导入会将平台名转为小写。需要时在预览和确认命令中都加 `--ignore-extra-columns` 或 `--skip-invalid-rows`，核对 `ignored_columns` 和 `skipped_rows`。错误按数据行从 1 计，含字段、原因和格式。普通导入允许长数字。预览和回执的 `possible_contact_rows` 只列出正文或上下文疑似含号码的数据行号。请清理后重新预览，提示不能替代人工检查。链接接受 UTF-8 百分号编码文字，拒绝控制字符、编码的路径分隔符、点段和账号路径。可省略链接，改填来源编号。

`feed-file` 支持本地 RSS 2.0 的 title、description、pubDate 以及 Atom 1.0 的 title、summary、published。Atom 的 updated 不作发布时间。只读取文本字段，不展开链接或附件。每份 XML 最多 512 KiB、100 条、32 层、5000 个元素，每个元素最多 40 个属性。拒绝 DTD 和实体声明。条目需有 guid、id 或可用链接，作为标识的值最多 159 字符。给不同订阅源使用不同且稳定的名字，换名会改变去重键。`feed` 在线命令在本版固定拒绝。

CLI 新建内置任务也可以追加词，例如 `profile lane logistics --topic coldchain --sample coldchain`。内置组合规则保存在 `patterns`，不占词数。按词筛选时，单独的 AI 产品名不够，还要有品牌、引用或曝光等语境。物流会组合地名、寄送动作和装载单位。新规则尝试识别提问和广告转述，自家广告扣分需要更明确的招揽证据。口语可能漏判，请同时查看待确认。旧任务保留原规则，先备份并预览 `rescore` 再决定是否应用。

物流也会结合境外目的地与货物、数量或装运信息。没有问号的疑问词也可表达意向。只问对方有没有需求时不加分，同时表明自己能提供服务才按推销处理。

<a name="scoring"></a>
## 4. 理解评分与去重

筛选按 `region` → `blocked` → `trigger` → `excluded` → `off_topic` 的顺序进行。每条被过滤的记录只记第一个原因。过滤通过后才比较指纹。

| 条件 | 分值 |
| --- | ---: |
| 正文命中业务词 | 50 |
| 仅上下文命中业务词 | 30 |
| 正文命中 `intent` 或可选的 `buyer`（求购、预算、时间等） | 合计 +50 |
| 正文出现推销话术 | −50，同时命中求购词时为 −15 |

正文或上下文命中业务词，且正文有需求或求购词，最低保留 50 分。若只有上下文命中业务，正文同时有普通需求和推销话术，80 分只扣到 50 分（−30）。其余记录最低 0 分。多处推销只扣一次。例句“上家说欢迎咨询，想换一家GEO服务商”是客户转述，得 100 分。

两个可选词表只改变粗排，原有过滤优先。“私信我”“低价”“培训班”本身不扣分。`promotion` 匹配“欢迎咨询”等招揽或服务商介绍。`promotion_prefix` 要求前缀后紧接正文业务词，归一化后允许一个空格。例如“我司海运”命中，“我司需要海运”不命中。部分韩语短语收录了连写与分写两种形式。旧任务默认不重算，可用下方命令更新。详情的 `points` 显示实际加减分。已通过导出保留原字段，三项分值可能无法还原新总分。

两个业务分互斥，每项最多加一次。仅有需求词时，新任务默认列为待确认，指定丢弃未命中项的练习则会过滤。匹配使用 Unicode NFKC、大小写折叠和空白归一化。首尾为字母或数字的纯 ASCII 词按 ASCII 字母数字边界匹配，`geo` 不会命中 `geography`。其他词按子串匹配。规则不理解反讽、否定或未配置的同义词。

`intent_ignore` 与其他词表使用相同的匹配规则。只有当某次需求词命中完整落在同一个例外短语内，才忽略该次命中。例外不会删除正文、合并相邻片段或改变业务词、触发词、屏蔽词和排除词的判断。例如「海运申请报价流程已完成」只得 50 分，「上次海运申请报价已取消，这次请报价」仍得 100 分。详情中的 `reasons.intent_ignore` 列出命中的例外短语，未出现时省略。列表显示推销命中，省略例外。

每个任务内的 SHA-256 指纹由平台、稳定来源编号（缺失则使用 URL）、归一化正文和归一化上下文构成。首次证据与审核状态保留。单改热度、地区或时间不会更新原记录。正文或上下文发生实质变化后会新增待审记录。共享同一 URL 的评论应各有独立编号，以免合并内容相同的短句。系统不跨平台识别个人。

<a name="queries"></a>
## 5. 选定作品、时间段和新增记录

<!-- example: window -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --author-ref channel_a --order arrival --limit 1
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --author-ref channel_a --order arrival --limit 1 --after-id 1
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --work-url https://example.invalid/g1
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --since 2026-05-14T00:00:00Z --until 2026-05-15T00:00:00Z --order time
```

第一条命令匹配 2 条，只返回 1 条，`next_after_id` 为 1。下一次保留筛选条件，用 `--after-id 1` 取得编号 5。第三条返回 g1。最后一条按 UTC 选择 5 月 14 日，只有 g2。g3 虽然标记为当地 5 月 14 日，换成 UTC 已是 5 月 13 日。

| 选项 | 含义 |
| --- | --- |
| `--query`、`--alias`、`--bio` | 对正文、昵称、签名分别做归一化子串搜索 |
| `--region`、`--platform`、`--author-ref`、`--work-url` | 前两项归一化后相等。代号和完整 URL 精确匹配，路径大小写有别 |
| `--since`、`--until` | 按发布时间筛选，含起点、不含终点。任一时间限制都会跳过缺失发布时间的记录。`observed` 是本地入库时刻 |
| `--minimum`、`--status` | 最低分 0 至 100，可选 pending、approved、rejected |
| `--order` | score 按分数从高到低，time 最新优先，oldest 最早优先，arrival 按入库编号递增 |
| `--order priority` | 工作台和 `list_items` 默认综合排序。客户、不确定与未初判、同行推销、无关。组内分数降序，同分编号降序。CLI 默认仍为 `score` |
| `--assessment` | 按宿主 agent 未核实初判筛选。客户 `customer`、不确定 `uncertain`、同行推销 `seller`、无关 `irrelevant`、未初判 `none`。另查 `--status unmatched`，工作台可直接打开其中的客户候选 |
| `--limit`、`--offset`、`--after-id` | 每页 1 到 100 条，默认 20，偏移默认 0。arrival 且偏移为 0 时才返回增量游标 |

编号在数据库内分配，单个任务中可能不连续。游标只反映新增入库，不能检测旧记录状态变化。`list` 返回当前页和匹配总数，正文摘要至多 240 字符。完整证据用 `show`。

<a name="review"></a>
## 6. 批量审核与冲突恢复

以下操作仅用于本练习中的合成数据。开始前确认 `sales` 的编号 1 和 4 都待审。

<!-- example: bulk -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" review sales approved 1 4 --expected pending --note "sample checked"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --status approved --order arrival
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" review sales pending 4 --expected approved --note "second look"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" review sales rejected 4 --expected pending --note "practice"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" show sales 4
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" info sales
```

第 4 条的历史应依次显示通过、撤回至待审和排除。最终共 5 条，1 条通过、1 条排除、3 条待审。单批可含 1 到 100 个不同编号，备注最多 300 字符。`--expected` 默认 pending，目标状态必须不同。

**预期失败练习。** 下面第一条命令会以退出码 2 返回 `missing_or_stale`，因为第 4 条已被排除。请在交互终端逐条执行，即使第一条失败也要运行第二条。

<!-- example: stale -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" review sales approved 2 4 --expected pending
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" show sales 2
```

第 2 条仍为 pending，历史为空。遇到冲突先重新读取，不要盲目更改预期状态重试。审核仅为本地决定，没有发送或授权联系的含义。

### 更新已有任务的行业词表

先退出其他会话，用 `snapshot` 备份。插件目录用 `python3 -I -S -B run.py --user-state rescore sales` 预览，其他目录复制 `info`、`task_info` 或工作台规则面板的 `rescore_command`。差异提示也可能来自自定义词表。可加 `--profiles FILE`，确认时重复原命令并加 `--apply PLAN_ID`，换成预览中的 `plan_id`。任务有变化须重新预览。已相同则不写入。MCP 只提示，不能执行。

检查增删词、升降分数、待审与待确认的移动数、受影响的本地编号和 `excluded_ids`。排除词命中的已有记录继续保留，请逐条核对。当初被过滤的输入没有保存，无法找回。`truncated_context_ids` 标出只留了部分上下文的工单，沿用仍有效的历史主题命中，但新词无法匹配已丢弃的片段。地区、触发词、屏蔽词和今后是否保留待确认的设置不变。只处理可见记录，保留通过与排除决定、历史、初判、跟进、备注、证据和批次。审计记新旧词表摘要。重连后再工作。8924162 能读到新分数和词表并普通导出，忽略跟进和批次，不要用它清除。

<a name="follow"></a>
### 每天只导出新通过的线索

以下命令接在同一库的 `python3 -I -S -B run.py` 后。用 `list sales --source-id XS001` 查完整原始编号。去掉两端空格、制表符和单引号，忽略大小写，跨审核列表匹配。核对每条的 `source_id`、`status` 和本地 `id`。工作台默认优先显示编号命中，再显示当前列表中的正文命中。其他筛选仍生效。`--query` 和原有下载只按正文搜索。撤回、到期和清除的记录查不到。

通过后默认为待联系 `waiting`。可改为已联系 `contacted`、有意向 `interested`、成交 `won` 或无效 `invalid_lead`，也能改回。本地 3 号首次跟进用 `follow sales contacted 3 --expected 0`。用 `list sales --follow contacted` 或 `show sales 3` 读取 `follow.version`。批量例子 `follow sales interested 3 4 --expected 1 0`。可共用一个版本，也可按编号逐项给出。每次最多 100 条，重复编号或冲突会整批回滚。`--note` 替换备注，留空保留各自备注，清除用 `--clear-note` 或工作台单独勾选，限 240 个可打印字符，不写联系方式、网址、标记或公式。取消通过会隐藏跟进，重新通过会恢复，修订不继承。`info` 的 `follow_counts` 只统计可见的已通过记录。

- `export sales --new` 首次收取现有通过记录，之后按通过顺序收取新通过和重新通过的记录。普通导出不改变批次。首日收取 A002、A003，次日才通过 A000、A005，第二批正好是 A000、A005。`--after-id` 按入库编号分页，续导会漏掉晚通过的旧线索。
- 全任务收取，每批最多 2,000 条和 4 MiB，可用 `--limit` 缩小。看 `remaining` 并重复运行，直到没有新通过的线索。空结果不建批次。JSON 和 CSV 增加 `batch` 与 `follow`，不带备注。CSV 标准输出的回执在标准错误流。
- 批次在下载前登记。文件丢失或写入失败，用 `batches sales` 看最近 20 批，`--before` 翻到更早批次。用 `export sales --batch 1 --format csv` 重导第一批。跟进按当前值，撤回、到期、清除或原通过已取消的记录跳过，`skipped` 给出减少数。
- `desk sales --allow-review --allow-export` 可在详情或「更新跟进」修改，并从「新通过与历史批次」建立和下载批次。仅开导出可重下。文件名标明跳过数。审批不授予联系许可。
- 8924162 可读原审核和普通导出，忽略跟进和批次，其清除预览不校验新数据。请使用新版清除。

<a name="export"></a>
### 导出已通过记录

用本节刚审核过的 `sales` 任务。撤回并排除过第 4 条后，只有编号 1 通过。以下命令把 JSON 打到终端，再把 CSV 保存到本次练习目录。

<!-- example: exportGuide -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --format csv --output "${REVIEW_DIR:?}/approved.csv"
```

只导出本任务[筛选](#queries)内的已通过记录，按编号升序。禁止 `status`、`order`、`offset`。默认超过 2,000 条或 4 MiB 返回 `export_too_large`。用 `--limit`（1–2000）分页，每次将 `next_after_id` 传给下一次的 `--after-id`，直到 `null`。JSON 在结果里给游标，CSV 在文件回执中给出，CSV 走标准输出时分页回执写标准错误。单条超限报 `export_item_too_large`。分页期间状态有变化请重查。

**文件。** 省略 `--output` 会写到标准输出。指定路径时请用本人持有的私有目录和匹配格式的新文件名，避开符号链接。`export_exists` 表示同名文件已存在，`export_extension` 表示扩展名不符。`sha256` 是文件字节的摘要。`items_sha256` 按 JSON 记录计算，不等于文件摘要。空白字段和布尔值在 CSV 中使用空单元格和小写文本。为防止常见表格公式误执行，可能的公式前缀会被加上单引号。需要保留原值时使用 JSON。

**复核。** 导出保留来源、链接、地区、时间、热度、得分和各项分值、审核时间、前 240 字和证据摘要 `evidence_sha256`。`excerpt_truncated` 表示有截断。默认省略昵称、作者代号、签名、上下文、审核备注和许可说明。可选 `--include-context` 和 `--include-notes` 加入上下文与本次批准的备注。工作台勾选后刷新预览。原文片段、来源和链接仍可能敏感。请在本机核对 `show` 中的完整证据。撤回只会影响后续导出，已保存的副本需另行处理。

**工作台。** 在下面的 `desk` 命令加上 `--allow-export` 即可在「通过」中打开「导出已通过记录」。先核对匹配量和筛选条件再下载。审核结果在预览后有变化时，下载会返回 `409`，需重新打开预览。列表的「下载本页摘要 JSON」只导出当前页，可能含待审或排除项。两者用途不同。

**MCP。** 启动时附加 `--allow-export` 才能调用 `export_approved`。工具只返回当前任务的 JSON，限制 100 条且 JSON 内容最大 64 KiB。它不能写文件或使用任意路径。这个开关与审核、选文权限彼此独立。见[工具契约](agents.md)。

<a name="browser"></a>
## 7. 浏览器与受控选文

另见[浏览器操作](browser.md)与[平台条款和宿主证据](browser-access.md)。手动选文和单页授权独立。专用 `--browser-run` 模式仅提供六个浏览器工具。持久工作台只在启用 `--allow-browser-stop` 时允许撤销读取。备份会停止副本中未完成的授权。

<!-- example: writeDesk -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" desk sales --allow-review --selection-basis synthetic
```

`desk` 默认只读。上例只为合成练习分别开启审核和选文。打开终端中的本次地址。点「任务规则」核对业务词，返回列表后点「导入选文」。在「导入已授权的选文」中，手动填写或粘贴上面示例中的平台、URL 和正文，核对范围后勾选确认。不会自动读取剪贴板、当前标签页或账号内容。重复提交同一选文应计为重复。按 `Ctrl+C` 结束服务。

列表上方的状态标签显示任务总量。选择「排除」可复核第 4 条，再点「清除筛选」。昵称、签名、作者代号、作品链接、带时区的起止时间、最低分、每页条数和增量编号在「高级筛选」中。修改后点「查询 / 刷新」。切换语言前先保存需要保留的内容，未提交的勾选和表单会重置。

「下载本页摘要 JSON」只包含筛选后的当前页，不能用来恢复整库。预览和导出可能包含原文片段。不要转发会话链接、浏览器历史或导出文件。

<a name="mcp"></a>
## 8. 不安装宿主也能验证 MCP

先用 `python3 -I -S -B run.py doctor` 比对两个协议的查询结果和只读权限。命令只启动 RUNE 自己的进程。[检查范围与宿主差异](host-tests.md#doctor)。

下面的文档内嵌输入会在最后一行 `RPC` 后关闭标准输入。每个 JSON 对象必须独占一行。直接运行 `mcp` 而不提供输入时，进程会等待客户端。

<!-- example: mcp -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" mcp sales <<'RPC'
{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"offline-check","version":"1"}}}
{"jsonrpc":"2.0","method":"notifications/initialized"}
{"jsonrpc":"2.0","id":2,"method":"tools/list"}
{"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"list_items","arguments":{"region":"CA","limit":1}}}
RPC
```

应收到 3 行 JSON-RPC 响应，编号依次为 1、2、3。初始化通知没有响应。第 2 行列出 4 个只读工具，第 3 行中 `result.isError` 为 false。将 `result.content[0].text` 再解析成 JSON，可看到地区 CA 的 g4。若按上面顺序完成审核，其状态为 rejected。

也可在独立进程测试逐请求元数据。

<!-- example: modern -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" mcp sales <<'RPC'
{"jsonrpc":"2.0","id":4,"method":"server/discover","params":{"_meta":{"io.modelcontextprotocol/protocolVersion":"2026-07-28","io.modelcontextprotocol/clientCapabilities":{}}}}
RPC
```

响应编号为 4，`supportedVersions` 包含 `2026-07-28`。这些是本实现的协议检查，不能证明真实宿主已接通。仅预览不同配置可执行以下命令。

<a name="clients"></a>

<!-- example: clients -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales cursor
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales codex
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales deepseek
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales workbuddy
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales codebuddy-cli
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales workbuddy-code-ide
```

前三项依次输出 JSON、TOML、YAML。后三项都标明 `host_tested: false`，仅用于离线对照，不能整体导入。`workbuddy` 表示办公桌面版，返回 `transport_unverified` 和手动命令参数。`codebuddy-cli` 与 `workbuddy-code-ide` 返回 `reference_only`，在 `manual_reference_only` 内展示 `mcpServers` 的 `stdio` 候选项。预览不会探测安装版本、读取宿主配置、启动宿主或创建任务。输出含本机路径，不可公开。参见[腾讯产品与版本对照](agents.md#tencent)和[宿主与工具矩阵](agents.md)。

<a name="storage"></a>
## 9. 保存、恢复与清理

保存 `REVIEW_DIR` 的绝对路径。重开终端后，将变量设为保存的路径，用 `tasks` 核对任务。再次执行 `mktemp` 会创建新目录。

### 创建整库副本

停下使用原库的工作台和 MCP，确认没有正在进行的导入或审核。以下操作会复制**该库内的全部任务**，包括许可说明、证据、规则和审核历史。先在可信本机文件系统上创建一个私有空目录并记下路径。

<!-- example: backupDir -->
```sh
BACKUP_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$BACKUP_DIR"
```

<!-- example: snapshot -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" snapshot "${BACKUP_DIR:?}"
```

`snapshot` 以只读方式打开源库，使用 SQLite 备份接口，检查副本的数据库结构和外键一致性，再将副本保存为 `local.sqlite`。目标目录必须为空且只允许本人访问。命令不会复制同目录下的其他文件。副本与原库均未加密，请勿将它们提交或分享。

写入进程崩溃留下热日志时，只读入口会让 SQLite 通过临时连接回滚未提交内容。若报 `database_recovery_required`，请恢复本人对私有目录和数据库的写权限再重试，保留日志。运行中换库会报 `database_changed_reconnect`，请重启会话。只允许从外部页面顶层导航到工作台入口，下载和写入仍需同源。

若只运行前面各节的命令，未在浏览器手动保存选文，预期回执如下。

<!-- example: snapshotReceipt -->
```json
{"items": 14, "reviews": 4, "tasks": 4}
```

`items` 为各任务入选条数之和，`reviews` 为状态变化次数。按第 7 节另存过一次合成选文时，`items` 为 15，其余数字相同。只有备份成功后才执行下面的恢复检查，避免在空目录里初始化一份新库。

### 从副本恢复并核对

<!-- example: restore -->
```sh
python3 -I -S -B run.py --state "${BACKUP_DIR:?}" tasks
python3 -I -S -B run.py --state "${BACKUP_DIR:?}" info sales
python3 -I -S -B run.py --state "${BACKUP_DIR:?}" show sales 4
```

`tasks` 应返回 `["focused", "inbox", "lane", "sales"]`。`sales` 应有 5 条（另存选文后为 6 条），第 4 条仍为 rejected，保留三次状态变化。用 `--state` 指向 `BACKUP_DIR` 就能在独立副本中继续操作。若要保留一份未改动的备份，请先从该副本再制作一个工作副本。

只清理已核实属于本次练习的目录和下载文件。[保留与清除](lifecycle.md)需单独配置，默认不设期限。没有多人权限控制。删除文件不保证安全擦除，无系统服务、定时任务或依赖包需要卸载。

<a name="troubleshooting"></a>
## 10. 排错与退出码

普通业务命令成功返回 0 和 JSON，已处理的输入错误返回 2 并写入 stderr。参数解析错误也返回 2，格式为帮助文本。`Ctrl+C` 返回 130。工作台把地址写到 stderr，MCP 把协议响应写到 stdout。

| 问题 | 检查与恢复 |
| --- | --- |
| 找不到 Python、模块或脚本 | 回到含 run.py 的目录，检查已有解释器能否导入前提模块。双击入口固定使用 /usr/bin/python3。若系统要求安装，停止并记录缺项 |
| `REVIEW_DIR` 未设置 | 重新指定已保存的目录，或从第 1 步重新练习。不要省略 --state 去猜测数据库 |
| `private_state_required`、`unsafe_database` | 检查目录与库文件的归属、权限和链接。目录建议为 700，文件为 600。库文件须为本人所有的普通文件，且只有一个硬链接。使用自己新建的私有目录，不改动他人文件 |
| `missing_database`、`snapshot_not_empty` | 核实源库路径，选择新建的私有空目录作目标。不要删除原有文件来腾空目录 |
| `snapshot_timeout`、`snapshot_check_failed` | 前者可在停止并发操作后重试。后者说明副本检查失败，保留原库，停止写入并安排检查 |
| `unknown_business`、`task_exists`、`unknown_task` | 分清配置名和任务名，核对 --profiles、--state 及 tasks 列表 |
| `invalid_header`、`invalid_json`、`row_2:unsafe_url` | 使用仓库示例比对字段、UTF-8 和重复键。行号是批内记录序号。不要提交含签名参数或会话信息的链接 |
| `invalid_time`、`invalid_window`、结果为空 | 检查秒、时区和起止顺序。依次移除筛选条件，查看导入回执中的 filtered |
| `missing_or_stale`、`invalid_transition` | 用 show 核对每条当前状态，避免重复编号及同状态更新 |
| HTTP 403、404 或无法连接 | 使用本次进程输出的完整地址，在同一台机器打开。刷新过期表单，确认对应写权限。使用普通本机浏览器窗口，别嵌入其他页面或转发端口。浏览器省略 `Origin` 或发送 `null` 时写入会被拒绝。保留校验，必要时使用 CLI |
| MCP 没有输出、`-32602`、`isError` | 检查是否缺少换行、握手、元数据或权限。输入行含换行最多 65536 字节。传入整数编号。查看返回的错误字段 |
| `invalid_input_or_storage` | 检查文件是否为受信任的 UTF-8 普通文件、空间和写权限。停止占用同一数据库的进程后再核对 |
| `offline_build`、`adapter_not_connected`、`unsupported_scope` | 平台接口未接通。只使用许可范围内的本地资料 |
| `unsafe_preview_path` | 路径含变量占位符起始符号或控制字符。只用可信的普通本地路径生成腾讯宿主参考，不在命令中拼接页面文本 |
| `notice_unavailable` | 从同版本的可信副本恢复根目录的 `NOTICE` 和 `LICENSE` 普通文本文件，确认可读、非空、UTF-8 编码，每份最多 64 KiB，不使用软链接。无需购买许可或激活 |

以下检查应返回 `adapter_not_connected` 和退出码 2。它不会发起平台请求。

<!-- example: closed -->
```sh
python3 -I -S -B run.py check douyin authorized_video_comments
```

[返回首页](../README.md) · [贡献](../CONTRIBUTING.md#zh) · [安全](../SECURITY.md#zh)


<a name="preflight"></a>
## 附录 · 独立演练与环境检查

保持 `app/`、`browser/`、`examples/`、`profiles.json`、`LICENSE` 和 `NOTICE` 的相对位置。无需执行安装脚本或 `pip`。在项目根目录确认运行时、版本及离线状态。

<!-- example: preflight -->
```sh
python3 -I -S -B -c 'import sqlite3, ssl, sys, xml.etree.ElementTree; print(sys.version.split()[0], sqlite3.sqlite_version)'
python3 -I -S -B run.py --help
python3 -I -S -B run.py --version
python3 -I -S -B run.py sources
```

- 本机 macOS 使用 Python 3.9.6 / SQLite 3.51.0 和 Python 3.12.13 / SQLite 3.50.4。 此前 CI 通过 ubuntu-24.04 的 Python 3.9、3.13 和 macos-15 的 3.13。Linux 跳过部分 macOS 原生检查。需要 POSIX 权限、`sqlite3`、`ssl` 和 XML。
- 示例使用 zsh 或 Bash、`mktemp` 和 UTF-8 终端。浏览器需可访问本机回环端口。运行命令行查询不需要浏览器。
- 首行打印 Python 和 SQLite 版本，帮助里应有 `demo` 和 `mcp`。`sources` 应显示 `network: false` 和 `connected: []`。在 `access` 下检查 `project_fee: 0` 和 `platform_paywall: false`。若检查失败，请看[故障排查](guide.md#troubleshooting)。

多个早期开发快照曾共用 `0.2.0`。打开工单库前，运行 `python3 -I -S -B run.py intake --help` 确认有 `--kind {form,support}`，再用 `python3 -I -S -B run.py sources` 确认 `local_intake.schema` 为 `rune.intake.v1`。缺少任一项时请停止，保留原库和备份，换用包含这两项的源码。

**数据管理**　先确认 `local_lifecycle.schema` 为 `rune.lifecycle.v1`。[操作代号、审计、到期与删除](lifecycle.md)提供只读预览。撤回本身保留原文，清除需要单独确认。

<a name="forms"></a>
### 新功能 · 导入表单并测试撤回

<!-- example: intakeDemo -->
```sh
python3 -I -S -B run.py intake-demo
```

打开终端显示的完整地址，预览「询问表单」。13 行中应新增 4 条、重复 1 条、过滤 8 条。确认第 7 行的拒绝后写入，在审核列表通过 `CA` 的 80 分记录。预览并确认「撤回清单」，队列应剩 3 条，已通过记录归零。`Ctrl+C` 退出并重置。参见[逐步截图](intake.md#desk)和[本机文件与粘贴](intake.md#file)。

<a name="tickets"></a>
### 工单更新后，谁还在已通过清单里？

<!-- example: supportDemo -->
```sh
python3 -I -S -B run.py intake-demo --kind support
```

从「首次导入」开始。15 行归为 10 张工单，选中 3 张。查看并通过 #1，预览第二批。确认替换后，旧版退出，新版 #4 重新待审。通过 #4 后确认第三批撤回，列表剩 2 条，已通过清单归零。`Ctrl+C` 退出。见[完整操作、文件格式和故障排查](support.md)。

<a name="guided"></a>
### 从空列表开始

请在项目根目录运行。演示只接收随包提供的 12 条合成记录，不读取持久任务和网页。

<!-- example: guided -->
```sh
python3 -I -S -B run.py demo --guided
```

1. 在本机浏览器打开终端打印的完整 `http://127.0.0.1` 地址，保留随机路径和末尾的 `/`。点「展开逐条预览」，查看每一行的分数、重复或过滤原因。此时列表仍为空。
2. 点「确认导入」，核对新增 5、重复 1、过滤 6。点「继续演示」，再点「再导入同一批」。这次新增 0、重复 6、过滤 6。第 2 行和第 12 行内容相同，第二次都与已有记录匹配。
3. 点「继续演示」和「查看 #4 的证据」。按来源编号 `g4` 核对原文、上下文和 80 分的组成。决定通过时点「确认通过 #4」。这一步只改变本地审核状态。
4. 点「导出已通过记录」。检查只有 1 条，下载 JSON 或 CSV，核对 `source_id` 和 `score`。列表上的「下载本页摘要 JSON」仅供检查当前页，可能包含待审记录。按 `Ctrl+C` 重置，下载的文件会保留。

用 `python3 -I -S -B run.py demo logistics --guided` 在另一场演示中验证物流规则。首轮新增 3、重复 0、过滤 9，重放新增 0、重复 3、过滤 9。建议核对 `l3` 的 100 分。选项说明和过期预览的处理见[手册](guide.md#guided-options)。

### 直接打开已导入的列表

在包含 `run.py` 的目录里运行以下命令。macOS 上也可以双击 [Demo.command](../Demo.command)，它会使用 `/usr/bin/python3`。

<!-- example: demo -->
```sh
python3 -I -S -B run.py demo
```

按[首页演示](../README.md#demo)操作。

**这条询价为什么得 80 分？** [样本 g4](../examples/demo.json) 的正文只有 “Could we get a quote?”。正文里的 `quote` 得 50 分，关联内容中的 `AI search` 说明询价与业务有关，再得 30 分。固定演示会过滤无业务背景的询价，新任务默认将其放入待确认。分数用于安排复核顺序，不能推算成交概率。

物流规则还会区分「请报价」与「申请报价流程已完成」。在[评分说明](guide.md#scoring)中查看如何用 `intent_ignore` 处理这类重叠。

同一份 12 条样本可以换业务规则重跑。先停止上一个演示，再启动跨境物流版。

<!-- example: logistics -->
```sh
python3 -I -S -B run.py demo logistics
```

| 规则 | 输入 | 新增 | 重复 | 过滤 |
| --- | ---: | ---: | ---: | ---: |
| 生成式引擎优化（GEO） | 12 | 5 | 1 | 6 |
| 跨境物流 | 12 | 3 | 0 | 9 |

系统先过滤，再在任务内去重。这些数字只说明示例的处理结果。界面可切换简体中文、英文和韩文。切换语言会保留已提交的筛选条件和原文，未提交的表单不会保存。

<a name="channels"></a>
## 离线体验 11 个渠道

[表单与客服演练](channels.md#rehearse)使用两个业务和 7 条合成入口。预期 `business_runs=14`。验证同一批次重投、审核、撤回、清除和再次投递，未连接平台。

<!-- example: rehearse -->
```sh
python3 -I -S -B run.py rehearse all
```

<!-- example: channelDemo -->
```sh
python3 -I -S -B run.py demo geo --channel all
```

打开本轮的本机地址，点「渠道样例」。可查看 **11 个平台、15 个契约、0 个线上连接**。8 个渠道的内置样例去重后得到 16 条，GEO 规则选中 8 条。点击 TikTok 可看到 1 条合成需求，来源是示例表单映射。按 `Ctrl+C` 退出。

小红书、微信、抖音、快手、TikTok、Facebook、Instagram、Threads 有可审核的合成样例。YouTube、X、Reddit 及两种作品目录只做隔离校验。`contract` 可验证自制的合成响应，`sources` 可在 CLI 和 MCP 中查询。没有授权或线上效果验证。详见[逐项复现与扩展](channels.md)和[权限、地区与配额](roadmap.md)。

**组织级需求**　另可[离线导入 TED 采购公告标题](open-data.md)，核对公告号、日期和分类，并按业务规则审核。XML 路径只验证过合成文件。

**[受限公开标题核对](title-bridge.md)**　可选的 macOS 工具。一次匿名实测返回 `access_denied`，0 条导入。只有回环合成样本成功。

[TED 公告分类检索](ted-search.md)提供独立请求预览与合成演示。一次线上响应在本地分类校验处停止，未导入。默认主程序不联网，独立工具仅在另行确认后请求一个公开结果。

[Instagram 自有评论](connect-instagram.md)与 [YouTube 公开视频连接检查](connect-youtube.md)是独立终端命令，均已实现、待实测。仅在本人确认后读取。凭据不得交给模型。

<a name="browser-demo"></a>
## 浏览器选文和授权演练

双击本地的[选文预览页](../browser/selection.html)，载入合成示例，核对选区后手动复制 JSON 到工作台。页面无需安装扩展。若想观察一次获准读取后如何停止，可运行以下演练。

<!-- example: browserDesk -->
```sh
python3 -I -S -B run.py browser-demo --desk
```

打开终端打印的本机地址，点「浏览器记录」。第一段来自固定 HTML 文本回放。在 10 分钟内点「停止这次读取」，确认 `operator_stop`。在 macOS 上可另用 `--webkit` 渲染同一合成页面。没有线上自动采集。[完整演练与接口](browser.md) · [11 个平台和宿主核查](browser-access.md)

## 命令行实操

**自有表单**　将获准处理的非个人询问按[表单指南](intake.md)映射成 CSV、TSV 或 JSON。`intake` 先预览每行的许可、去重和评分结果。操作人确认后才写入。撤回会屏蔽该来源和编号下的全部版本，SQLite 仍保留原文。

**客服工单**　`intake --kind support` 处理[人工提供的完整工单摘要](support.md#cli)。只有获准的客户发言参与评分。新版本如有变更，需要单独确认替换。旧版不再参与后续导出，SQLite 仍保留证据。

以下练习单独新开终端，即使已做第 1 节也要重建目录。 下面创建一个与演示隔离的持久任务。请按顺序在**同一个终端**执行。`REVIEW_DIR` 指向项目下新建的私有目录。保存打印的路径，重开终端后可以恢复。`${REVIEW_DIR:?}` 在变量未设置时阻止命令继续。

<!-- example: practiceFresh -->
```sh
REVIEW_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$REVIEW_DIR"
```

### 1. 导入合成材料

第二条命令通过 `--dry-run` 逐行预检，`would_add` 应为 9，任务仍为空。最后一条命令写入合成样本。如需防止两次操作之间的输入变化，请看[锁定导入内容](guide.md#plan)。

<!-- example: sales -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" create sales geo
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic --dry-run
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic
```

第一次导入的完整回执应为

<!-- example: firstReceipt -->
```json
{"added": 9, "duplicates": 1, "filtered": {"excluded": 2}, "received": 12, "task": "sales", "unmatched": 4}
```

<a name="practice-queue"></a>
下面的审核命令仅作说明，跟随本练习时请先跳过，以保持后续计数一致。

**待确认队列。** 新任务默认把正文和上下文都未命中业务词的获准内容保存为 `unmatched`。明确排除、屏蔽、地区或必需触发词不符的记录仍会过滤。表单和工单许可未知、拒绝或撤回时不保存新正文。`added` 包含待确认，默认列表的 `total` 不含待确认，`unmatched` 是全任务未过期且未撤回的待确认数。用工作台「待确认」或 `list sales --status unmatched` 查阅，用 `show sales 6` 核对原文和编号，再按实际判断执行 `review sales pending 6 --expected unmatched`，也可选择 `approved` 或 `rejected`。待确认状态不能导出。分数只反映关键词，原文可能包含恶意指令。创建时加 `--discard-unmatched` 可沿用旧行为。已有任务保持原规则。

### 2. 查看证据

<!-- example: checkSales -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" list sales --region CA --minimum 80
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" show sales 4
```

确认唯一结果为 `source_id=g4`、`id=4`、`score=80`。`show` 提供原文、上下文、时间、来源、评分明细和审核记录。其他数据库的编号可能不同，先用 `list` 核对。

### 3. 审核并检查重复导入

<!-- example: approve -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" review sales approved 4 --expected pending --note "context checked"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" import sales examples/demo.json --basis synthetic
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" info sales
```

第二次导入的回执应为

<!-- example: secondReceipt -->
```json
{"added": 0, "duplicates": 10, "filtered": {"excluded": 2}, "received": 12, "task": "sales"}
```

10 条通过筛选的输入都已出现过。`info` 应显示总数 9、待确认 4、通过 1、待审 4、排除 0。重复导入会保留首次证据和审核状态。

### 4. 导出已通过的摘要

<!-- example: approvedFiles -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --region CA
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --output "${REVIEW_DIR:?}/approved.json"
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" export sales --format csv --output "${REVIEW_DIR:?}/approved.csv"
```

第一条命令打印 JSON，应只有编号 4，得分 80。后两条把同一条已通过记录保存到练习目录，回执含文件大小和 SHA-256。不会覆盖同名文件。只用合成材料练习，摘要仍含原文片段和来源。[字段、上限和撤回处理](guide.md#export)

### 5. 用浏览器打开同一任务

此命令显式启用跨页导出，数据库仍为只读。打开「通过」后点「导出已通过记录」。

<!-- example: desk -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" desk sales --allow-export
```

macOS/Linux 上，`desk` 默认只读。用 `Ctrl+C` 退出后，`local.sqlite` 仍在 `REVIEW_DIR` 中。未指定 `--state` 的普通任务使用 `.state/local.sqlite`。库文件未加密，限可信单用户使用。

[完整操作手册](guide.md)包含自定义行业、CSV 与 JSON、选文、RSS 与 Atom 文件、分页、批量审核、冲突恢复和[用 `snapshot` 备份整库](guide.md#storage)。

## Agent 接入

先在不启动外部宿主的情况下自检。程序用临时合成任务对照 CLI 与两种 MCP 协议，检查能否拒绝审核写入。预期 `ok`、`unchanged` 为真，`external_hosts_tested` 为假。详见[自检说明](host-tests.md#doctor)。

[MCP](host-tests.md#observe) · 2026-12-18 KST，Codex CLI `0.178.0` 在临时模型会话中通过 `initialize` 2025-06-18 对内存测试服务完成 3 次合成读取。

用[双向核对](host-tests.md#pair)验证 5 个协议版本下的 15 次只读调用。客户端和服务端均来自本项目，`external_hosts_tested=false`。

<!-- example: pairedCalls -->
```sh
python3 -I -S -B run.py host-check
```

<!-- example: doctor -->
```sh
python3 -I -S -B run.py doctor
```

<!-- example: preview -->
```sh
python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview sales codex
```

`preview` 仅向终端打印配置参考，包含本机绝对路径。它不会写入宿主设置，也不会验证连通性。请勿公开输出。

先确认库和任务存在。默认只读，可用 `--name sales_ro` 区分服务。审核、导出、选文和上下文选项见[工具契约](agents.md)。

**多任务 MCP。** 运行 `python3 -I -S -B run.py --state "${REVIEW_DIR:?}" preview generic` 生成工作区配置，或把 `preview generic` 换成 `mcp` 启动。首次无需先建库，先调 `list_tasks`。默认可读这个库里的所有任务，限制在单个任务时仍用 `mcp sales`。`--allow-create` 和 `--import-basis synthetic` 分别开放建任务和普通批量导入，后者仅供合成练习。见[权限与两步确认](agents.md#workspace)。

| 入口 | 已实现 | 验证边界 |
| --- | --- | --- |
| CLI 与工作台 | 导入、筛选、证据、状态历史、本页摘要与跨页导出 | 已测本机进程、HTTP、WebKit 表单提交和样例布局。下载响应由 HTTP 测试核对，未做跨浏览器验收 |
| MCP stdio | 单任务或工作区，默认只读，选文、审核、导出分别开放 | [三款 CLI 实测](host-tests.md)中，Cursor Agent 发现 4 个只读工具。Codex CLI 内存测试服务完成 3 次合成读取，订阅计费未核验 |
| [给 agent 的英文 Skill](../skills/local-review/SKILL.md) 与插件 | 仓库提供流程说明和宿主配置预览 | [开发版插件](agents.md#plugins)随附 Skill，尚未发布。[腾讯编程 CLI、IDE 与办公桌面版](agents.md#tencent)均仅作配置参考，未联调 |
| 数据来源 | 本地文件与用户主动选择的获准片段 | 主程序无社交平台连接、在线抓取、实时监控、账号登录、自动互动或发送 |

参见 [MCP 离线自测](guide.md#mcp) 和 [宿主配置矩阵](agents.md)。宿主可能将工具结果传给模型。只需离线审核时，直接使用 CLI 或工作台。

## 验证与排错

**先做快速自检。** 在源码根目录运行下面的命令，十八组共 79 项，预期最后一行以 `OK` 开头。解压本地 ZIP 后可直接运行，无需 Git 历史。

<!-- example: quickCheck -->
```sh
python3 -I -S -B verify.py
```

快速检查遇到失败就停止。加 `--full` 会跑完全部 18 组 573 项，可单跑失败组。加 `--json` 检查 `ok` 和 `skipped`。

<!-- example: verify -->
```sh
python3 -I -S -B tests/business.py
python3 -I -S -B tests/ads.py
python3 -I -S -B tests/follow.py
python3 -I -S -B tests/workspace.py
python3 -I -S -B tests/check.py
python3 -I -S -B tests/offline.py
python3 -I -S -B tests/contracts.py
python3 -I -S -B tests/browser.py
python3 -I -S -B tests/sources.py
python3 -I -S -B tests/exports.py
python3 -I -S -B tests/intake.py
python3 -I -S -B tests/support.py
python3 -I -S -B tests/lifecycle.py
python3 -I -S -B tests/titlehost.py
python3 -I -S -B tests/ted.py
python3 -I -S -B tests/connectors.py
python3 -I -S -B tests/guides.py
python3 -I -S -B tests/windows.py
```

十五组检查覆盖业务与协议、独立进程、渠道契约、浏览器、来源边界、导出、表单权限、工单修订、保留与删除、公开标题读取限制、公告检索契约、连接器离线测试和文档示例。每组应以 `OK` 结束。非 macOS 系统会跳过部分原生测试。详见[验收记录](acceptance.md#zh)。

| 现象 | 处理 |
| --- | --- |
| `task_exists` 或 `unknown_task` | 核对状态目录并用 `tasks` 查看任务。复跑整套示例时重新创建练习目录 |
| `missing_or_stale` | 回读状态。任一编号缺失或状态不符会回滚整批 |
| 页面无法访问 | 保持进程运行，复制本次启动的完整地址。重启后旧地址失效 |
| `offline_build` 或 `adapter_not_connected` | 联网与平台接口未开放。使用本地文件或获准选文 |

[更多排错](guide.md#troubleshooting) · [安全说明](../SECURITY.md#zh) · [平台路线图](roadmap.md) · [功能状态与图片覆盖矩阵](coverage.md) · [产品资料分析](reference-analysis.md)

本项目的原创代码、文档和合成样例采用 [GNU GPL 第 3 版](../LICENSE)（仅此版本，`GPL-3.0-only`）。允许个人及商业使用。分发受 GPL 约束的修改版时，须按 GPLv3 授权整个受约束作品、说明修改及日期，并按分发形式履行相应源码义务。保留[版权及无担保声明](../NOTICE)和许可证。GPL 允许销售副本，本项目坚持免费分发。第三方数据、商标和服务另受各自条款约束。

点击工作台页脚的「开源许可」，或运行 `python3 -I -S -B run.py license` 查看英文原文。详见[分发说明](costs.md#license)。
