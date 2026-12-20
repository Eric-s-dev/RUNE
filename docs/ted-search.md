**简体中文** · [English](ted-search.en.md) · [한국어](ted-search.ko.md)　·　[README](../README.md)

# 检查一个公开采购分类

Windows 待验证。原生标题读取、WebKit 演示和钥匙串需要 macOS。Windows 禁用账号联网和 TED 实时检索，无法沿用 POSIX 总时限。可用 `python3 -I -S -B browser/ted_search.py --demo` 离线练习。

**状态**　[独立命令](../browser/ted_search.py)可生成请求、验证响应并输出一条结构化候选。一次线上响应在本地分类校验处停止，未导入。 按[分类树](https://ted.europa.eu/en/simap/cpv)保留等号查询。官方示例 30000000 等同 30*，未查到只匹配本节点的专用语法。证据保留实际命中的八位码。主程序、工作台和 MCP 均不能发起此请求。[浏览器标题核对](title-bridge.md)的单次拒绝记录仍有效。不得用此命令补查受限页面。

## 离线演示

在源码根目录使用 Python 3.9+ 和 POSIX 终端。下列命令只处理合成资料，在新建的私有目录保存任务，导出到终端。每步成功后再继续。

<!-- example: tenderReview -->
```sh
umask 077
TENDER_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$TENDER_DIR"
python3 -I -S -B browser/ted_search.py --demo
python3 -I -S -B run.py --operator demo-a --state "${TENDER_DIR:?}" create rfq tenders --profiles examples/tenders.json
python3 -I -S -B browser/ted_search.py --demo --emit-selection | python3 -I -S -B run.py --operator demo-a --state "${TENDER_DIR:?}" import rfq - --format json --basis synthetic
python3 -I -S -B browser/ted_search.py --demo --emit-selection | python3 -I -S -B run.py --operator demo-a --state "${TENDER_DIR:?}" import rfq - --format json --basis synthetic
python3 -I -S -B run.py --state "${TENDER_DIR:?}" show rfq 1
python3 -I -S -B run.py --state "${TENDER_DIR:?}" export rfq
python3 -I -S -B run.py --operator demo-a --state "${TENDER_DIR:?}" review rfq approved 1 --expected pending
python3 -I -S -B run.py --state "${TENDER_DIR:?}" export rfq
python3 -I -S -B run.py --state "${TENDER_DIR:?}" audit rfq
```

检查 `network=false`、`added=1`、`duplicates=1` 和 `score=50`。首份导出为空，批准后有一条。审计只显示操作元数据。换一个全新目录即可重演。旧目录会保留。[配置样例](../examples/tenders.json)按 `63521000` 和 `79340000` 这两个采购分类筛选。后者范围很宽。分类相符只贡献主题分，既不能证明有人询价，也不能证明有 GEO 需求。

## 验证边界

- [官方搜索接口](https://docs.ted.europa.eu/api/latest/search.html)允许无需身份验证查询已发布公告。复核[接口定义](https://api.ted.europa.eu/api-v3.yaml)、[查询语法](https://ted.europa.eu/en/help/search-browse)、[采购分类](https://eur-lex.europa.eu/eli/reg/2002/2195/2022-07-10/eng)、[公告类型](https://docs.ted.europa.eu/eforms/1.15/reference/code-lists/competition.html)、[分页限制](https://docs.ted.europa.eu/ODS/latest/reuse/search-api.html)。2026-12-18 KST 已核对上述资料。

- `POST /v3/notices/search` 用于只读查询。仅查 `ACTIVE` 范围的最新版本，公告类型限定 `cn-standard`。第 1 页最多 1 条。只请求 `publication-number`、`publication-date`、`notice-type`、`classification-cpv`。返回链接一律丢弃，证据链接仅由通过校验的公告号构造。履约地区只参与查询，不填充买方所在地。输出将分类和类型整理为摘要，未获取公告标题。

- [合成测试](../tests/ted.py)使用本机回环服务检查发送的 HTTP 报文，模拟证书、网络和时限故障，验证额外字段、跳转、超限、重放、审核和导出。没有在生产环境验证 结果顺序、时效性、地区适用性、覆盖率、供应商资格、联系人或转化。

## 独立审批和停止规则

1. 按[复用条款](https://ted.europa.eu/en/legal-notice)和[公平使用政策](https://ted.europa.eu/en/news/fair-usage-policy-on-ted)核实用途、署名、例外、期限和当地要求。只允许新的独立用途，遇到未解决的访问限制就停下。不得跟进受限对象，不得据此联系个人。

2. `python3 -I -S -B browser/ted_search.py` 从标准输入接收一个最多 4096 字节的 UTF-8 JSON 对象。只允许四项。`cpv` 为非全零的八位数字字符串，另行查证分类实际存在。`country` 为欧盟 27 国之一的三字母大写代码。`permission_ref` 为本地许可代号，最多 40 位小写英文字母、数字、下划线或短横线，首位为字母。`valid_until` 是带时区的 ISO 时间，剩余 30 秒至 1 小时。只会预览，不查 DNS。

3. 仅在完全独立获准的测试中，在相同输入上追加 `--confirm-public-search DIGEST --operator TAG --guard-dir ABSOLUTE_PATH`。摘要使用预览的 `scope_digest`。与标题核对共用同一 `0700` 目录中的 `eu-title.jsonl`。它记录代号、时间、摘要和结果，不含正文。每个摘要一次，成功至少间隔 60 秒。失败至少暂停 24 小时并人工复核。损坏、繁忙或中断一律停下。不得更换日志来规避限制。

4. 仅访问 `api.ted.europa.eu` 的固定 HTTPS 路径。检查所有 IPv4 候选，绑定首个公开地址并校验证书、域名和对端。检测到常见代理或自定义证书环境变量则停止，系统级网络策略仍需另查。每次套接字操作最多 5 秒，进程设置 15 秒总闹钟。只接受 64 KiB 以内的 JSON，禁止压缩和跳转。`http_forbidden`、`rate_limited`、`unexpected_fields`、`invalid_count` 或其他错误均终止，无自动重试。

5. 默认回执 `projected` 或 `empty` 不显示编号。要取得一条候选，必须在这一次获准的调用中选用 `--emit-selection`。先检查输出，再决定是否按[导入指南](guide.md#plan)持久化，注明真实使用依据。不可重发请求，也不要把线上输出当样例提交。
