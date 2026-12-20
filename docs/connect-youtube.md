**简体中文** · [English](connect-youtube.en.md) · [한국어](connect-youtube.ko.md) · [README](../README.md)

# YouTube 公开视频连接验证

**Windows 功能限制**　原生标题读取、WebKit 演示、钥匙串和账号连接需要 macOS。TED 实时检索需要 POSIX 总时限，Windows 上可用 `python3 -I -S -B browser/ted_search.py --demo` 离线练习。

已实现，待真实项目实测。仅供项目所有者在本机检查。只调用一次 videos.list 验证指定视频为公开状态。无评论、作者、名单、评分、合并或导出。若只需获客功能，可跳过整个流程。

## 使用条款与隐私政策

本工具使用 YouTube API Services，使用即同意受 [YouTube 服务条款](https://www.youtube.com/t/terms)约束。另见 [Google 隐私政策](https://policies.google.com/privacy)。运行或保存密钥前须同意。仅用自己的专用项目密钥。Google 会收到视频 ID、密钥、客户端请求头和网络地址。仅在内存检查公开状态。本工具不使用 OAuth、用户登录凭据、Cookie、广告或其他第三方服务。仅在本机记录下述审计元数据，未自动清理，钥匙串可选。本机操作者负责本机数据和删除请求。请勿向其他用户提供此工具或共享项目。

## 本人设置

1. 用本人的 Google 账号登录 [Cloud Console](https://console.cloud.google.com/)，为这个客户端选择唯一专用项目。没有时才点项目选择器 → New Project → Create。可能需要手机、双重验证或组织管理员授权。遇到开通计费、购买配额等提示就停止。

2. [YouTube Data API v3](https://console.cloud.google.com/apis/library/youtube.googleapis.com) → Enable → [Credentials](https://console.cloud.google.com/apis/credentials) → Create credentials → API key → Edit → API restrictions → Restrict key → YouTube Data API v3 → Save.

3. 界面名称可能不同。可行时再限定出口 IP。确认限制生效，复制密钥。不要提供账号密码。吊销时回 Credentials 选择该密钥 → Delete 并确认，核对已停用。不要删除其他项目密钥。

## 本机凭据

默认只在当次进程的隐藏提示中粘贴。请在个人终端操作，不录屏，不发到聊天、模型、命令行或环境变量。可选的 macOS 钥匙串命令依次为保存、检查是否存在、删除，按需单独运行。

<!-- example: youtubeKeys -->
```sh
python3 -I -S -B browser/connect.py youtube save
python3 -I -S -B browser/connect.py youtube status
python3 -I -S -B browser/connect.py youtube delete
```

保存时由系统提示输入，已有条目不会覆盖。读取时追加 `--keychain`，每次选择「允许」，不要选「始终允许」。删除本机副本仍需另行吊销。

每次 `--run` 都先显示新预览。只在确认范围和权限后粘贴该次 `scope_digest`，随后才在隐藏提示输入凭据。普通预览不可重放。平台独立日志位于 `~/.rune-reads/`，只记操作者代号、时间、摘要、结果。按 `next_allowed_at` 查看带时区的下次可用时间。成功、无效凭据、本地校验失败、字段或参数不符、网络故障、超时和 5xx 至少间隔 60 秒。连续三次可恢复错误后，或出现平台拒绝、应用受限、挑战、限流、跳转或未识别的上游错误时，至少停 24 小时。复核后须本人重新确认。每次联网合计最多 30 秒，每请求 15 秒、64 KiB，无跳转或重试。禁止换日志或代理绕过限制。

用 11 位公开视频 ID 替换 `VIDEO_ID_HERE`。在仓库根目录逐行执行。第一行仅预览。第二行确认隐私条款时输入 YES，核对摘要后再按提示操作。

<!-- example: ytCheck -->
```sh
python3 -I -S -B browser/connect.py youtube check --video VIDEO_ID_HERE
python3 -I -S -B browser/connect.py youtube check --video VIDEO_ID_HERE --run
```

## 为什么不做评论获客

公开评论技术上可用项目密钥读取。开发者政策 III.A、III.D.1、III.E.2、III.E.4.d/h、III.I、III.L 及指南限制身份采集、聚合、跨来源合并、衍生指标与骚扰。未经用户授权的 API 数据最多临时保留 30 个日历日，届时删除或刷新。指南列举了部分纯 YouTube 基础计算。特批分析例外不能自行假定。未见一概禁止独立显示评论的条款，但跨来源获客评分不符合这些条件，所以这里连评论正文也不取。两个 list 方法每次各 1 单位，相关接口默认每日共用 10,000 单位，以项目为准。

[Policies](https://developers.google.com/youtube/terms/developer-policies) · [Guide](https://developers.google.com/youtube/terms/developer-policies-guide) · [videos.list](https://developers.google.com/youtube/v3/docs/videos/list) · [commentThreads.list](https://developers.google.com/youtube/v3/docs/commentThreads/list) · [Quota](https://developers.google.com/youtube/data/determine_quota_cost) · [Key header](https://cloud.google.com/docs/authentication/api-keys-use) · [API errors](https://developers.google.com/youtube/v3/docs/core_errors) · [YouTube errors](https://developers.google.com/youtube/v3/docs/errors)

上游错误只显示固定类别、有效数字代码和已知的 `reason`。例如 keyInvalid 表示项目密钥无效，quotaExceeded 表示已达配额上限。
