"""One conservative exclusion list for automated handoffs and future feeds."""
SOCIAL = tuple("""
douyin.com douyin.cn iesdouyin.com douyinvod.com douyinpic.com douyinliving.com
amemv.com jinritemai.com tiktok.com tiktokv.com tiktokcdn.com tiktokapis.com
musical.ly bytedance.com byteoversea.com lemon8-app.com toutiao.com
xiaohongshu.com xhs.cn xhslink.com xhscdn.com rednote.com rednote.cn
qq.com wechat.com wechat.cn weixin.com weixin.cn wechatapp.com wecom.com weixinbridge.com
tenpay.com qpic.cn qlogo.cn gtimg.cn kuaishou.com gifshow.com kwai.com ksapisrv.com
kuaishou.cn kwaixiaodian.com kuaishouapp.com kuaishouzt.com
facebook.com facebook.net fb.com fb.me fb.watch messenger.com meta.com instagram.com
instagr.am cdninstagram.com threads.com threads.net whatsapp.com wa.me
youtube.com youtube-nocookie.com youtu.be googlevideo.com googleapis.com ytimg.com
reddit.com redditmedia.com redditstatic.com redd.it redditinc.com
twitter.com twimg.com x.com t.co x.ai
""".split())
PRIVATE = tuple("""
localhost localdomain internal local home lan intranet test example invalid onion arpa
example.org example.com example.net nip.io sslip.io localtest.me bit.ly tinyurl.com
""".split())
BLOCKED = SOCIAL + PRIVATE


def excluded(host, suffixes=BLOCKED):
    return any(host == d or host.endswith('.' + d) for d in suffixes)
