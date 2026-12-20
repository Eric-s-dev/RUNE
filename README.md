**简体中文** · [English](README.en.md) · [한국어](README.ko.md)

# <img src="docs/media/rune.svg" width="40" height="40" alt=""> RUNE — Reach Users, No Exceptions
把下载的广告线索表直接拖进工作台。按意向审核后，再选一次原表，就能生成带电话的 Excel 副本。

**开发版 0.2.0-dev.20261225**。不会自动去平台找客户，也不会发消息。平台接入仍在计划中。公开版 `v0.1.0` 不含下列新功能。

| 能做 | 还不能做 |
| --- | --- |
| 导入 CSV、去重、按行业词初筛 | 登录平台、监控新评论 |
| 查看证据、人工审核、导出通过的摘要 | 判断成交概率、自动联系客户 |
| 导入广告线索表、记跟进结果、导出新通过的线索 | 读取广告账号、自动判断成交 |

从项目目录运行 `python3 -I -S -B run.py leads sales`，与插件共用目录。首次选行业，每次输入许可依据。拖入 XLSX、CSV 或 TSV，核对表头、许可和编号。默认自家广告，其他表改选按词筛选。按广告账号区分 `--source`。写回默认只含通过行，通过不代表获准联系，请保管并及时删除副本。按 `Ctrl+C` 退出。 在列表点「生成带电话的表」，可选只写待联系。备注和计划名可搜索。请核对联系方式变化和缺少的已通过编号。 整页审核可预览、撤销，详情可连审。用 `summary sales` 看来源与计划。旧任务用 `rescore` 预览新词。仅本人可用 `--allow-delete` 开启删除，删除会丢失撤回限制。 广告表每次最多 5000 行。累计表按来源和编号更新，先核对差异。工作台默认勾选更新，CLI 确认时加 `--confirm-updates`。同一客户跨广告账号关联，拒绝联系会拦住关联电话。只有人能纠正客服备注造成的排除。 客户留言、备注和标签都会检查。用 `list sales --possible-refusal` 筛出可能拒绝的线索，联系前在工作台详情核对原文。只有人能确认或纠正，原话不变就保留判断。未确认的疑似拒绝默认不写电话。详情页通过会确认并未拒绝，批量通过不会。
## 装进你的 agent
用 macOS 或 Linux，确保应用能找到带 SQLite 的 `python3` 3.9 以上版本。选一款，在终端运行对应命令。

