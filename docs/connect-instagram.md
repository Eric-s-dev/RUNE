**简体中文** · [English](connect-instagram.en.md) · [한국어](connect-instagram.ko.md) · [README](../README.md)

# Instagram 自有媒体评论

Windows 待验证。原生标题读取、WebKit 演示和钥匙串需要 macOS。Windows 禁用账号联网和 TED 实时检索，无法沿用 POSIX 总时限。可用 `python3 -I -S -B browser/ted_search.py --demo` 离线练习。

已实现，待真实账号实测。仅限审核互动。分数反映文字与任务规则的匹配程度。评论和审核批准都不代表同意营销。仅在有权处理非个人内容时继续。工作台和 MCP 不能联网或取得凭据。

## 登录与应用

1. 本人登录 [Meta 开发者后台](https://developers.facebook.com/apps/)，完成开发者注册。准备自己拥有或管理的公开 Business 或 Creator 专业账号。仅服务该账号且已设应用角色时，Standard Access 通常足够，无需 App Review。手机、双重验证或企业资料按提示由本人处理。发布应用或服务外部账号可能需要企业验证和审核，超出本流程。

2. Create App → Other → Business → App name / Contact email → Create app → Instagram → Set up → API setup with Instagram business login → Add account → Instagram Login → Generate token.

3. 界面也可能显示 API setup with Instagram login。确认账号和 `instagram_business_basic`、`instagram_business_manage_comments`。后台令牌通常有效 60 天。后一项权限可管理评论，本工具只发 GET。若账号、授权或用途不符就停止。请勿启用发布或消息功能。

## 本机凭据

只能在个人终端的隐藏提示输入当次凭据。勿录屏或发给模型。macOS 的 `security -w` 使用 `getpass(3)`，本机手册列出 128 字符限制，长令牌可能被截断。因此已停用 `instagram save` 和 `--keychain`。下列两条仅用于检查和删除旧条目。删除本机条目后仍需在平台吊销。

<!-- example: instagramKeys -->
```sh
python3 -I -S -B browser/connect.py instagram status
python3 -I -S -B browser/connect.py instagram delete
```

Meta 错误仅报告固定类别和有效数字 `code`、`error_subcode`。190 通常表示凭据无效或已过期，子码 459、464 则表示需要本人验证。权限不足或应用受限时停止。字段诊断只显示已知字段名和类型，不含值。仅在查询者是创建者时才可能返回 owner，缺失或不符即停止。v27.0 文档把 REELS 列在 media_product_type 下，media_type 只列 IMAGE、VIDEO 和 CAROUSEL_ALBUM。

缺正文、空白、网页拦截提示语和不安全文本按条跳过，并在 `skipped` 分类计数。联系方式等敏感内容计入 `blocked`。出现未请求的身份字段时整批停止。

每次 `--run` 都先显示新预览。只在确认范围和权限后粘贴该次 `scope_digest`，随后才在隐藏提示输入凭据。普通预览不可重放。平台独立日志位于 `~/.rune-reads/`，只记操作者代号、时间、摘要、结果。按 `next_allowed_at` 查看带时区的下次可用时间。成功、无效凭据、本地校验失败、字段或参数不符、网络故障、超时和 5xx 至少间隔 60 秒。连续三次可恢复错误后，或出现平台拒绝、应用受限、挑战、限流、跳转或未识别的上游错误时，至少停 24 小时。复核后须本人重新确认。每次联网合计最多 30 秒，每请求 15 秒、64 KiB，无跳转或重试。禁止换日志或代理绕过限制。

## 选择媒体并导入

从仓库根目录运行。第一行仅预览，第二行才进入交互确认。根据 UTC 时间和类型选择一条未推广的自有媒体，复制输出的 `media` 摘要。推广过的媒体可能混入广告评论，无法确定时停止。

<!-- example: igMedia -->
```sh
python3 -I -S -B browser/connect.py instagram media
python3 -I -S -B browser/connect.py instagram media --run
```

以默认库的新 GEO 任务为例。已有任务跳过创建并替换任务名。第二行只设置本地保留期，核对后输入 `plan_id`。已有 1–30 天期限可跳过，期限更长请另建任务或审慎缩短。替换 `MEDIA_DIGEST`，距上次成功读取至少 60 秒后执行第三行。检查本机预览与用途，再输入新的导入计划摘要，直接回车放弃。审核前导出为空。

<!-- example: igImport -->
```sh
python3 -I -S -B run.py --operator local create igreview geo
python3 -I -S -B browser/connect.py instagram retention --task igreview --run
python3 -I -S -B browser/connect.py instagram comments --task igreview --media MEDIA_DIGEST --run
python3 -I -S -B run.py --operator local desk igreview --allow-review
python3 -I -S -B run.py export igreview
```

工作台按 Ctrl+C 退出。来源 `instagram_interaction`，仅本机审核。按[撤回指南](intake.md)用记录的 `source_id` 作为 submission_ref，permission 填 withdrawn。到期自动隐藏，按[清除指南](lifecycle.md)预览并确认删除，到期、撤回及旧导出副本均须处理。平台删除不会自动同步。

## 范围和吊销

每次核对 /me 与 owner，媒体和顶层评论各最多两页，每页 20 条。列表最多 3 请求，评论最多 5 请求。只取 after 游标。只请求评论编号、时间和正文，不取作者或回复。联系方式规则可能漏检。若预览含个人信息，取消导入。仅用 Bearer 请求头，Meta 示例支持该认证方式，具体 Instagram Login 端点仍待实测，绝不退回 URL 传令牌。

吊销时在 [Instagram](https://www.instagram.com/) 设置中找 Website permissions → Apps and websites → Active → 应用 → Remove，另在开发者后台 Instagram 设置或 App Roles 移除账号。名称可能不同，核对授权已消失。

[Access](https://developers.facebook.com/documentation/instagram-platform/overview) · [Setup](https://developers.facebook.com/documentation/instagram-platform/create-an-instagram-app) · [Token](https://developers.facebook.com/documentation/instagram-platform/instagram-api-with-instagram-login/get-started) · [Graph version](https://developers.facebook.com/docs/graph-api/guides/versioning/) · [Meta Postman](https://www.postman.com/meta/instagram/documentation/6yqw8pt/instagram-api) · [Media](https://developers.facebook.com/documentation/instagram-platform/instagram-graph-api/reference/ig-user/media) · [Owner](https://developers.facebook.com/documentation/instagram-platform/reference/instagram-media) · [Comments](https://developers.facebook.com/documentation/instagram-platform/comment-moderation) · [Pagination](https://developers.facebook.com/docs/graph-api/results) · [Meta errors](https://developers.facebook.com/docs/graph-api/guides/error-handling/) · [Limits](https://developers.facebook.com/docs/graph-api/overview/rate-limiting/) · [Apple SecurityTool](https://github.com/apple-oss-distributions/Security/blob/main/SecurityTool/macOS/keychain_add.c)
