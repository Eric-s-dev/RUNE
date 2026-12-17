**简体中文** · [English](intake.en.md) · [한국어](intake.ko.md)　·　[README](../README.md)

# 授权表单与撤回

把自有表单或主动询问的最小化导出文件转成可审核的记录。先核实用途，移除个人资料、登录信息和多余列。只使用获准处理的非个人资料。文件中的许可是操作者声明，软件无法证明授权。审核通过也不会联系任何人。

## 在独立目录练习

在可信源码目录，用 Bash 或 zsh 在同一终端运行以下命令。`FORM_DIR` 是新的私有练习目录。此流程只读取仓库内的[虚构询问](../examples/inquiries.csv)。默认只预览。

<!-- example: intakeStart -->
```sh
FORM_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
python3 -I -S -B run.py --state "${FORM_DIR:?}" create sales geo
python3 -I -S -B run.py --state "${FORM_DIR:?}" intake sales examples/inquiries.csv --source web --basis synthetic
```

13 行中新增 4、重复 1、过滤 8。`new_holds` 为 1，对应拒绝处理的 `r1`。`would_hide` 为 0。核对 `rows` 中每行的处置和分数。脚本将用相同参数再次生成预览并提取 `plan_id`。仅对固定合成练习使用这个快捷方法。自己的资料应人工核对预览后把本次编号传给 `--apply`。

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