**Claude Code**
<!-- example: installClaude -->
```sh
claude plugin marketplace add Eric-s-dev/RUNE
claude plugin install rune@rune-local
claude plugin list --json
claude mcp list
```
**Codex**
<!-- example: installCodex -->
```sh
codex plugin marketplace add Eric-s-dev/RUNE
codex plugin add rune@rune-local
codex plugin list --json
codex mcp get rune --json
```
**Antigravity**
<!-- example: agyInstall -->
```sh
(
  set -eu
  ref=main
  tmp=$(mktemp -d)
  trap 'rm -rf -- "$tmp"' EXIT
  mkdir "$tmp/package"
  curl -fsSL "https://github.com/Eric-s-dev/RUNE/archive/refs/heads/$ref.tar.gz" -o "$tmp/source.tar.gz"
  tar -xzf "$tmp/source.tar.gz" --strip-components=1 -C "$tmp/package"
  agy plugin validate "$tmp/package" --strict --json
  agy plugin install "$tmp/package"
)
agy plugin list --json
```
确认列表有 `rune` 且已启用。重启应用，亲自检查信任提示，然后说“用 RUNE 调用 `list_tasks`”。能返回列表就连上了，首次可以为空。
2026-12-19 在隔离配置中安装实测。Claude Code 显示 `plugin:rune:rune … ✔ Connected`。Codex 0.178.0 列出 6 个插件工具。Antigravity 仅确认安装和注册，连接未证实。[测试范围](docs/host-tests.md#observe)
- “我做展会搭建。请提几组词，试几句虚构留言，等我确认再建任务。” 现在插件默认有 7 个工具，含只读试算 `preview_profile`。
- “建一个跨境物流任务，叫 cargo，保留待确认记录。”
- “只预览我提供的询问，告诉我重复和待确认各有多少，等我确认。”
- “帮我看看 cargo 哪些是客户，待确认也要查。只给初判，别审核或导出。”

默认可查全库和建空任务。要审核和导出，**由你自己**运行下方 Codex 命令，或复制 [Claude Code、Antigravity 及添加导入的命令](docs/agents.md#grants)。`grant set` 整份替换权限，之后关闭旧会话再重连。`--allow-review` 允许改审核状态，`--selection-basis` 用许可依据开启逐条选文导入。 宿主 agent 的初判未经核实。仅保存初判时，把下方的 `--allow-review --allow-export` 换成 `--allow-assess`。
<!-- example: grantCodexReview -->
```sh
root=$(codex mcp get rune --json | python3 -I -S -B -c 'import json,sys; print(json.load(sys.stdin)["transport"]["cwd"] or "")') && python3 -I -S -B "${root:?}/run.py" grant set --allow-review --allow-export --operator desk-a
```
数据默认在 `~/.local/share/rune`。卸载时选对应一行，保留数据。

- Claude Code · `claude plugin uninstall rune@rune-local` → `claude plugin marketplace remove rune-local`
- Codex · `codex plugin remove rune@rune-local` → `codex plugin marketplace remove rune-local`
- Antigravity · `agy plugin uninstall rune`

<a name="demo"></a>
## 不装插件也能先试
下载 [ZIP](https://github.com/Eric-s-dev/RUNE/archive/refs/heads/main.zip) 并进入解压目录，或用 Git。以下命令都在含 `run.py` 的目录运行。
<!-- example: clone -->
```sh
git clone --branch main --single-branch https://github.com/Eric-s-dev/RUNE.git
cd RUNE
```
先用 `python3 -I -S -B run.py --version` 核对上面的开发版号。以下演示只用合成数据，无需账号。
<!-- example: demo -->
```sh
python3 -I -S -B run.py demo
```
![中文离线工作台，展示 5 条合成询问、命中词、分数和待审状态](docs/media/desk-zh.png)

1. 打开终端显示的完整 `http://127.0.0.1` 地址，包含随机端口、路径和末尾的 `/`。程序不会自动打开浏览器。界面默认使用简体中文，右上角可切换语言。
2. 在「地区」填入 `CA`，点「查询 / 刷新」，再点「查看」。应当只看到 1 条询价，得分 **80**。
3. 返回列表，勾选这条。保留下方两个默认值「当前状态＝待审」「改为＝通过」，点「审核所选」，再点「返回列表」。共 5 条，待审 4 条。
4. 点「通过」，选择「导出已通过记录」。确认跨页合计为 1 条，选择 JSON 或 CSV 下载。若要核对证据，请在详情中看原文。下载的摘要最多含 240 字正文。
5. 按 `Ctrl+C` 停止服务。演示使用内存数据库，退出后重置。浏览器另行下载的摘要会保留。

<a name="queue"></a>
## 用自己的数据
只用获准的非个人资料，先清除联系方式。用 UTF-8 CSV，首行列名不要重复。`source_id` 和 `url` 至少填一个。

| 列名 | 要求 | 格式与字符上限 | 示例 |
| --- | --- | --- | --- |
| `platform` | 必填 | 英文字母开头，可含数字、下划线、短横线，40 | `inbox` |
| `text` | 必填 | 非空原文，4000 | `AI search quote` |
| `source_id` | 二选一 | 来源编号，200，开头禁用 `=+-@` | `q1` |
| `url` | 二选一 | HTTPS，小写主机名，无参数、片段、端口或账号，1024 | `https://example.invalid/q` |
| `context` | 可选 | 相关背景，1024 | `AI search` |
| `region` | 可选 | 地区文字，200 | `CA` |
| `language` | 可选 | 语言文字，200 | `en` |
| `published` | 可选 | ISO 8601，含秒和时区，最多 32 | `2026-01-01T00:00:00Z` |
| `heat` | 可选 | 非负整数，1–9 位 | `12` |
| `alias` | 可选 | 虚构别名，200 | `sample` |
| `bio` | 可选 | 非个人简介，200 | `team` |
| `author_ref` | 可选 | 小写字母开头，可含小写英文字母、数字、下划线和短横线，40 | `team-a` |

将下面的练习数据另存为 `trial.csv`。在同一终端依次运行。以下编号按空库计算，已有数据时先查列表，用实际编号替换示例编号。`--user-state` 让终端和插件共用数据库，练习记录会留在里面，真实资料请另建任务。真实资料要把 `synthetic` 换成自己的许可依据。
<!-- example: trial -->
```csv
platform,source_id,text
inbox,q1,AI search quote
inbox,q2,How much for a booth?
```
<!-- example: previewTrial -->
```sh
python3 -I -S -B run.py --user-state create leads geo
python3 -I -S -B run.py --user-state import leads trial.csv --basis synthetic --dry-run
```
预览应显示 `would_add=2`、`unmatched=1`。确认无误且文件未变，再执行下面的写入命令。真实批次可[锁定预览](docs/guide.md#plan)。
<!-- example: confirmTrial -->
```sh
python3 -I -S -B run.py --user-state import leads trial.csv --basis synthetic
python3 -I -S -B run.py --user-state list leads
python3 -I -S -B run.py --user-state list leads --status unmatched
python3 -I -S -B run.py --user-state show leads 1
```
新增 2 条。普通列表 1 条，`q1` 得 100 分。另有 1 条“待确认” `q2`，原文和背景都没提到业务词。客户可能换了说法，所以要单独看。关键词只做初筛，普通列表也会有无关内容。确认编号 1 的原文后再通过，导出 1 条。
<!-- example: exportTrial -->
```sh
python3 -I -S -B run.py --user-state review leads approved 1 --expected pending
OUT=$(mktemp -d "$HOME/rune-export.XXXXXXXX")
python3 -I -S -B run.py --user-state export leads --format csv --output "${OUT:?}/approved.csv"
echo "${OUT:?}"
```
## 换成自己的行业
插件可直接[试词再建任务](docs/guide.md#industry)，工作台可选“其他行业”。沿用文件方式时，以下展会搭建词表保存为 `events.json`，不会自动补通用词。
<!-- example: events -->
```json
{"events":{"topics":["booth"],"intent":["how much"],"exclude":["hiring"]}}
```
<!-- example: fair -->
```sh
python3 -I -S -B run.py --user-state create fair events --profiles events.json
python3 -I -S -B run.py --user-state import fair trial.csv --basis synthetic --dry-run
```
同样预计新增 2 条，待确认 1 条。确认后导入。
<!-- example: fairConfirm -->
```sh
python3 -I -S -B run.py --user-state import fair trial.csv --basis synthetic
python3 -I -S -B run.py --user-state list fair
```
现在普通列表只有 `q2`，得 100 分。文件修改不会自动更新已有任务。先备份，再用 [`rescore`](docs/guide.md#industry) 预览词表增删，确认后才生效。
## 数据、备份和删除
插件和 `--user-state` 优先用绝对路径 `$XDG_DATA_HOME/rune`，否则用 `~/.local/share/rune`。实测 Codex 会过滤这个变量，建议各端都用默认位置。普通命令默认用源码旁的 `.state`。数据库未加密，先退出所有会话再备份。
<!-- example: saveTrial -->
```sh
BACKUP=$(mktemp -d "$HOME/rune-backup.XXXXXXXX")
python3 -I -S -B run.py --user-state snapshot "${BACKUP:?}"
echo "${BACKUP:?}"
```
空库从头练习后，备份有 2 个任务、4 条记录、1 次审核，不含授权。升级和卸载保留 `local.sqlite` 和 `plugin-grants.json`，重装会恢复权限。彻底删除时先退出应用，核对位置，仅删除自己的 `rune` 数据目录，另清理输入、备份和导出。[升级与迁移](docs/agents.md#plugins)
## 常见问题
- **Windows**　暂不支持。RUNE 依赖 macOS 和 Linux 的文件权限机制。WSL 未测。
- **找不到 Python 或版本过低**　用 `python3 --version` 检查，在应用的 `PATH` 中放入带 SQLite 的 Python 3.9 以上版本，重启。
- **没有工具**　检查安装列表、启用状态和信任提示，重启应用。Antigravity 连接仍待验证。
- **列表为空**　检查任务、数据目录、筛选和待确认列表。演示退出后不会保留。
- **权限被拒**　确认目录归自己且仅本人可访问。核对授权后重新连接。
- **页面打不开**　保持终端运行，复制本次完整地址和结尾的斜杠。
## 平台接入和限制
插件没有在线平台连接。独立终端命令 [`connect-instagram`](docs/connect-instagram.md) 和 [`connect-youtube`](docs/connect-youtube.md) 需本人凭据和确认，尚未实测。不要把凭据交给模型。应用可能把工具结果发给模型，纯离线请用本地命令或浏览器演示。
## 更多文档、贡献与许可
[操作手册与演练](docs/guide.md#preflight)涵盖[表单](docs/intake.md)、[工单](docs/support.md)、[渠道样例](docs/channels.md)、[TED](docs/ted-search.md) 和[浏览器选文](docs/browser.md)。 [广告线索表](docs/intake.md#leads) · [编号查找、跟进与新通过批次](docs/guide.md#follow) · `intake --lead-sheet` · 仅用合成数据，未用真实平台导出验证。仅由用户确认许可，MCP 不读取文件路径。
[给 agent 看的英文技能说明](skills/local-review/SKILL.md) · [腾讯工具](docs/agents.md#tencent) · [功能范围](docs/coverage.md) · [路线图](docs/milestones.md)

请先读[贡献指南](CONTRIBUTING.md#zh)。只提交合成样本和可复现测试。请勿提交真实材料、账号配置、数据库、密钥或导出文件。

**[GPL-3.0-only](LICENSE)**　完整源码和所有适配器均免费。外部 API、模型和托管可能收费或需要批准，详见[费用与权限](docs/costs.md)。 · [NOTICE](NOTICE)

[版本记录](CHANGELOG.md#zh) · [获取帮助](SUPPORT.md#zh) · [社区准则](CODE_OF_CONDUCT.md#zh) · [提交问题](https://github.com/Eric-s-dev/RUNE/issues/new/choose) · [私下报告安全问题](SECURITY.md#zh)
