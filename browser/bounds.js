/* Shared by the local preview and the optional extension. No DOM access. */
'use strict';

const Excerpt = (() => {
  // Keep in sync with app/site_policy.py. This is a precaution, not site approval.
  const denied = [
  "douyin.com douyin.cn iesdouyin.com douyinvod.com douyinpic.com douyinliving.com",
  "amemv.com jinritemai.com tiktok.com tiktokv.com tiktokcdn.com tiktokapis.com",
  "musical.ly bytedance.com byteoversea.com lemon8-app.com toutiao.com",
  "xiaohongshu.com xhs.cn xhslink.com xhscdn.com rednote.com rednote.cn",
  "qq.com wechat.com wechat.cn weixin.com weixin.cn wechatapp.com wecom.com weixinbridge.com",
  "tenpay.com qpic.cn qlogo.cn gtimg.cn kuaishou.com gifshow.com kwai.com ksapisrv.com",
  "kuaishou.cn kwaixiaodian.com kuaishouapp.com kuaishouzt.com",
  "facebook.com facebook.net fb.com fb.me fb.watch messenger.com meta.com instagram.com",
  "instagr.am cdninstagram.com threads.com threads.net whatsapp.com wa.me",
  "youtube.com youtube-nocookie.com youtu.be googlevideo.com googleapis.com ytimg.com",
  "reddit.com redditmedia.com redditstatic.com redd.it redditinc.com",
  "twitter.com twimg.com x.com t.co x.ai",
  "localhost localdomain internal local home lan intranet test example invalid onion arpa",
  "example.org example.com example.net nip.io sslip.io localtest.me bit.ly tinyurl.com",
  ].join(' ').split(' ');

  function source(value, menu = false) {
    if (typeof value !== 'string' || value.length > 1024 || /[\s\\?#<>"%@\x00-\x1f\x7f-\x9f\x60]/u.test(value)) return false;
    const match = /^https:\/\/([a-z0-9.-]+)(\/[^?#]*)?$/u.exec(value);
    if (!match || match[1].length > 253) return false;
    const host = match[1], path = match[2] || '', parts = host.split('.');
    if (parts.length < 2 || !/^[a-z]{2,24}$/.test(parts[parts.length - 1])) return false;
    if (parts.some(s => ['auth','accounts','login','signin','oauth','private'].includes(s))) return false;
    if (parts.some(s => !/^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$/.test(s) || s.startsWith('xn--'))) return false;
    if (/\/\/|(?:^|\/)\.{1,2}(?:$|\/)|(?:^|\/)(?:auth|log-?in|sign-?in|logout|accounts?|token|session|oauth2?|private|password|reset|invite)(?:\/|$)/i.test(path)) return false;
    if (/[\ud800-\udfff\u202a-\u202e\u2066-\u2069]/u.test(path)) return false;
    if (menu && denied.some(d => host === d || host.endsWith('.' + d))) return false;
    return true;
  }

  function safe(text) {
    if (typeof text !== 'string' || !text.trim() || Array.from(text).length > 2000) return false;
    if (/[\x00-\x08\x0b-\x1f\x7f-\x9f\ud800-\udfff\u202a-\u202e\u2066-\u2069]/u.test(text)) return false;
    const normalized = text.normalize('NFKC').replace(/\s+/gu, ' ');
    if (/\bcaptcha\b|recaptcha|verify (?:you are|that you are) human|安全验证|验证码|滑块验证|보안 문자|로봇이 아[닌님]|자동입력 방지/iu.test(normalized)) return false;
    if (/\b(?:login required|(?:sign|log) in to (?:view|continue))\b|请先登录|登录后(?:查看|继续)|扫码登录|로그인(?:이 필요| 후|하세요)/iu.test(normalized)) return false;
    if (/\b(?:too many requests|rate limit exceeded|http 429)\b|请求过于频繁|访问频繁|操作频繁|요청이 너무 많|요청 횟수 초과/iu.test(normalized)) return false;
    if (/\b(?:access denied|http 40[13]|403 forbidden)\b|无权访问|拒绝访问|访问受限|접근이 제한|권한이 없/iu.test(normalized)) return false;
    if (/(?:cookie|authorization|api[-_ ]?key|access[_-]?token|set-cookie|password|sessionid|微信号|手机号|联系电话|연락처|비밀번호)\s*[:=]/i.test(normalized)) return false;
    return !/(?:\bbearer\s+\S+|[\w.+-]{1,80}@[\w.-]{1,254}\.[a-z]{2,24}|\d(?:[ .()-]{0,3}\d){9}|<\s*\/?\s*(?:html|body|iframe|script|form|input)\b)/i.test(normalized);
  }

  function capture(info, tab) {
    if (!info || !tab || tab.incognito !== false || info.editable !== false ||
        (info.frameId !== undefined && info.frameId !== 0) || info.frameUrl !== undefined ||
        !source(info.pageUrl, true) || !safe(info.selectionText)) return null;
    return {url: info.pageUrl, text: info.selectionText.trim()};
  }

  return Object.freeze({source, safe, capture});
})();
