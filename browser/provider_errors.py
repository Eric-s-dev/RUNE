"""Bounded error projection. Never retain messages, request identifiers or arbitrary reasons."""
import http.client

import core
import read_https

# Graph API error-handling and rate-limiting guides. Subcodes can override
# the generic OAuth error, especially checkpoints and missing account roles.
def graph_kind(code, subcode):
    if code in (102,190):
        if subcode in (459,464):
            return 'challenge'
        if subcode==492:
            return 'permission_denied'
        return 'invalid_credential'
    if code in (3,10) or (code is not None and 200<=code<=299):
        return 'permission_denied'
    if code in (4,17,32,341,613,80002):
        return 'rate_limited'
    if code==100:
        return 'unsupported_parameter'
    if code==368:
        return 'application_restricted'
    if code in (1,2):
        return 'http_unavailable'
    return None


# Prefer a refusal over a potentially recoverable reason in mixed errors.
REASONS={
    'rate_limited': ('quotaExceeded','dailyLimitExceeded','rateLimitExceeded','userRateLimitExceeded',
                     'RATE_LIMIT_EXCEEDED','QUOTA_EXCEEDED'),
    'application_restricted': ('accessNotConfigured','SERVICE_DISABLED','API_KEY_SERVICE_BLOCKED',
                               'API_KEY_IP_ADDRESS_BLOCKED','API_KEY_HTTP_REFERRER_BLOCKED'),
    'permission_denied': ('forbidden','insufficientPermissions','accessDenied','PERMISSION_DENIED'),
    'invalid_credential': ('keyExpired','keyInvalid','authError','API_KEY_INVALID','API_KEY_EXPIRED'),
    'unsupported_parameter': ('invalidParameter','badRequest','invalidFilters','unexpectedParameter',
                              'missingRequiredParameter','incompatibleParameters'),
    'http_unavailable': ('backendError','internalError'),
}


def youtube_kind(error):
    reasons=set()
    for field in ('errors','details'):
        items=error.get(field)
        if isinstance(items,list):
            for item in items:
                if isinstance(item,dict) and isinstance(item.get('reason'),str):
                    reasons.add(item['reason'])
    for kind,known in REASONS.items():
        for reason in known:
            if reason in reasons:
                return kind,reason
    return None,None


REFUSALS={'rate_limited','permission_denied','application_restricted','challenge'}


class Failure(core.Problem):
    def __init__(self, kind, details):
        super().__init__(kind)
        self.details=details


def classify(platform,status,data,secret):
    error=data.get('error') if isinstance(data,dict) else None
    details={}
    kind=None
    if isinstance(error,dict):
        # Reject booleans, floats, identifiers and arbitrary numeric strings.
        for name in ('code','error_subcode'):
            value=error.get(name)
            if type(value) is int and 0<=value<=2**31-1:
                details[name]=value
        if platform=='instagram':
            kind=graph_kind(details.get('code'),details.get('error_subcode'))
        else:
            kind,reason=youtube_kind(error)
            if reason:
                details['reason']=reason
        # An echoed credential suppresses all details, never a mandatory stop.
        if secret in core.dumps(data):
            details.clear()
            if kind not in REFUSALS:
                kind='unsafe_response'
    if status==429:
        kind='rate_limited'
    elif status==403 and kind not in REFUSALS:
        kind='http_forbidden'
    if not kind:
        kind={401:'invalid_credential',404:'not_found'}.get(
            status,'http_unavailable' if status>=500 else 'upstream_error')
    raise Failure(kind,details)


def response(reply,platform,secret):
    status=reply.status
    if 300<=status<400 or reply.getheader('Location'):
        raise core.Problem('redirect')
    if status!=200:
        # Never let an unreadable, oversized or truncated body downgrade a refusal.
        try:
            data=read_https.json_body(reply)
        except (core.Problem,http.client.HTTPException,OSError):
            data=None
        classify(platform,status,data,secret)
    data=read_https.json_body(reply)
    if isinstance(data,dict) and 'error' in data:
        classify(platform,status,data,secret)
    return data
