**简体中文** · [English](README.en.md) · [한국어](README.ko.md)

# <img src="docs/media/rune.svg" width="40" height="40" alt=""> RUNE — Reach Users, No Exceptions
把广告后台下载的线索表拖进 RUNE，就能按意向审核、生成电话表、记下次联系日期，再看每个账号有多少成交。
## 每天怎么用
1. [Windows 10/11 初次安装](docs/guide.md#windows)后双击 `Workbench.cmd`，Mac 双击 `Workbench.command`。首次选行业、填账号代号和许可依据。
2. 选广告账号，拖入当天的表，逐份核对变化和许可后确认。
3. 看留言、核对拒绝提醒，审核通过后再选原表生成带电话的副本。
4. 核实联系许可后打电话，在副本里填跟进、备注和下次联系日期，再点「导回跟进」确认变化。
5. 第二天看「今天该联系」和来源汇总，用完删除电话副本，按 `Ctrl+C` 退出。

RUNE 不登录广告账号、不代打电话、不发消息，也不判断客户是否允许联系。只想试用请双击 `Demo.command` / `Demo.cmd`。
**开发版 0.2.0-dev.20261228** · 公开版 `v0.1.0` 不含这些功能。[下载与演示](#demo) · [首次打开、导回和冲突处理](docs/intake.md#leads) 企业名单另选「企业获客」，查看来源证据并按任务画像筛选。[企业名单与目标客户画像](docs/intake.md#companies)
也可以在解压目录里运行
<!-- example: dailyDesk -->
```sh
python3 -I -S -B run.py leads sales
```
![合成示例，5 条线索和今天该联系的数量](docs/media/desk-zh.png)
## 装进你的 agent
Windows 请按 [PowerShell 安装与授权](docs/agents.md#windows)操作。macOS 或 Linux 上，确保应用能找到带 SQLite 的 `python3` 3.9 以上版本，再选一款运行下方命令。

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
macOS/Linux 上，数据默认在 `~/.local/share/rune`。卸载时选对应一行，保留数据。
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
macOS/Linux 上，插件和 `--user-state` 优先用绝对路径 `$XDG_DATA_HOME/rune`，否则用 `~/.local/share/rune`。实测 Codex 会过滤这个变量，建议各端都用默认位置。普通命令默认用源码旁的 `.state`。数据库未加密，先退出所有会话再备份。
<!-- example: saveTrial -->
```sh
BACKUP=$(mktemp -d "$HOME/rune-backup.XXXXXXXX")
python3 -I -S -B run.py --user-state snapshot "${BACKUP:?}"
echo "${BACKUP:?}"
```
空库从头练习后，备份有 2 个任务、4 条记录、1 次审核，不含授权。升级和卸载保留 `local.sqlite` 和 `plugin-grants.json`，重装会恢复权限。彻底删除时先退出应用，核对位置，仅删除自己的 `rune` 数据目录，另清理输入、备份和导出。[升级与迁移](docs/agents.md#plugins)
## 常见问题
- **Windows 10/11**　装好 [Python 安装管理器](https://www.python.org/downloads/windows/)，在终端运行 `py install 3.13`，解压整个 ZIP，再双击 `Workbench.cmd`。数据在 `%LOCALAPPDATA%\rune`。原生标题读取、WebKit 演示、钥匙串、账号连接和 TED 实时检索不可用。[自动测试范围与限制](docs/guide.md#windows)
- **找不到 Python**　旧完整安装包可双击使用，插件还需宿主能找到 `python3`。macOS/Linux 用 `python3 --version` 检查版本和应用的 `PATH`。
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
