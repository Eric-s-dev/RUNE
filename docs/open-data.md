**简体中文** · [English](open-data.en.md) · [한국어](open-data.ko.md)　·　[README](../README.md)

# 组织采购需求 · TED 公告

[本地解析器](../app/eforms.py) · [合成样例](../examples/notice.xml) · [验证](../tests/sources.py) · [一般导入](guide.md#setup)

`notice-file` 读取操作者已获许可并检查过的单个 eForms 文件，按项目标题匹配任务。只用自制合成片段做过验证。没有下载投标材料。公告代表组织采购信息。是否仍开放、能否投标、谁是联系人以及能否联系都需另查。

**[受限公开标题核对](title-bridge.md)**　可选的 macOS 工具。一次匿名实测返回 `access_denied`，0 条导入。只有回环合成样本成功。

[TED 公告分类检索](ted-search.md)提供独立请求预览与合成演示。一次线上响应在本地分类校验处停止，未导入。默认主程序不联网，独立工具仅在另行确认后请求一个公开结果。

## 可复现实验

从源码目录新开终端运行。以下命令创建一份独立的、持久的本地状态。

<!-- example: notice -->
```sh
NOTICE_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"
printf '%s\n' "$NOTICE_DIR"
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" create rfq logistics
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" notice-file rfq examples/notice.xml --language ENG --synthetic
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" notice-file rfq examples/notice.xml --language ENG --synthetic
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" show rfq 1
python3 -I -S -B run.py --state "${NOTICE_DIR:?}" desk rfq --allow-review
```

第一遍 `added=1`，第二遍 `duplicates=1`。`freight` 与 `quote` 各得 50 分。打开终端打印的本机地址，按平台 `ted` 筛选，核对标题、日期、编号与状态。审核后再次导入不会重置审核。按 `Ctrl+C` 关停。若需重新演示，从第一行创建新目录。将 `ENG` 换成 `FRA` 会选择法文标题，当前物流词表会过滤这条法文样例。修改业务词表时创建新任务。

## 数据边界

- [许可说明](https://ted.europa.eu/en/legal-notice)允许所列欧盟公报增刊采购公告在无相反说明时用于商业和非商业再利用。含个人资料、第三方内容或其他特殊权利的材料另行核查。适用时注明来源与变更。网站编辑内容、标志、采购公告与元数据各有规定。
- `--synthetic` 只接受数字部分全零的练习编号，证据使用 `.invalid`。将来只对自行核准、预先去个人信息的文件改用 `--permission-ref` 加本地许可记录短名。名称由小写英文字母开始，最多 40 位，只允许小写英文字母、数字、下划线和短横线。两项互斥。短名是声明，程序不能查验授权真伪，勿传密钥。
- 解析器只提取一个语种的项目标题、发布编号、原始发布日期和可选主分类代码。按[链接格式](https://docs.ted.europa.eu/ODS/latest/reuse/download-direct.html)生成来源引用，不发起访问。未主动提取联系人或标段正文。敏感字样检测可能漏报，必须事先人工核对标题和输入文件。日期精度保留在 `context`，不生成 `published` 或推断地区。按具体时刻或地区筛选时可能看不到该记录。

## 兼容范围和排错

按 [eForms 命名空间与采购项目字段](https://docs.ted.europa.eu/eforms/1.15/schema/all-in-one.html)、[发布信息](https://docs.ted.europa.eu/eforms/latest/schema/notice-information.html)与[竞争类代码表](https://docs.ted.europa.eu/eforms/latest/reference/code-lists/competition.html)实现了字段子集。只处理 UTF-8、最多 512 KiB、UBL `2.3`、`ContractNotice`、`competition` 下的 `cn-standard`。仅处理有发布元数据的单一项目。样例省略无关字段，未验证完整 XSD、签名、真实性、历史版本或地区覆盖。

`notice_language_unavailable_or_ambiguous` 表示所选语种标题缺失或重复。`synthetic_id_mismatch` 表示输入模式和编号不符。`unsafe_xml` 或 `xml_limit` 应停止处理。不要绕过检查。[官方搜索](https://docs.ted.europa.eu/api/latest/search.html)说明检索已发布公告无需认证，[分页说明](https://docs.ted.europa.eu/ODS/latest/reuse/search-api.html)列出每页最多 250 份公告、10,000 个字段。在线交互文档出现人机验证后已停止。本项目没有接通检索、也未验证请求频率或可用性。
