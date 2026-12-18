"""Fixed diagnostic vectors only. No endpoint, credential input, response or message decryption."""
import hashlib
import hmac
import re

from core import digest, require
from . import readiness
from .common import MAX_PAGES
from .samples import example

# Public, deliberately non-secret test inputs. These checks cannot authenticate
# anything. Never use this module to accept live deliveries.
MATERIAL = 'fixture-only'
EPOCH = 1767225600
XHS_GET = dict(timestamp=str(EPOCH), nonce='demo-nonce', echostr='demo-challenge',
               signature='91a16fcb1fc79ace3e544a016a575da60947e717')
TCCC_QUERY = dict(SdkAppid='90005', CallbackCommand='Desk.SessionEventNotify',
                  RequestTime=str(EPOCH), RequestID='demo-request-a',
                  Sign='1182f938c019da656b3d44ac82fe08f550f8dddc3a470f216f0672b9f484571a')


def _check(fields, template):
    require(type(fields) is dict and fields.keys() == template.keys()
            and all(type(v) is str and 1 <= len(v) <= 128 and v.isascii() and v.isprintable()
                    for v in fields.values()), 'invalid_callback_shape')


def challenge(fields):
    """Exercise the documented GET calculation. Never return echostr or authorize a POST."""
    _check(fields, XHS_GET)
    require(re.fullmatch('[0-9]{10}', fields['timestamp'])
            and re.fullmatch('[a-z0-9-]{1,32}', fields['nonce']), 'invalid_challenge')
    parts = sorted((MATERIAL, fields['timestamp'], fields['nonce']))
    expected = hashlib.sha1(''.join(parts).encode('ascii')).hexdigest()
    require(hmac.compare_digest(fields['signature'], expected), 'challenge_mismatch')
    # echostr is outside the digest. Only the literal test vector is in scope.
    require(fields == XHS_GET, 'unknown_challenge_fixture')


def message_check(adapter, query, page, now, seen):
    """Check a synthetic TCCC query projection and suppress exact retries in one exercise."""
    require(adapter.platform == 'wechat' and adapter.event, 'wrong_callback_route')
    readiness.checked_plan(adapter)
    _check(query, TCCC_QUERY)
    require(type(now) is int and re.fullmatch('[0-9]{10}', query['RequestTime'])
            and abs(now-int(query['RequestTime'])) <= 60, 'outside_callback_window')
    require(all(query.get(k) == v for k,v in adapter.context)
            and re.fullmatch('demo-request-[ab]', query['RequestID']), 'callback_scope_mismatch')
    expected = hashlib.sha256((MATERIAL + query['RequestTime']).encode('ascii')).hexdigest()
    require(hmac.compare_digest(query['Sign'], expected), 'callback_signature_mismatch')
    # The provider's documented query digest does not bind the request ID,
    # channel or payload. Do not treat it as proof of body integrity.
    key = (adapter.platform, adapter.capability, adapter.resource, query['SdkAppid'], query['RequestID'])
    value = digest(page)
    if key in seen:
        require(seen[key] == value, 'delivery_conflict')
        return False
    require(len(seen) < MAX_PAGES, 'delivery_limit')
    # The timestamp check alone cannot authenticate a first delivery. Pin the
    # decoded synthetic page independently to the channel and delivery index.
    position = ('demo-request-a', 'demo-request-b').index(query['RequestID'])
    require(value == digest(example(adapter)['pages'][position]), 'unknown_callback_fixture')
    from . import parse_exchange
    parse_exchange(adapter, page)
    seen[key] = value
    return True


def exercise(adapter):
    """Only the bundled samples can reach this report. No external envelope argument."""
    base = dict(synthetic=True, trusted_delivery_verified=False, body_authenticated=False,
                decrypted=False, dispatched=False)
    if adapter.platform == 'xiaohongshu':
        readiness.checked_plan(adapter)
        challenge(dict(XHS_GET))
        return dict(base, stage='get_challenge_only', matched=True, post_verified=False)
    if adapter.platform == 'wechat':
        seen = {}
        accepted = 0
        pages = example(adapter)['pages']
        require(len(pages) == 3, 'unexpected_event_fixture')
        for letter, page in zip('aba', pages):
            query = dict(TCCC_QUERY, RequestID='demo-request-'+letter)
            accepted += message_check(adapter, query, page, EPOCH+1, seen)
        require(accepted == 2, 'unexpected_event_fixture')
        return dict(base, stage='tccc_query_only', matched=True, window_seconds=60,
                    checked=len(pages), unique_requests=accepted, repeated_requests=len(pages)-accepted)
    return None
