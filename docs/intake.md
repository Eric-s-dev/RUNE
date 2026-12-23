**简体中文** · [English](intake.en.md) · [한국어](intake.ko.md)　·　[README](../README.md)

# 授权表单与撤回

本页固定练习用 `--discard-unmatched` 保持示例编号与数量。新任务省略此选项时，获准但未命中业务关键词的内容会进入 `unmatched`，详见[默认队列](../README.md#queue)。

把自有表单或主动询问的最小化导出文件转成可审核的记录。先核实用途，移除个人资料、登录信息和多余列。只使用获准处理的非个人资料。文件中的许可是操作者声明，软件无法证明授权。审核通过也不会联系任何人。

如果有同一工单的多条客户发言或有序修订，请使用[工单流程](support.md#demo)。同一编号在两条流程中独立，撤回必须在原来的类型和来源内处理。

<a name="companies"></a>
## 企业名单与目标客户画像

双击工作台后在广告来源提示输入 `/business` 进入企业入口，或在广告页点「企业获客」。指定任务和入口可用 `workbench --task catalog --companies`，要打开广告入口可用 `workbench --task catalog --ads`。企业档案按任务存放。输入来源代号和不含个人资料的许可依据。拖入或选择 XLSX、CSV、TSV，核对新增、重复、更新、冲突、无效行及忽略列，逐项展开看字段。只确认已获准用于本地筛选的资料。浏览器会保留所选文件供确认，禁用脚本时请再选同一份表。确认会重读上传字节。文件、任务或资料变更后须重新预览。企业页面与广告导入、电话表各有入口。

首行必须是表头，最多 128 列和 5,000 行，文件不超过 12 MiB。XLSX 只留一张有数据的工作表并将公式导出为值。企业名称是唯一必填列。支持中文、英文、韩文常见表头。填写稳定的原始行编号便于对账，省略时由安全字段生成行标识。统一社会信用代码请保存为文本，可用全角或小写输入，程序按字符和校验位规范化和核验。官网可填安全的 HTTPS 地址或明确无官网的 `none`，不确定就留空。联系方式和身份列会忽略，正文疑有联系方式的行会拒绝。提示按列号或行号定位。样例含两个地区、缺字段、排除和重复行。[企业名单 CSV](../examples/business-companies.csv)

跨来源优先按同一个有效代码匹配。同码异名保留为有争议的来源证据，原档值保留。异码同名保留各自档案。同一来源编号且同名可补空字段。矛盾字段保留原值，来源证据记录变化。无可靠身份的疑似重复会提示并跳过，可核实原表后再导。完全相同的来源证据重放不新增。搜索支持企业名、完整代码和原始行编号。

在档案里看各来源和「审核与跟进」。企业列表使用单独的审核队列和企业批次，普通线索和广告汇总继续使用各自队列。通过后可导出企业 JSON 或 CSV，核对 `record_type`、`match_status`、`match_score` 与 `purchase_intent_score`。查看企业撤回的范围后再确认，撤回隐藏此档案及全部来源。清除与任务保留期参照[本地删除与保留](lifecycle.md)。续导不会延长保留期。清除后已知代码和原来源编号仍阻止重录，无代码且换来源时须人工核实。整库快照包含企业资料、画像和撤回限制。

「目标客户画像」里可载入合成示例，按任务编辑地区、行业、经营范围、成立满年数、经营状态和官网条件。地区和经营状态规范化后精确匹配，行业和经营范围查关键词。每个偏好填 1–100 权重。命中的偏好权重除以所有偏好权重，四舍五入为 0–100。有任何排除命中则为 0 并标明排除理由。缺字段和晚于评分基准日的成立日期显示未知，不给分。成立年数以基准日满周年计，闰日成立的企业在非闰年 3 月 1 日满周年。预览影响和样例后确认。保留的基准日也适用于新导入，换日期须再预览确认。匹配分用于筛选，审核、跟进和联系许可由人决定。[目标画像 JSON](../examples/business-target.json)

用以下命令在空的临时库演练。表格预览应有 3 个新增、1 个重复。把 `PLAN_ID` 替换为刚得到的编号，导入和画像分别使用对应编号。确认后匹配分依次为 100、40、0。审核和导出示例只通过第一家，导出中有 1 条；它的匹配分为 100。

<!-- example: companyTask -->
```sh
BIZ=$(mktemp -d)
python3 -I -S -B run.py --state "${BIZ:?}" create catalog logistics
```

<!-- example: companyPreview -->
```sh
python3 -I -S -B run.py --state "${BIZ:?}" business-import catalog examples/business-companies.csv --source directory --basis synthetic
```

<!-- example: companyConfirm -->
```sh
python3 -I -S -B run.py --state "${BIZ:?}" business-import catalog examples/business-companies.csv --source directory --basis synthetic --apply PLAN_ID --confirm
python3 -I -S -B run.py --state "${BIZ:?}" business-show catalog 1
```

<!-- example: companyTargetPreview -->
```sh
python3 -I -S -B run.py --state "${BIZ:?}" business-target catalog examples/business-target.json --as-of 2026-12-28
```

<!-- example: companyTargetConfirm -->
```sh
python3 -I -S -B run.py --state "${BIZ:?}" business-target catalog examples/business-target.json --as-of 2026-12-28 --apply PLAN_ID --confirm
python3 -I -S -B run.py --state "${BIZ:?}" business-list catalog --order match --minimum 40 --eligibility eligible
python3 -I -S -B run.py --state "${BIZ:?}" business-show catalog 1
```

<!-- example: companyExport -->
```sh
python3 -I -S -B run.py --state "${BIZ:?}" review catalog approved 1 --expected pending
python3 -I -S -B run.py --state "${BIZ:?}" export catalog --platform company --format csv
```

<a name="leads"></a>

**Windows 10/11**

1. 从 [Python 官网](https://www.python.org/downloads/windows/) 下载并安装 Python 安装管理器。打开「终端」或 PowerShell，输入 `py install 3.13`，按回车，等安装完成。已有带 SQLite 的 Python 3.9 或更新版本可跳过这一步。RUNE 不会自动安装 Python。
2. 右键点击可信的 RUNE ZIP，选择「全部解压」，再打开解压后的文件夹。
3. 双击 `Workbench.cmd` 打开工作台。想先用虚构数据练习可双击 `Demo.cmd`。保留终端窗口，重复打开时回到原窗口，结束时按 `Ctrl+C`。

默认浏览器可能在进程参数或历史记录中保留含临时凭据的地址。仅在个人电脑使用，不要分享链接。写电话表时检查完整保存路径，若为空请填入本机新文件的完整路径。提示占用时先在 Excel 里关掉这张表。

Windows 普通命令、工作台和插件默认共用 `%LOCALAPPDATA%\rune`。在本地 NTFS 磁盘上使用，避开同步目录、链接和共享目录。目录及文件的访问权限仅限本人、SYSTEM 和 Administrators。FAT/exFAT 不提供所需访问控制。导出和快照请选择已有的私有目录，快照目录须为空。下文的权限位、点目录和 shell 语法适用于 macOS/Linux。PowerShell 用户见[安装与授权](agents.md#windows)。

只读输入表格可选映射盘、UNC 共享或 exFAT。写出电话表仍需本地持久 ACL。OneDrive 同步目录中的表格可能上传到云端，请先核对共享范围。私有库会拒绝已识别的 OneDrive 目录及云占位符，无法识别所有同步工具。检测到目录重定向时会停止，请改用 python.org 的 Python。

[功能限制和自动测试范围](guide.md#windows)

## 广告线索表

### 打开工作台，选择账号
Mac 解压下载的 ZIP 后，双击 `Workbench.command` 处理真实资料。`Demo.command` 只演示合成数据。若 macOS 提示无法验证开发者或无法确认安全，先取消并核实下载来源和脚本内容。仅在确认可信后，进入「系统设置 → 隐私与安全性」，找到刚被拦截的这个文件，点「仍要打开」并确认。不要关闭系统保护。若找不到 Python，请先安装带 SQLite 的 Python 3.9 或更高版本。

首次输入任务名（回车用 `sales`）、行业、来源和不含个人资料的许可依据。再次双击会恢复上次任务。已有窗口时回到原窗口，按 `Ctrl+C` 退出。换任务用 `python3 -I -S -B run.py workbench --task sales`，把末尾任务名换掉。

在导入页或写回页展开「切换或新增账号」。来源以小写英文字母开头，最多 30 位，只用小写字母、数字、下划线和短横线。已有来源可先留空依据，调出上次的内容，核对无误后再确认本次预览。新来源必须填依据。多数编号已在另一账号时先检查表和账号。

本机浏览器可多选文件。每次只提交一份，依次检查、确认或跳过。单份有误时继续处理下一份，最后逐份看结果。需重新选列的文件请单独打开。离开页面会丢失未提交的选择。

### 填好电话表，导回结果
只改「RUNE 跟进」「RUNE 跟进备注」「RUNE 下次联系」。下拉选择状态，或填「已打电话」「加微信了」「签了」「空号」等常用说法。「没人接电话」「占线」「关机」仍为待联系，「电话停机了」对应无效。请核对自动识别的状态。不要在备注或状态里填联系方式，账号后写平台名、中文数字电话和改写的邮箱也会检查。清空备注或日期会删除原值。请保留隐藏校验列和其他原始列，保存为 XLSX。

同一份表可以接着用。保留隐藏的 RUNE 标识列和两处编号，只按整行排序。调整普通列、在最右边加字或改正电话时会提示，原客户资料不会更新。没有原编号时还要靠原联系方式和创建时间核对。多个工作表里只能有一张新版电话表。旧版或缺标识列时重新生成，CSV 请另存为 XLSX。

点「导回跟进」，选账号和副本。核对前后状态、备注、日期。无效格保留工作台原值，其他有效格照收。可填 2026.12.28、2026年12月28日、20261228 或带时刻的完整日期，只取日期。「明天」「下周一」「12月28日」请改成完整日期。

看不懂的说法按原文分组，选一次状态对整组生效，默认先不改。疑含联系方式的格子只报行号。命令行按预览里的 `unknown_groups` 编号，在确认时加 `--set-group 1 contacted`，多组可重复。可选 `waiting`、`contacted`、`interested`、`won`、`invalid_lead`。选择仅限本次。

整行复制、身份不符、未通过或撤回的记录不写跟进。缺行只报原行号，不删除线索。别人在工作台或另一份表里改过，默认保留工作台结果，只有勾选才采用表中值。预览后库有变化要重新预览。

确认时也检查原表的留言、备注和标签。即使不勾选冲突行，明确拒绝仍会排除并拦住同一客户，可能拒绝则暂停写电话，等人确认。身份不明且可能拒绝的行单列，务必先核实并手动处理，核实前不要联系。

在终端先预览，核对后用实际编号替换 `PLAN_ID`。仅在决定采用冲突行时，加 `--accept-rows 2 5` 指明副本行号。

<!-- example: returnPreview -->
```sh
python3 -I -S -B run.py --user-state return-calls sales ~/calls.xlsx --source ads
```
<!-- example: returnConfirm -->
```sh
python3 -I -S -B run.py --user-state return-calls sales ~/calls.xlsx --source ads --apply PLAN_ID
```

### 今天该联系
按本机日期，含逾期，最早的排在前面。明天、3 天后、下周一可直接选。成交、无效和排除暂停提醒，恢复可联系状态后原日期仍在。不装后台程序，不发通知。命令行例子使用版本 0，先核对实际版本。

<!-- example: dueList -->
```sh
python3 -I -S -B run.py --user-state follow sales contacted 1 --expected 0 --next-contact 2027-01-04
python3 -I -S -B run.py --user-state list sales --due
```

### 导入和核对

仅由本人运行 `python3 -I -S -B run.py leads sales`。默认与插件共用目录，打开本次可导入、审核、跟进和导出的本地工作台，不改插件权限。未自动打开时复制终端地址。

非交互示例 `python3 -I -S -B run.py leads sales --business geo --basis synthetic --source ads` 只用于合成练习。已有任务无需行业。真实许可依据请在终端输入。

来源默认 `ads`，每个广告账号固定一个名称，避免编号碰撞、误去重或误撤回。广告表每次最多 5000 行。累计表按来源和编号更新，先核对差异。

工作台默认勾选更新，CLI 确认时加 `--confirm-updates`。同一客户跨广告账号关联，拒绝联系会拦住关联电话。只有人能纠正客服备注造成的排除。

超过上限按日期分段下载，先处理拒绝与撤回。严格表单、工单和普通导入仍限 500 行。新建时选“其他行业”或传 `--business other`，可在本地试词。

CSV 引号错误的 `line` 是该条记录的起始行。混合状态页的两个审核选项均需选择。在已有任务上用 `rescore TASK --add-topic WORD` 或 `--remove-topic WORD` 预览，先备份，确认后加 `--apply PLAN_ID`。

客户留言、备注和标签都会检查。用 `list sales --possible-refusal` 筛出可能拒绝的线索，联系前在工作台详情核对原文。只有人能确认或纠正，原话不变就保留判断。

未确认的疑似拒绝默认不写电话。详情页通过会确认并未拒绝，批量通过不会。

**拖入原表。** 先用合成表 [ad-leads.xlsx](../examples/ad-leads.xlsx) 试。默认来源是自己的广告表单，主题计 50 分。

按意向、求购和推销排序，空留言保留，命中排除词的进待确认。按词筛选其他表选 `--keywords`。是否开口、是否留资、是否自动识别都不表示同意。

请选择正确的工作表（命令行 `--sheet NAME`）。隐藏行会计入。XLSX 最多 256 个压缩条目、解压 32 MiB、24 万单元格，只取公式缓存值。

请将长编号从原系统按文本重新导出，改格式不能补回丢失的数字。

**核对列。** 工作台可改选后重新拖入。保存来源笔记、创意名称、广告计划，计划单列为 `campaign`。

备注、标签仅作客服依据（`staff_note`）。聚光列名参考任务给出的[第三方介绍](https://www.xiao-ad.com/zx/1583.html)，未核对官方格式。巨量、腾讯广告、百度的叫法如客资编号、推广计划、转化时间均为推测。

无编号按小红书号或用户 ID、电话、微信顺序取首个非空值，配创建时间，用库密钥生成假名，缺身份或创建时间而无法生成编号的行会跳过，预览和结果列出数量、行号与原因。全部不完整、缺编号无法登记拒绝或撤回、编号有精度风险时整批停止。保持身份列、时间、来源稳定，值改变会产生不同编号。

不要在列名、工作表名、计划、自由文本中放个人资料。

### 审核与写回

**生成带电话的表。** 在审核列表打开同名入口，再选一次今天的表。核对预填的新路径，重名自动加序号，保存时不覆盖。

或在练习中通过审核后运行 `python3 -I -S -B run.py --state "${LEAD_DIR:?}" writeback leads examples/leads.csv --source ads --output ~/calls.xlsx`。默认仅通过，`--all` 增加待审、待确认，`--waiting-only` 仅取已通过且待联系的行。两者互斥。

追加列跟随工作台语言，CLI 用 `--lang zh|en|ko`，默认简体中文，重名表头加序号。

按来源和编号匹配。标签或备注变化时先检查拒绝。电话、微信或身份列变化会单独提示核对；旧版缺少分列摘要会标明无法比对。

结果按原表行号分类，`changed`、`contact_changed`、`unverified` 都已写入。查看 `missing_approved` 核对该来源已通过却未出现在表里的编号，必要时下载更长时间范围的表。许可不明、拒绝、撤回、排除、过期、清除、来源不对、未匹配或编号重复都不写。

示例重复的 xs001 两行都不写。无结果不建文件。仅复制选中表的表头与符合条件的数据行，保持原列顺序，所有值写成文本，不复制样式、公式或其他工作表。

通过审核不代表取得联系许可。妥善保管含电话的副本，用完删除。

### 累计表和拒绝

**每天重导。** 同来源同编号只新增一次。预览对比脱敏后的留言、背景、广告计划、创意、备注和标签，联系方式只列行号。

空白保留旧值，缺列不改。取消更新仍新增并处理拒绝。确认更新按任务现有规则重新打分，未审重新排队。

保留已通过和排除的决定、跟进和备注。用 `list sales --updated` 或工作台“审核后有更新”复查，留意早于更新的初判。没有编号时，分钟与秒精度可互认，同一分钟多条且缺秒时请按提示行号重新导出含秒或编号的表。

**联系前核对。** 整格拒绝或撤回标签按许可限制确认。自由文字只按常见明确说法判断，可能漏判或误判。

确认导入会把命中记录排除，历史记为 `staff_refusal`。写回独立检查最新原表。手机号、微信或平台用户编号相同会关联，座机和 400 只提示。

列表和详情显示关联编号及状态，最多列出 30 条。副本增加同一客户列，行号指副本。只写待联系时，其他关联记录已跟进的也跳过。

旧库同编号多条时，只采用唯一有人工决定的版本，决定冲突时先复核。

仅整句明确要求停止联系或将本人移出名单、系统时自动排除。对象不明的删除、退订、投诉或另有询价、换渠道的表达只提示“留言或备注可能是拒绝，先看原文”。在详情点“确认拒绝并排除”或“确认并未拒绝”，后者保留审核状态。

人工改回文字导致的排除后，同一线索同一字段不再因相同文字被拦，文字变化时重新检查。整格许可限制仍生效。微信列仅按账号、手机或 QQ 号码关联。

可识别“微信：abc123”和“abc123（微信）”。平台编号按账号格式筛选。请重新导入旧表，清理“同手机”等说明文字误连的客户。

无编号时同时核对旧库假名，两种身份命中不同记录会停止并列出行号。

**核对电话表。** 生成前显示任务中待确认数量，生成时再查原表。即使还没重导，写回也会登记新提醒。

按报告行号查看最新原表，库里的文字可能更早。整页通过不会解除提醒。同一客户的其他线索仍可写出，核对列注明提醒来自哪条线索。

微信列中的 wechat、weixin 等平台名不参与关联，请重导原表清理旧关联。

命令行用 `show sales 1` 取得 `note_version`。看过原表后，将 `VERSION` 换成该值，用 `note-decision sales 1 allow --expected VERSION` 确认并未拒绝，或用 `note-decision sales 1 stop --expected VERSION` 确认拒绝。版本过期时重新核对。

仅本人可在 `writeback` 加 `--include-possible-refusals`，让核对列带提醒的行也写出。此选项不确认提醒，不能绕过明确拒绝或许可限制，`--all` 单独使用也不会解除提醒。

### 来源汇总

**来源汇总。** 一个广告账号固定一个来源。按平台时区填偏移，中国平台通常是 +08:00。

列表显示时分和缩写，详情可复制完整编号并核对偏移。整页审核先核对编号，确认后可撤销。写回页显示完整保存路径，新行先导入并审核。

工作台点来源汇总，或在同一库运行 `summary sales`，默认按账号内计划分组，加 `--group-by source` 按账号汇总。`--format csv --output report.csv` 写入私有目录的新文件。`--since 2026-01-01T00:00:00+08:00 --until 2027-01-01T00:00:00+08:00` 按创建时间左闭右开，缺失用入库时间。

含当前可见表单，排除工单及普通导入。计划缺失归入未记录，`own_ad` 单列自家广告数。跟进只数已通过的当前状态。

通过率 = 通过 ÷（通过 + 排除），未审显示“还没审”，JSON 为 null，CSV 留空。成交率 = 当前成交 ÷ 全组线索。两项分母分别不足 30 时各自提示，超过也不能证明因果或投放回报。

工作台按本机时区选择日期，含首尾两天，最近 7 天和 30 天含今天，选“全部”清除日期。整页确认时可核对至多 96 字的留言摘要，无留言时标注客服备注。

### 命令行练习

只用合成数据，**未用真实平台导出验证**。请在源码根目录开一个终端。以下练习新建任务，保留待确认记录。

只导入有权在本机处理的文件。

**旧库。** 备份后运行 `adopt-ads TASK --source ads`，预览该来源仍待确认的记录，再加 `--apply PLAN_ID` 确认。混用严格表单的来源无法可靠区分，拒绝迁移。

旧记录没有原表校验值，先人工核对原件再重新导入并确认首次绑定。0b32b21 仍可查看、导出摘要，会忽略新标记、密钥及写回功能，旧版重打分和备份会遗漏这些信息，请用新版。

<!-- example: leadPreview -->
```sh
LEAD_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${LEAD_DIR:?}" create leads geo
python3 -I -S -B run.py --state "${LEAD_DIR:?}" intake leads examples/leads.csv --lead-sheet --source ads --basis synthetic
```

预览 `examples/leads.csv` 应列出 5 行、末尾空行 1 行，待审 4、重复 1、过滤 0。第 5 行没有留言。姓名、电话和微信列不保存。核对第 1 行脱敏和第 1–3 行时区。复制 `plan_id` 的 64 位值，在下一段第一行运行后粘贴，再运行其余三行。

<!-- example: leadConfirm -->
```sh
read -r LEAD_PLAN
python3 -I -S -B run.py --state "${LEAD_DIR:?}" intake leads examples/leads.csv --lead-sheet --source ads --basis synthetic --apply "${LEAD_PLAN:?}" --confirm-batch
python3 -I -S -B run.py --state "${LEAD_DIR:?}" intake leads examples/leads.csv --lead-sheet --source ads --basis synthetic
python3 -I -S -B run.py --state "${LEAD_DIR:?}" intake-log leads
```

确认后新增 4，再预览新增 0、重复 5。自家广告模式下，即使用了 `--discard-unmatched`，普通询问仍进待审。

- 仅在 `--lead-sheet` 下自动识别 XLSX/CSV/TSV，最多 12 MiB、5000 行、128 列。支持 UTF-8、GB18030、带 BOM 的 UTF-16。编码不确定或 HTML 文件请另存为带 BOM 的 CSV UTF-8。超限时保留表头拆分，先处理撤回。无时区的时间需提供 `--utc-offset=+09:00` 等真实偏移。文件、映射、偏移等变化须重新预览。
- 自动对应 `source_id`、`text`、`context`、`region`、`language`、`published`、`permission`。缺列或候选冲突时，按报错中的实际表头写 UTF-8 映射文件，例如 `{"text":"咨询原文"}`，用 `--mapping` 指定。相同列名先改名。列名会显示，请勿含个人资料。身份和联系列禁止映射。核对忽略列，尤其是自定义许可列。
- 无许可列时仅由用户在写入时加 `--confirm-batch`。有许可列按行使用 `allowed`、`unknown`（含空白）、`declined`、`withdrawn`。撤回时沿用原任务、来源和原始编号，保留空留言列，预览后用 `--confirm-holds`。拒绝和撤回覆盖同编号全部版本。编号限 `[A-Za-z0-9][A-Za-z0-9_.-]{0,63}`，疑似电话会被拒绝。`XS001` 与 `xs001` 不同。旧快照 `9f8844c` 能读、审、导出大写编号，但严格入口无法按该编号撤回。请用新版线索表。
- 留言及上下文中识别到的电话、带标识的微信号和 QQ、邮箱、常见链接替换为 `[contact removed]`。按处理后的正文和上下文去重。可能漏掉变体或误判数字，请人工核查原表。严格流程对检测到的社交账号只增加 `possible_contact_rows` 提醒，`assess` 拒绝含这些账号的理由。

- 工作台找不到编号、留言或有多个候选时，从下拉框选列，重新选择文件后预览。身份和联系方式列不供选择。JSON 在高级选项内。若全表头都不匹配，先检查编码。韩文 Windows 的 CP949 可能显示乱码，请从原表另存为带 BOM 的 CSV UTF-8。
- 「是否同意联系」等明确许可列按行执行。也接受 Y/N、true/false、已同意、已授权、未同意、未授权、不允许。空白跳过，陌生值停止。疑似许可列必须逐一核实，不能整批覆盖。工作台选择用途，命令行用映射选许可列，只有确定某列无关时才加 `--not-permission "授权日期"`，可重复。排除决定显示在预览并记入导入记录。更改后重新预览。唯一已识别的许可列不能排除。
- 「是否退订」、Do not contact、수신거부 等反向问法会让整批停止。“是”表示拒绝，“否”和空白也不能证明同意。先在原表副本中排除拒绝或退订的行，再删除反向列并重新导出。映射、排除列和整批确认均不能跳过此检查。普通「授权状态」列里的“撤回”仍按行生效。
- 「是否愿意被联系」「可否回访」按行处理，愿意、可以表示同意，不愿意、不可以表示拒绝。待忽略列里只要有一格完整写着“不愿意”、refused、거부 等明确拒绝用语，先确认该列用途。不会在长句里搜词。无许可含义且非空值全是是/否、yes/no、true/false 等的列会列在 `boolean_columns`，请核实它们与同意无关后再继续。
- 5000 行上限不含整行空白。CLI 的 `row` 从表头后第 1 条记录起算，空行占号。无名列全空才忽略。拒绝与撤回仍生效。完整日期和时分可用中文年月日，秒可省略或只写一位。只有日期、只有时间或无效值时不保存时间，预览列出行号。 工作台与写回用原表行号，CLI 导入同时给出 `sheet_row`。工作台预填本机当前 UTC 偏移，按导出地时间修改，清空则不保存无时区的本地时刻。偏移选项不改变编号。
- 编号去掉外层空格、制表符、前导单引号及 `="7312345678"` 这种包装，保留大小写和前导零。科学计数法须从原始数据把编号列设为文本再导出。纯数字仅拦截中国和韩国常见手机号，带分隔符的疑似电话仍拦截。
- 尽量保留金额和日期区间，以及有标识的项目、合同、SKU 和型号。识别微信、QQ、KakaoTalk、Telegram、LINE、抖音、小红书等账号时会参考“微信号是”、ID、冒号和 @ 等标记。无标记的纯字母账号、拆开的号码、薇❤、企鹅号、单独的 TG 或 V 仍可能遗漏。请人工检查遗漏和误删。

<a name="desk"></a>

## 在浏览器里试一遍

从开发版源码根目录运行。两份文件都是内置合成数据。工作台只监听本机回环地址，演示不接收其他文件。

<!-- example: intakeDemo -->
```sh
python3 -I -S -B run.py intake-demo
```

1. 在本机浏览器中打开终端显示的完整地址，保留随机端口和末尾的 `/intake`。点「询问表单」下方的「预览这批数据」。检查输入 13 行、预计新增 4、重复 1、过滤 8。审核列表此时仍为 0。
2. 右侧显示第 7 行 `r1` 已明确拒绝，对本批新增 1 个限制。核对将隐藏 0 条，再勾选并「确认并写入」。如选择「取消预览」，可回到上一步重试。
3. 进入「审核列表」，按地区 `CA` 查询。查看 `g2` 的原文、上下文和 80 分的依据。返回后勾选编号 2，选择从待审改为通过，点「审核所选」。打开通过列表里的「导出已通过记录」，应只有 1 条。下载可跳过。
4. 回到列表，点「表单导入」，预览「撤回清单」。检查 `g2`、`l1` 及影响范围，应隐藏 1 条已通过记录。确认后审核列表剩 3 条，通过数变为 0。再次预览原询问表，预计新增 0 条。

![合成广告表逐行核对新增、重复和更新](media/intake-zh.png)

用 `Ctrl+C` 结束，内存任务随之销毁。下载或已显示的页面不会自动清除。物流可用 `python3 -I -S -B run.py intake-demo logistics`，第一批新增 3、重复 1、过滤 9。

<a name="file"></a>

## 选择本机文件或粘贴表格

下面另建本机练习库。`--intake-source` 和 `--intake-basis` 必须成对指定，授权预览、写入和确认撤回。`--allow-review` 与 `--allow-export` 分别开启审核与跨页下载，可按需省略。未启用表单的 `desk` 不接收上传。

<!-- example: intakeDesk -->
```sh
DESK_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${DESK_DIR:?}" create sales geo --discard-unmatched
python3 -I -S -B run.py --state "${DESK_DIR:?}" desk sales --intake-source web --intake-basis synthetic --allow-review --allow-export
```

选择 `examples/inquiries.csv`，格式选 CSV。也可以选择 TSV 并把下面两行粘贴到文本框。请勿同时上传和粘贴。勾选用途与许可确认，再预览。下例预计新增 1 条，100 分。自定义表头请展开映射区，粘贴映射文件中的 JSON 内容。

<pre>submission_ref	permission	service_request	region
demo_1	allowed	GEO quote	SG</pre>

只保留本次服务的一个待确认预览。新预览、确认、取消、5 分钟到期或同任务同来源的相关数据发生变化后，旧预览失效。切换语言可以重看有效预览。页面显示的限制按每个编号列出，超过两个时展开查看。出现 `plan_changed` 请重新预览。若未收到确认回执，先查记录再决定是否重试。

按 `Ctrl+C` 停止。这个练习库会保留。仍在同一终端时可执行以下命令，复核批次和审核队列。再次启动只需上一段的最后一行。

<!-- example: intakeDeskLog -->
```sh
python3 -I -S -B run.py --state "${DESK_DIR:?}" intake-log sales
python3 -I -S -B run.py --state "${DESK_DIR:?}" list sales
```

## 在独立目录练习

在可信源码目录，用 Bash 或 zsh 在同一终端运行以下命令。`FORM_DIR` 是新的私有练习目录。此流程只读取仓库内的[虚构询问](../examples/inquiries.csv)。默认只预览。

<!-- example: intakeStart -->
```sh
FORM_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${FORM_DIR:?}" create sales geo --discard-unmatched
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries.csv --source web --basis synthetic
```

13 行中新增 4、重复 1、过滤 8。`new_holds` 为 1，对应拒绝处理的 `r1`。`would_hide` 为 0。核对 `rows` 中每行的处置和分数。脚本将用相同参数再次生成预览并提取 `plan_id`。仅对固定合成练习使用这个快捷方法。自己的资料应人工核对预览后把本次编号传给 `--apply`。

在 `rows` 中看 `new_hold`。每个新增限制只标一次，其中列出原数据行号、将隐藏的版本数和已通过数量。命令行按数据行号定位，表头不计入行号。

<!-- example: intakeApply -->
```sh
PLAN="$(python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries.csv --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; print(json.load(sys.stdin)["plan_id"])')"
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries.csv --source web --basis synthetic --apply "${PLAN:?}" --confirm-holds
python3 -I -S -B run.py --state "${FORM_DIR:?}" list sales --region CA
python3 -I -S -B run.py --state "${FORM_DIR:?}" review sales approved 2
python3 -I -S -B run.py --state "${FORM_DIR:?}" export sales
```

`CA` 只有编号 2 的 `g2`，询价加 50 分，业务上下文加 30 分。首次导出包含这 1 条。再次预览原表新增 0 条、重复 5 条。旧预览不可复用。接着预览[撤回样例](../examples/withdrawals.csv)。

<!-- example: intakeWithdraw -->
```sh
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/withdrawals.csv --source web --basis synthetic
```

`new_holds` 为 2。`would_hide` 和 `approved_to_hide` 均为 1，确认后同一来源的 `g2` 将不可见。`l1` 不匹配 GEO，仍阻止该编号日后进入此任务。

<!-- example: intakeConfirm -->
```sh
STOP_PLAN="$(python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/withdrawals.csv --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; print(json.load(sys.stdin)["plan_id"])')"
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/withdrawals.csv --source web --basis synthetic --apply "${STOP_PLAN:?}" --confirm-holds
python3 -I -S -B run.py --state "${FORM_DIR:?}" export sales
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake-log sales
```

现在导出 0 条，队列有 3 条，日志有 2 批。`intake-log` 只列最近 100 批的时间、来源、计数、格式与摘要，不回显原文、文件名或许可说明。摘要仍可关联，不具备防篡改能力。

## 文件与字段

UTF-8 编码，最多 1 MiB、500 条。接受 CSV、制表符分隔的 TSV、JSON 对象或对象数组。只接收字符串值，不读嵌套字段、公式、附件或外部网址内容。文件名没有对应后缀时用 `--format csv`、`--format tsv` 或 `--format json`。从标准输入读取需指定 `-` 和格式。

表单和工单不能跳过无效行。可解析的批次会汇总错误行，全部修正后重新预览。客户原话可以讨论扫码登录、验证码，也可带列表或公式前缀。编号和网址中的长数字不作电话判断，正文与上下文仍会拦截，明确的商品编码（如 HS、HTS、海关编码、税则号、품목코드）最多 10 位。不要提交个人信息。 表单、工单和选文仍拦截疑似电话与无标签长数字，允许有效年月日（如 2026-05-14）、日期区间、日期加时间和带单位的短数量区间（如 1200-1500 kg）。

| Field | Default column | Required |
| --- | --- | --- |
| `source_id` | `submission_ref` | ✓ |
| `permission` | `permission` | ✓ |
| `text` | `service_request` | `allowed` |
| `context` · `region` · `language` · `published` · `url` | Same as field | — |

`--source` 为本地表单名，格式 `[a-z][a-z0-9_-]{0,29}`。示例 `web` 在记录中显示为 `rune_form_web`，这是本地命名，不能证明平台接通。`submission_ref` 是非个人记录编号，格式 `[a-z0-9][a-z0-9_-]{0,63}`，禁止使用账号或联系方式。`published` 必须带时区。`url` 仅可为无查询参数和片段的干净 HTTPS 文本。

`allowed` 才能进入业务评分。空值和 `unknown` 跳过，同批同编号有不明确许可时一并跳过。`declined` 和 `withdrawn` 优先于允许，均会阻止该编号今后导入。任何新增限制都需明确给出 `--confirm-holds`。若许可说明、数据、规则、受影响的审核历史或同源批次有变化，返回 `plan_changed`，请重新预览。

自定义表头时，用[映射文件](../examples/inquiry-map.json)指定内部字段对应的[源列名称](../examples/inquiries-zh.csv)。缺少必要列、重复列、额外列或异常值会拒绝整批，不自动猜测。以下示例预计新增 1 条、80 分。

<!-- example: intakeMap -->
```sh
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries-zh.csv --source store --basis synthetic --mapping examples/inquiry-map.json
```

## 撤回边界

确认后，同一数据库、任务、来源名和编号的全部表单版本立即退出当前版本的列表、详情、审核、MCP 和后续导出。不能在界面中恢复。不会删除 SQLite 中的原文和历史，也不影响其他任务、不同来源、旧备份、先前下载或已经返回的内容。旧版 `0.1.0` 不识别限制，切勿用它读取已升级数据库。不同渠道的数据无法自动关联。

仅在确认写入时创建扩展表。通用 `import` 不解释许可列，`rune_form_` 前缀专供此流程。遇到敏感资料、用途不明、实际平台授权或删除义务时先停止。详情见[安全政策](../SECURITY.md#zh)。

**升级冲突**　旧库里如果有同一任务、同名平台但未关联表单的记录，预览和写入都会返回 `source_conflict`。先停止，核对旧记录和此前的导出，不要把它当作已撤回。程序不会猜测旧数据的许可或修改其审核状态。新练习可使用空白私有库。
