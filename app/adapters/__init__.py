"""Offline adapters. There is deliberately no network transport or credential API."""
import unicodedata

from core import Problem, digest, require
from . import china, forms, meta, other, readiness, wire
from .common import MAX_ITEMS, MAX_PAGES, array, obj, status_error
from .samples import example

CONTRACTS = forms.CONTRACTS + china.CONTRACTS + meta.CONTRACTS + other.CONTRACTS
INDEX = {(a.platform, a.capability): a for a in CONTRACTS}
if len(INDEX) != len(CONTRACTS):
    raise RuntimeError("duplicate_adapter")

NAMES = tuple(dict.fromkeys(a.platform for a in CONTRACTS))
DEMO_NAMES = tuple(dict.fromkeys(a.platform for a in CONTRACTS if not a.isolated))


def lookup(platform, capability=None):
    require(platform in NAMES, "unknown_platform")
    if capability is None:
        return next(a for a in CONTRACTS if a.platform == platform)
    require(isinstance(capability, str) and (platform, capability) in INDEX, "unsupported_scope")
    return INDEX[platform, capability]


def describe(a):
    return dict(platform=a.platform, capability=a.capability, kind=a.kind,
                status="offline_contract", live=False, requirements=list(a.requirements),
                auth_unimplemented=a.auth, isolated=a.isolated, local_page_bound=a.page_size,
                input_stage='decoded_event' if a.event else 'unsigned_request',
                permitted_output='validation_only' if a.isolated else 'bundled_demo_only',
                live_region=None, live_quota=None, reviewed_reference='docs/roadmap.md#'+a.platform,
                preparation=readiness.preparation(a), first_plan=readiness.checked_plan(a).public())


def validate_envelope(a, fixture):
    require(set(obj(fixture)) == {"format", "platform", "capability", "resource", "requirements",
                                 "pages", "purpose", "region"}, "unexpected_envelope")
    require(fixture["format"] == "synthetic-v1" and fixture["purpose"] == "contract_test",
            "synthetic_only")
    require(fixture["region"] == "ZZ", "region_not_enabled")
    require(fixture["platform"] == a.platform and fixture["capability"] == a.capability
            and fixture["resource"] == a.resource, "resource_mismatch")
    # Fixture assertions test the boundary. They cannot grant live access.
    requirements = array(fixture["requirements"], 32)
    require(all(isinstance(r, str) for r in requirements)
            and len(requirements) == len(a.requirements)
            and set(requirements) == set(a.requirements), "scope_mismatch")
    pages = array(fixture["pages"], MAX_PAGES)
    require(pages, "empty_fixture")
    return pages


def inspect_keys(value, depth=0):
    require(depth <= 20, "payload_too_deep")
    if isinstance(value, dict):
        for key, child in value.items():
            require(isinstance(key,str), 'invalid_payload')
            name = ''.join(c for c in unicodedata.normalize('NFKC',key).casefold() if c.isalnum())
            require(name not in {
                "accesstoken", "refreshtoken", "authorization", "headers", "cookie",
                "setcookie", "password", "apikey", "clientsecret", "signature", "encrypt", "token",
                "sign", "msgsignature", "encodingaeskey", "sessionkey", "appsecret", "encrypteddata",
                "idtoken", "bearer", "privatekey", "accesskey", "secretkey", "xapikey",
            }, "credential_field")
            inspect_keys(child, depth+1)
    elif isinstance(value, list):
        for child in value:
            inspect_keys(child, depth+1)


def parse_exchange(a, exchange):
    expected = {"body", "context"} if a.event else {"body", "status"}
    require(set(obj(exchange)) == expected, "unexpected_exchange")
    if a.event:
        require(obj(exchange["context"]) == dict(a.context), "context_mismatch")
    body = obj(exchange["body"])
    inspect_keys(body)
    if not a.event:
        status = exchange["status"]
        # Preserve quota and scope errors carried in documented response bodies.
        if type(status) is int and status in (400, 401, 403) and "error" in body and a.handle_error:
            a.handle_error(body)
        status_error(status)
    if a.handle_error is None:
        require("error" not in body, "upstream_error")
    require(not array(body.get("errors", [])), "partial_or_failed_response")
    return a.parse(a.resource, body)


def _replay(a, fixture, *, trace=None):
    description = describe(a)
    pages = validate_envelope(a, fixture)
    unique, cursors = {}, set()
    cursor = None
    skipped = duplicates = received = 0
    for index, exchange in enumerate(pages):
        require(a.event or not index or cursor is not None, "unexpected_page")
        if a.event:
            if trace is not None:
                trace.append(dict(method='EVENT', event=description['first_plan']['route'], dispatched=False,
                                  trusted_delivery_verified=False))
        else:
            request = wire.prepare(a, cursor)
            if trace is not None:
                trace.append(request.example())
            # Include a default first-page cursor (e.g. Douyin's zero) in loop detection.
            start = 0 if a.platform == 'douyin' and cursor is None else cursor
            if start is not None:
                cursors.add(start)
        page = parse_exchange(a, exchange)
        cursor = page.cursor
        require(cursor is None or cursor not in cursors, "cursor_loop")
        count = len(page.items) + page.skipped
        received += count
        require(count <= a.page_size and received <= MAX_ITEMS, "page_limit")
        skipped += page.skipped
        for item in page.items:
            if item.key in unique:
                require(unique[item.key] == item, "identity_conflict")
                duplicates += 1
            else:
                unique[item.key] = item
    summary = dict(description, pages=len(pages), received=received,
                   unique=len(unique), duplicates=duplicates, skipped=skipped,
                   continuation=cursor is not None, network=False, persisted=False,
                   coverage="supplied_fixture_only",
                   synthetic=True, authorization_verified=False)
    return summary, tuple(unique.values())


def report(platform, capability=None, fixture=None):
    """Only counts and fixed request metadata cross this diagnostic boundary."""
    a = lookup(platform, capability)
    return _replay(a, example(a) if fixture is None else fixture)[0]


def builtin_trace(platform, capability=None):
    """No file, caller-supplied fixture, address or credential is accepted."""
    a = lookup(platform, capability)
    steps = []
    summary, _ = _replay(a, example(a), trace=steps)
    if a.platform in ('xiaohongshu', 'wechat'):
        from . import callbacks
        summary['callback_check'] = callbacks.exercise(a)
    return dict(summary, steps=steps)


def reports():
    return [report(a.platform, a.capability) for a in CONTRACTS]


def demo_rows(platform, capability=None):
    """The only bridge to the desk takes bundled data, never external responses."""
    a = lookup(platform, capability)
    require(not a.isolated, "isolated_contract")
    _, items = _replay(a, example(a))
    return [dict(platform=a.platform, source_id=digest([a.platform, a.capability, a.resource, row.key]),
                 text=row.text, published=row.published,
                 context=f"synthetic / {a.kind} / {a.capability}") for row in items]
