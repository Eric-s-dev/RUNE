**简体中文** · [English](lifecycle.en.md) · [한국어](lifecycle.ko.md)　·　[首页](../README.md)

# 审计、保留期限与删除

Windows 待验证。工作台与命令行默认使用 `%LOCALAPPDATA%\rune` 的本机 ACL，权限位说明仅适用于 macOS/Linux。系统启动默认浏览器时可能在浏览器进程参数或历史中留下临时地址。仅在可信个人电脑使用。清空前退出所有会话，确认路径后仅删除自己的数据目录。

`Workbench.command` 把上次任务和来源记在 `desk_settings`，工作台按任务、来源把许可依据记在 `ad_sources`。只填非个人代号。设置随 `local.sqlite` 存在本机私有数据目录，文件权限 `0600`。`snapshot` 包含设置、日期、跟进和校验密钥，不含 `.desk.lock` 或电话表。备份同样要保密。删除任务会清掉该任务设置。删除某条线索不会清除整个来源的依据。

`call_versions` 只记最后写入这条跟进的电话表批次和版本，随跟进一起删除。`ddf02b9` 的库可直接打开，旧表需重新生成。

`follow_dates` 随跟进记录清除。撤回和到期先停止显示，清除或删除任务时移除。跟进日期为空时不返回 `next_contact`。电话表追加跟进备注、下次联系和隐藏的 `RUNE v2` 校验列。`31a4932` 可读取新库，忽略日期和设置，生成的旧表不能导回。切勿用旧版继续写库。备份之外的副本另行清理。

先在可信的单用户电脑上使用本项目的合成数据。撤回立即限制后续访问，到期按查询时间隐藏记录，删除则需要另行确认。三者的作用不同。本页只演示预览，命令不会删除数据。先确认 `local_lifecycle.schema` 为 `rune.lifecycle.v1`。不要用缺少该标记的旧版程序读取同一个库。

<!-- example: lifeSetup -->
```sh
python3 -I -S -B run.py sources
python3 -I -S -B tests/lifecycle.py
```

## 在新目录中预览

在源码根目录的同一个终端运行。`--operator` 必须放在子命令之前，用不含姓名、联系方式或密钥的本地代号。例如给每位审核人或自动化进程分配不同的代号。

<!-- example: lifePreview -->
```sh
umask 077
LIFE_DIR="$(mktemp -d)"
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a create trial geo
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a import trial examples/demo.json --basis synthetic
python3 -I -S -B run.py --state "${LIFE_DIR:?}" audit trial --after 0 --limit 100
python3 -I -S -B run.py --state "${LIFE_DIR:?}" retention trial
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a retention trial --days 30
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a purge trial --id 1
python3 -I -S -B run.py --state "${LIFE_DIR:?}" --operator demo-a purge trial --withdrawn
```

预期新增 5 条，审计中有 1 次建任务和 5 次写入，初始 `days` 为空。30 天方案此时应有 0 条到期。单条删除预览应有 `would_erase` 为 1，撤回预览为 0。独立练习目录会保留，勿提交到仓库。

## 哪些操作有记录

- `audit` 按递增编号分页，用上一页末尾的编号作为 `--after`。每次最多 500 条。记录建任务、新增、表单与工单批次、限制、修订、审核、选文、浏览器交接、期限变更与删除。仅记录时间、入口、代号、操作、必要的状态或计数、编号和部分操作的摘要值。不会复制原文、依据或审核备注。不会追踪每次阅读或下载。
- `assess` 只在首次写入时建表。审计只记初判类别变化，不存理由。初判随证据版本保存，修订不继承。隐藏、撤回或到期后无法读取或修改该建议，清除时连同理由删除。快照独立保留当时的内容。
- 代号是本地自报标记，不提供身份验证或防篡改。省略时，每个连接获得临时 `session-` 代号，不能跨次识别人员。旧记录不补造操作者。需要归属时，启动工作台或 MCP 时指定代号，同一进程共用。网页、导入文件和模型调用不能覆盖它。MCP 和工作台没有审计查询、期限配置或删除按钮。

## 确认前核对

1. 用 `retention` 查看当前期限。默认未设置。`--days` 可设 1 至 3650 个 24 小时，从每条记录入库的 UTC 时刻起算，不使用来源发布时间。确认后只允许缩短或维持。先检查 `expired` 和 `approved_expired`。复核无误后，在原期限预览命令末尾加 `--apply PLAN_ID`，用刚才返回的 `plan_id` 替代占位符。到期项从查询、详情、计数、审核和后续导出中移除。没有后台删除进程，依赖可信系统时钟。
2. `purge` 只能选择一种范围。`--id` 针对普通输入的一条记录，表单或工单则覆盖同一任务、类型、来源和编号的所有版本并永久限制该编号。`--withdrawn` 处理已拒绝或撤回的记录。`--expired` 要求已启用期限。后两项每次最多 500 条。`more` 为真时，重新预览下一批。按编号操作不会拆分同一组，`ids_truncated` 表示只显示了前 500 个编号。
3. 检查数据库、任务、范围、编号、总数和 `approved`。确认拥有删除授权之后，才在原删除预览命令后加 `--apply PLAN_ID --confirm-erase`。必须使用同一操作者。`plan_changed` 时停止并重新审查，不能自动重试。成功时 `erased` 是实际删除数。再次检查审计和查询。用户有权决定是否执行，本教程不自动确认。

## 删除边界

从当前 SQLite 库删除记录、证据、身份字段、依据、关联键和审核备注。保留防止重放的指纹、编号、限制摘要、工单版本水位、审计与统计。这些元数据仍应保密。普通输入仅阻止完全相同的去重指纹重新入库，修改后的内容、其他来源或任务可能再次进入。到期的工单仍可接收获准的新版本。

此操作不清理原始文件、其他数据库、快照、旧下载、已打开页面、宿主缓存、浏览器授权策略中的网址、任务配置或发送给模型的内容。SQLite 启用 `secure_delete` 也不保证磁盘、日志或备份的物理擦除。请单独核查这些副本和权限。参阅[安全边界](../SECURITY.md#zh)和[工单版本](support.md)。

## 删除整个任务

关闭其他会话。仅本人在原库使用 `--operator owner delete-task sales` 预览，检查数量，重复命令加 `--apply PLAN_ID --confirm-erase`。若有拒绝、撤回或已清除记录，重新导入会失去原限制，必须另加 `--confirm-holds`。也可用 `leads sales --allow-delete` 或 `desk sales --allow-delete` 启动，在列表底部预览并分别确认。默认关闭，重新启动可撤销此权限。代理无此权限。

整库中此任务的证据、备注、审核、审计和限制不可恢复，删除审计仅保留数量。其他任务、共享密钥、备份和导出仍在。重建同名任务后旧会话报 `task_changed_reconnect`。计划变化须重试。若出现 `deleted_close_readers_checkpoint_required`，任务已删除，请关闭全部连接以完成 WAL 清理。不要用旧版继续写入。
