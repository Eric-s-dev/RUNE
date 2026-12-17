"""Data types and strict decoders shared by the offline platform contracts."""
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Callable, Optional, Tuple, Union
from urllib.parse import urlencode

from core import Problem, clean, instant, require

Cursor = Optional[Union[str, int]]
MAX_PAGES = 8
MAX_ITEMS = 500


@dataclass(frozen=True)
class Plan:
    """An unsigned read or an event subscription description. Never dispatched."""
    method: str
    route: str
    query: dict = field(default_factory=dict)
    body: dict = field(default_factory=dict)
    json_content: bool = False

    def public(self):
        # Only used on a first request built with repository fixture identifiers.
        return dict(method=self.method, route=self.route, query=urlencode(self.query), body=self.body,
                    headers={"Content-Type": "application/json"} if self.json_content else {})


@dataclass(frozen=True)
class Item:
    key: str
    text: str = field(repr=False)
    published: str = ""


@dataclass(frozen=True)
class Page:
    items: Tuple[Item, ...]
    cursor: Cursor = None
    skipped: int = 0


@dataclass(frozen=True)
class Adapter:
    platform: str
    capability: str
    kind: str
    resource: str
    requirements: Tuple[str, ...]
    auth: str
    build: Callable[[str, Cursor], Plan]
    parse: Callable[[str, dict], Page]
    page_size: int
    method: str = "GET"
    isolated: bool = True
    handle_error: Optional[Callable[[dict], None]] = None
    context: Tuple[Tuple[str, str], ...] = ()

    @property
    def event(self):
        return self.method == "EVENT"


def obj(value):
    require(isinstance(value, dict), "invalid_payload")
    return value


def array(value, limit=MAX_ITEMS):
    require(isinstance(value, list), "invalid_payload")
    require(len(value) <= limit, "page_limit")
    return value


def number(value, low=0):
    require(type(value) is int and low <= value < 2**63, "invalid_number")
    return value


def token(value, limit=1024):
    require(isinstance(value, str) and 0 < len(value) <= limit
            and re.fullmatch(r"[-A-Za-z0-9_@.:+/=~%]+", value), "invalid_identifier")
    return value


def numeric_id(value):
    require(isinstance(value, str) and re.fullmatch("[0-9]{1,32}", value), "invalid_identifier")
    return value


def text(value):
    return clean(value, 4000)


def unix(value, millis=False):
    seconds, remainder = divmod(number(value), 1000 if millis else 1)
    try:
        return datetime.fromtimestamp(seconds, timezone.utc).replace(microsecond=remainder * 1000).isoformat()
    except (OSError, OverflowError, ValueError):
        raise Problem("invalid_time") from None


def iso(value):
    return instant(re.sub(r"([+-][0-9]{2})([0-9]{2})\Z", r"\1:\2", clean(value, 50)))


def more(data):
    require(type(data.get("has_more")) is bool, "invalid_pagination")
    if "cursor" in data or data["has_more"]:
        number(data.get("cursor"))
    return data["cursor"] if data["has_more"] else None


def event(route):
    def describe(resource, cursor):
        require(cursor is None, "invalid_pagination")
        return Plan("EVENT", route)
    return describe


def status_error(status):
    require(type(status) is int and 100 <= status < 600, "invalid_http_status")
    if status == 200:
        return
    if 300 <= status < 400:
        raise Problem("redirect_blocked")
    if status >= 500:
        raise Problem("upstream_unavailable")
    raise Problem({401: "authorization_required", 402: "payment_required",
                   403: "permission_denied", 404: "resource_not_found",
                   429: "rate_limited"}.get(status, "unexpected_http_status"))
