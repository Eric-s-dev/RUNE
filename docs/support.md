**简体中文** · [English](support.en.md) · [한국어](support.ko.md)　·　[README](../README.md)

# 客服工单的导入、修订和撤回

本页固定练习用 `--discard-unmatched` 保持示例编号与数量。新任务省略此选项时，获准但未命中业务关键词的内容会进入 `unmatched`，详见[默认队列](../README.md#queue)。

客服问了「需要 GEO 报价吗」，客户只问「多少钱」。这张工单应该命中 GEO 吗？本例会跳过它。只有获准处理的客户发言会参与评分，客服和系统消息的正文不进入证据。

本地开发版 `0.2.0-dev.20261227`，只用自制合成数据验证。需要含 SQLite 的 Python ≥ 3.9、UTF-8 终端和 zsh 或 Bash。从源码根目录运行。无需安装依赖、登录或提供密钥。不要把原始聊天、个人信息、内部备注或凭据交给程序。

多个早期开发快照曾共用 `0.2.0`。打开工单库前，运行 `python3 -I -S -B run.py intake --help` 确认有 `--kind {form,support}`，再用 `python3 -I -S -B run.py sources` 确认 `local_intake.schema` 为 `rune.intake.v1`。缺少任一项时请停止，保留原库和备份，换用包含这两项的源码。

[浏览器演示](#demo) · [命令行练习](#cli) · [上传或粘贴](#file) · [字段](#schema) · [常见错误](#errors) · [单条表单](intake.md)

<a name="demo"></a>

## 在内存中练习三批工单

<!-- example: supportDemo -->
```sh
python3 -I -S -B run.py intake-demo --kind support
```

在同一台电脑打开终端打印的完整回环地址。地址包含临时访问令牌，别分享。右上角可切换语言。退出进程会清空这次演示，浏览器中已下载的文件仍会保留。

![GEO 工单导入预览。10 张工单中有 3 张待新增](media/support-zh.png)

1. **首次导入**　预览 [cases.csv](../examples/cases.csv)。15 行归为 10 张工单，忽略 3 条客服或系统回复，折叠 1 条重复发言。预计新增 3 张、重复工单 0 张、过滤 7 张。确认 `r1` 的拒绝限制并写入。
2. **审核证据**　打开审核列表，在 #1 查看客户第 1、3 次发言。第 1 次提到 AI 搜索，第 3 次问报价，因此背景得 30 分、意向得 50 分。确认通过 #1，查看「导出已通过」中的 1 条。当前页快照还可能含待审或已排除记录。
3. **修改需求**　返回工单导入，预览 [case-updates.csv](../examples/case-updates.csv)。右侧应显示替换 1 条、已通过 1 条。确认替换，#1 退出，#4 以 100 分进入待审，已通过清单归零。通过 #4。
4. **撤回**　返回并预览 [case-withdrawals.csv](../examples/case-withdrawals.csv)。确认两个编号的限制。当前任务只隐藏 1 条，剩 2 条，已通过清单归零。再次预览首次文件应新增 0 条。按 `Ctrl+C` 退出。

使用下方命令练习物流。业务切换到物流后，`l1`、`l2`、`l3` 分别对应 GEO 的 `g1`、`g2`、`g3`。两组按入库顺序的初始得分都是 80、100、50。物流 #1 以第 1、2 次发言中的「跨境运输」和「怎么收费」得 80 分。第 2 版的最后一句「海运到釜山可以报价吗？」同时命中主题和意向，因此 #4 得 100 分。单纯「海运报价已收到」仅匹配主题，得 50 分。地区来自输入字段，程序不推断位置。

在新建的物流任务中，「已取消海运申请报价」得 50 分。详情中的 `reasons.intent_ignore` 会列出「申请报价」。同一句再写「这次请报价」仍能得 100 分。例外短语无法识别所有否定或历史陈述，仍要人工阅读原文。

<!-- example: supportCargo -->
```sh
python3 -I -S -B run.py intake-demo logistics --kind support
```

<a name="cli"></a>

## 在同一个终端中逐步验证

在仓库内新建私有练习目录。以下预览会把完整计划显示到标准错误，并将同一次预览的 `plan_id` 放进变量。每次先停下来核对，不要一次粘贴所有代码块。任何命令报错都先停止。编号以空库为前提。

<!-- example: supportStart -->
```sh
TICKET_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${TICKET_DIR:?}" create sales geo --discard-unmatched
FIRST="$(python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/cases.csv --kind support --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps(d,indent=2),file=sys.stderr); print(d["plan_id"])')"
```

首次计划应显示 `input_rows=15`、`received=10`、`would_add=3`、`new_holds=1`、`would_hide=0`。`rows` 以工单为单位，`input_rows` 数组指向原始数据行，从 1 起算，不含表头。

<!-- example: supportApply -->
```sh
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/cases.csv --kind support --source web --basis synthetic --apply "${FIRST:?}" --confirm-holds
python3 -I -S -B run.py --state "${TICKET_DIR:?}" show sales 1
python3 -I -S -B run.py --state "${TICKET_DIR:?}" review sales approved 1
python3 -I -S -B run.py --state "${TICKET_DIR:?}" export sales
```

检查 `support.revision` 为 1，`support.customer_turns` 为 `[1,3]`。通过后导出 1 条。再预览修订批次。

<!-- example: supportPreview -->
```sh
NEXT="$(python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/case-updates.csv --kind support --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps(d,indent=2),file=sys.stderr); print(d["plan_id"])')"
```

核对 `would_replace=1` 和 `approved_to_replace=1`。以下操作退出旧版本，查看新证据，在再次通过前检查导出结果为空。

<!-- example: supportUpdate -->
```sh
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/case-updates.csv --kind support --source web --basis synthetic --apply "${NEXT:?}" --confirm-updates
python3 -I -S -B run.py --state "${TICKET_DIR:?}" show sales 4
python3 -I -S -B run.py --state "${TICKET_DIR:?}" export sales
python3 -I -S -B run.py --state "${TICKET_DIR:?}" review sales approved 4
```

预览撤回批次。

<!-- example: supportStop -->
```sh
STOP="$(python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/case-withdrawals.csv --kind support --source web --basis synthetic | python3 -I -S -B -c 'import json,sys; d=json.load(sys.stdin); print(json.dumps(d,indent=2),file=sys.stderr); print(d["plan_id"])')"
```

确认 `new_holds=2`、`would_hide=1`、`approved_to_hide=1`。再执行下方命令。

<!-- example: supportWithdraw -->
```sh
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/case-withdrawals.csv --kind support --source web --basis synthetic --apply "${STOP:?}" --confirm-holds
python3 -I -S -B run.py --state "${TICKET_DIR:?}" list sales
python3 -I -S -B run.py --state "${TICKET_DIR:?}" export sales
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake-log sales
python3 -I -S -B run.py --state "${TICKET_DIR:?}" intake sales examples/cases.csv --kind support --source web --basis synthetic
```

预期列表 2 条、导出 0 条、确认日志 3 批。最后一步仅预览，`would_add=0`。`intake-log` 返回该任务最近 100 个批次，含来源、摘要、计划和依据的散列，不含消息正文。

<a name="file"></a>

## 在独立练习库上传或粘贴

<!-- example: supportDesk -->
```sh
DESK_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${DESK_DIR:?}" create sales geo --discard-unmatched
python3 -I -S -B run.py --state "${DESK_DIR:?}" desk sales --intake-kind support --intake-source web --intake-basis synthetic --allow-review --allow-export
```

打开打印的完整地址。选择文件 `examples/cases.csv` 和 CSV，或切换到 JSON，只粘贴下方两条客户发言。请先核实用途，勾选确认后预览。JSON 示例对应一张 80 分的工单。选文件和粘贴只能用一种。

<!-- example: supportPaste -->
```json
[
  {
    "ticket_ref": "example_1",
    "permission": "allowed",
    "revision": "1",
    "turn": "1",
    "role": "customer",
    "message": "Our team needs an AI search audit."
  },
  {
    "ticket_ref": "example_1",
    "permission": "allowed",
    "revision": "1",
    "turn": "3",
    "role": "customer",
    "message": "Could you send a quote?"
  }
]
```

`--intake-kind support` 在启动时固定格式。`--intake-source` 与 `--intake-basis` 必须同时给出，允许确认写入、限制及替换。`--allow-review` 和 `--allow-export` 分别开启审核和跨页导出。预览只有一个，5 分钟过期。`Ctrl+C` 停止服务，练习库仍保留在 `DESK_DIR`。

<a name="schema"></a>

## 每张工单提供一个完整版本

UTF-8，最大 1 MiB，每批 1 至 500 行。支持 CSV、TSV、JSON 对象或对象数组，所有单元格均为字符串。用 `--format` 指定格式，`--mapping` 指定从下表字段到实际列名的一对一 JSON 对象文件。未知列会被拒绝。

表单和工单不能跳过无效行。可解析的批次会汇总错误行，全部修正后重新预览。客户原话可以讨论扫码登录、验证码，也可带列表或公式前缀。编号和网址中的长数字不作电话判断，正文与上下文仍会拦截，明确的商品编码（如 HS、HTS、海关编码、税则号、품목코드）最多 10 位。不要提交个人信息。 表单、工单和选文仍拦截疑似电话与无标签长数字，允许有效年月日（如 2026-05-14）、日期区间、日期加时间和带单位的短数量区间（如 1200-1500 kg）。

| 字段 | 规则 |
| --- | --- |
| `ticket_ref` | 必填。业务内稳定的非个人代号，格式 `[a-z0-9][a-z0-9_-]{0,63}`。禁止用账号或联系方式。 |
| `permission` | 必填列。仅 `allowed` 可评分。客户行留空或 `unknown` 会跳过这批中的整张工单，旧版状态不变。 |
| `declined` / `withdrawn` | 上一列的取值，优先于任何其他行。只需编号和许可两列。首次限制须确认，后续同范围内的重放被阻止。 |
| `revision` / `turn` | 获准客户行必填。两者都是 1–9 位正整数文本，不带前导零。各发言用同一版本。按发言序号排序，允许跳号，相同发言只计一次。 |
| `role` / `message` | 获准客户行填 `customer` 和正文。`staff`、`system` 正文不参与。每条最多 4000 字符。完整历史用于匹配和版本识别。前文只存最近 1024 字符，截断时标记 `context_truncated`。 |
| `region` / `language` | 可选。非空地区须一致，语言取最后一条。 |
| `published` / `url` | 可选。时间含时区且不倒序，展示最后一条的时间。非空链接须一致，只接受经过检查的 HTTPS 证据地址，无查询参数或片段，不会访问。 |

**作用范围**　`--source` 须符合 `[a-z][a-z0-9_-]{0,29}`。同一数据库、任务、输入类型、来源和工单编号内生效。示例中的 `support:web` 与 `rune_case_web` 都是本地标识。相同编号的表单、其他来源和通用导入各自独立。别用更换来源名的方式重导受限数据。

**修订与留存**　每次提交完整摘要。程序无法判断缺失的发言或核实许可。内容、发言序号和元数据不变时，较高版本推进版本号并保留审批。实质变化会使旧版退出，即使新版不再匹配。匹配的新版重新待审。过滤的已许可版本会保留去重摘要和版本信息。撤回限制与旧证据留在 SQLite，旧副本、缓存和聊天记录需另行处理。不要用 `0.1.0` 打开该数据库或备份。

<a name="errors"></a>

## 遇到这些情况请停下核对

| 结果 | 如何处理 |
| --- | --- |
| `confirm_holds_required` / `confirm_updates_required` | 逐项核对。涉及两种变化时，分别确认 `--confirm-holds` 和 `--confirm-updates`。任一缺失都不会写入整批。 |
| `plan_changed` | 数据、依据、相关状态或预览已变化。重新预览。不要重用旧编号。 |
| `stale_revision` / `revision_conflict` | 前者跳过旧版本，后者表示同版不同内容，整批拒绝。核对来源的真实版本。 |
| `mixed_revisions` / `turn_conflict` / `turn_time_conflict` | 只提供同版摘要，核实重复序号与时间顺序。 |
| `source_conflict` / `incomplete_intake_schema` | 停止导入，隔离并检查数据库及备份。不要尝试覆盖或绕过。 |
| `unsafe_cell` / `sensitive_or_markup` | 不要上传该数据。先在源端核实与清理。自动检查会漏检。 |

[MCP](agents.md) 可以按权限查询，不能导入、替换或撤回工单。审批仅代表本地判断。此流程没有连接平台或客服账户，也不发送消息。详见[覆盖清单](coverage.md)、[安全政策](../SECURITY.md#zh)与[验收](acceptance.md#zh)。
