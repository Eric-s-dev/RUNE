**简体中文** · [English](title-bridge.en.md) · [한국어](title-bridge.ko.md)　·　[README](../README.md)

# 仅验证一个已知的采购标题

Windows 待验证。原生标题读取、WebKit 演示和钥匙串需要 macOS。Windows 禁用账号联网和 TED 实时检索，无法沿用 POSIX 总时限。可用 `python3 -I -S -B browser/ted_search.py --demo` 离线练习。

先由操作人选定有复用许可、无个人信息的英文标题和欧盟出版物办公室固定链接。独立的[读取程序](../browser/eu_title.py)只核对这一页是否仍显示同一标题。它不发现新客户，也不产生联系许可。默认的 CLI、MCP 和工作台均不调用它。

**实测记录，2026-12-18 KST**　macOS 26.5.2 的系统 WebKit 21624.2.5.11.8 对一条已截止的历史公告尝试了一次匿名读取。初版返回 `access_denied`，0 条导入，随后停止。证据无法区分 HTTP 拒绝、导航失败与响应校验不通过。改进后的错误分类仅通过回环验证。未把真实公告、地址或摘要放进仓库。

## 离线复现

从源码根目录运行。最后两项测试需要 macOS、可用的图形会话和已安装的 Apple Xcode。使用固定路径 `/Applications/Xcode.app`，校验编译器签名后将[本项目 Swift 文件](../browser/one_title.swift)编译到独立临时目录。缺少工具时跳过原生项，签名不符时停止。无需账号，测试不会访问公网。

<!-- example: titleScope -->
```sh
python3 -I -S -B tests/titlehost.py -v
python3 -I -S -B - <<'PY' | python3 -I -S -B browser/eu_title.py
import datetime, json
until = datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=10)
print(json.dumps(dict(
    url="https://op.europa.eu/en/web/public-procurement/procurement-details/-/procurement/11111111-1111-1111-1111-111111111111",
    title="Synthetic freight quote", profile="logistics", permission_ref="fixture",
    valid_until=until.isoformat())))
PY
```

测试在回环服务中读取合成标题，再经项目自己的客户端启动 MCP stdio 子进程，核对 `add_selection`、`task_info`、`list_items`、`item` 和原始证据。8 个测试，原生项可跳过。第二条命令只输出 `preview`、`network: false` 和 `scope_digest`，不会发起 DNS 查询。**不要确认这个虚构样本。**

`mcp TASK --ephemeral geo` 或 `mcp TASK --ephemeral logistics` 新建仅本进程可见的内存任务，忽略 `--state`。仅显式提供 `--selection-basis` 才能添加选文。不能同时指定 `--browser-run`。进程结束后任务消失。外部宿主仍可能保存输入和结果。这些试验没有运行外部模型。 单条标题工具显式加 `--discard-unmatched`，未命中业务词的标题按原规则过滤。

## 做任何联网尝试前

1. 逐条查阅[出版物办公室版权说明](https://op.europa.eu/en/web/about-us/legal-notices/publications-office-of-the-european-union-copyright)、[公告复用条件](https://ted.europa.eu/en/legal-notice)、[访问提示](https://op.europa.eu/robots.txt)和[公平使用政策](https://ted.europa.eu/en/news/fair-usage-policy-on-ted)。确认材料属于可复用的公告范围，记录署名、变更、例外和许可到期时间。第三方作品、可识别个人或自动访问权限不明时停止。

2. 通过标准输入传入最多 4096 字节的单个 UTF-8 JSON。只允许示例中的五个字段。`url` 必须完全匹配示例中的固定 HTTPS 路径及小写 UUID，不能有查询或片段。`title` 为最多 200 字符的确切无个人信息标题，无站点后缀。`profile` 选 `geo` 或 `logistics`。`permission_ref` 只写本地许可代号，以小写英文字母开头，允许小写字母、数字、下划线或短横线，最长 40 字符。`valid_until` 使用带时区时间，剩余 30 秒至 1 小时。

3. 离线预览后逐项核对输入。只有核实许可且无未解决的拦截记录，才可在同一命令和完全相同的输入上增加 `--confirm-public-read DIGEST --operator TAG --guard-dir ABSOLUTE_PATH`。代号不得识别个人。复用同一操作者私有的绝对目录，权限为 `0700`，不得轮换目录规避限制。摘要绑定内容，不能代替许可。

## 停止、审计与结果

- `eu-title.jsonl` 在 DNS 前锁定并记录操作代号、时间、范围摘要和阶段，可能关联同一请求。每个摘要限一次，成功后至少 60 秒，异常后至少 24 小时且必须人工复核。繁忙、损坏、日志已满或上次执行中断时停止。限制仅在同一日志中生效，不能抵抗本机篡改。`Ctrl+C` 中止后不要重试，已经开始的请求无法撤回。

- 系统 WebKit 以非持久会话在后台加载一个文档，仅对比标题和检查阻断信号。禁止页面脚本、Cookie、附加资源和跳转。主机公开地址检查独立于 WebKit 的实际解析，不能固定 IP。响应声明超过 2 MB 则拒绝，未声明长度时没有硬字节上限。浏览器可能接收完整 HTML，网络和系统日志仍可能留痕。遇登录、验证、拒绝、限速或标题变化即停止。不承诺避免账号或网络风控。

- `verified` 表示内存中有 1 条待审证据，`filtered` 表示规则未选中。默认不输出原文，只有明确选择 `--emit-selection` 才输出选文 JSON 供自行检查。确认权限后可手动交给[选文入口](browser.md)，这样会写入所选任务。受限页面不得改用其他路径。独立的新用途可另行评估 [TED 官方 Search API](https://docs.ted.europa.eu/ODS/latest/reuse/search-api.html) 或[已授权离线 XML](open-data.md)。
