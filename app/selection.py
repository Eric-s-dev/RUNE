"""One human-selected excerpt. No browser, file, clipboard or network access."""
from urllib.parse import urlsplit
import re

import core
import ledger

ALLOWED = {'platform', 'url', 'text', 'source_id', 'region', 'language',
           'published', 'context', 'author_ref'}
# This is an extra tripwire for common mistakes, never a PII or secret detector.
RISK = re.compile(r'(?i)(?:(?:cookie|authorization|api[-_ ]?key|access[_-]?token|'
                  r'set-cookie|password|sessionid|微信号|手机号|联系电话|연락처|비밀번호)\s*[:=]|'
                  r'\bbearer\s+\S+|[\w.+-]{1,80}@[\w.-]{1,254}\.[a-z]{2,24}|'
                  r'\d(?:[ .()-]{0,3}\d){9}|<\s*/?\s*(?:html|body|iframe|script|form|input)\b)')

# Secondary checks for common access barriers. The host must still check the
# page independently. A text match neither proves nor clears access rights.
BARRIERS = (
    ('challenge', re.compile(r'\bcaptcha\b|recaptcha|verify (?:you are|that you are) human|'
                             r'安全验证|验证码|滑块验证|보안 문자|로봇이 아[닌님]|자동입력 방지')),
    ('login_required', re.compile(r'\b(?:login required|sign in to (?:view|continue)|log in to (?:view|continue))\b|'
                                  r'请先登录|登录后(?:查看|继续)|扫码登录|로그인(?:이 필요| 후|하세요)')),
    ('rate_limited', re.compile(r'\b(?:too many requests|rate limit exceeded|http 429)\b|'
                                r'请求过于频繁|访问频繁|操作频繁|요청이 너무 많|요청 횟수 초과')),
    ('access_denied', re.compile(r'\b(?:access denied|http 40[13]|403 forbidden)\b|'
                                 r'无权访问|拒绝访问|访问受限|접근이 제한|권한이 없')),
)


def barrier(text):
    normalized = core.norm(text)
    return next((reason for reason, pattern in BARRIERS if pattern.search(normalized)), None)


def excerpt(value, limit):
    value = core.clean(value, limit)
    core.require(not RISK.search(core.norm(value)), 'sensitive_or_markup')
    return value


def url(value):
    """Provenance only. A source link is never resolved or followed."""
    u = urlsplit(core.link(value))
    labels = u.hostname.split('.')
    core.require(value.startswith('https://') and len(u.hostname) <= 253 and len(labels) >= 2
                 and re.fullmatch(r'[a-z]{2,24}', labels[-1])
                 and all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', item)
                         and not item.startswith('xn--') for item in labels)
                 and not re.search(r'[/]{2}|[<>"`%@]|(?:^|/)\.{1,2}(?:$|/)', u.path)
                 and not re.search(r'(?i)(?:^|/)(?:auth|log-?in|sign-?in|logout|accounts?|token|'
                                   r'session|oauth2?|private|password|reset|invite)(?:/|$)', u.path)
                 and not set(labels) & {'auth','accounts','login','signin','oauth','private'},
                 'unsafe_url')
    return u


def receive(db, task, row, basis):
    core.require(isinstance(row, dict) and set(row) <= ALLOWED, 'unknown_field')
    core.require(row.get('url'), 'missing_url')
    url(row['url'])
    row = core.input_lines(row)
    excerpt(row.get('text'), 4000)
    for field in ('text', 'context'):
        if row.get(field):
            signal = barrier(core.clean(row[field], 4000))
            if signal:
                raise core.Problem(signal)
    for key in ('context', 'source_id', 'language', 'region', 'author_ref'):
        if row.get(key) != '' and key in row:
            excerpt(row[key], 1024 if key == 'context' else 200)
    excerpt(basis, 240)
    with db:
        result = core.ingest_transaction(db, task, [row], 'browser', basis)
        outcome = ('added' if result['added'] else 'duplicate' if result['duplicates']
                   else next(iter(result['filtered'])))
        db.execute('INSERT INTO selections(task,received,input_hash,basis_hash,outcome) VALUES(?,?,?,?,?)',
                   (task, core.stamp(), core.digest(row), core.digest(basis), outcome))
        ledger.log(db,task,'selection',current=outcome,amount=result['added'])
    return result


def log(db, task):
    core.config(db, task)
    return [dict(r) for r in db.execute(
        'SELECT * FROM selections WHERE task=? ORDER BY id DESC LIMIT 100', (task,))]
