"""Read-only mainland platform contracts. Events start after trusted decoding."""
from dataclasses import replace

from core import Problem, require
from .common import Adapter, Item, Page, Plan, array, event, more, number, obj, text, token, unix


def xhs(resource, body):
    require(body.get("ToAppId") == resource, "resource_mismatch")
    require(body.get("MsgType") == "text", "unsupported_event")
    token(body.get("FromOpenId"))
    return Page((Item(token(body.get("MsgId")), text(body.get("Content")), unix(body.get("CreateTime"))),))


def wechat(resource, body):
    require(body.get("CallbackCommand") == "Desk.SessionEventNotify"
            and body.get("Event") in ("ChatBot.UserSendMsg", "Human.UserSendMsg"), "unsupported_event")
    require(body.get("ChannelType") == resource, "resource_mismatch")
    require(body.get("CustomerServiceId") == "fixture-service", "resource_mismatch")
    require(body.get("IsContactUser") is False, "outbound_blocked")
    token(body.get("SessionId"))
    parts = []
    for elem in array(body.get("MsgBody"), 16):
        require(obj(elem).get("MsgType") == "TIMTextElem", "unsupported_event")
        parts.append(text(obj(elem.get("MsgContent")).get("Text")))
    return Page((Item(token(body.get("MsgKey")), text("\n".join(parts)), unix(body.get("EventTime"), True)),))


def douyin_request(resource, cursor):
    # Use the published HTTP URL table. Its example has a different path, pending confirmation.
    return Plan("GET", "https://open.douyin.com/api/apps/v1/item/list_comment/",
                dict(item_id=resource, open_id="fixture-owner", count=20,
                     cursor=0 if cursor is None else cursor), json_content=True)


def douyin_error(code):
    if number(code):
        raise Problem({
            28001003: "authorization_required", 28001008: "authorization_expired",
            28001014: "permission_denied", 28001018: "permission_denied",
            28001016: "application_disabled", 28001019: "application_disabled",
            28003017: "quota_exhausted", 28001005: "upstream_unavailable",
            28001006: "upstream_unavailable",
        }.get(code, "upstream_error"))


def douyin(resource, body):
    douyin_error(body.get("err_no"))
    envelope = obj(body.get("data"))
    extra = obj(envelope.get("extra"))
    douyin_error(extra.get("error_code"))
    douyin_error(extra.get("sub_error_code"))
    data = obj(envelope.get("data"))
    items = []
    for row in array(data.get("list"), 20):
        key = token(obj(row).get("comment_id"))
        items.append(Item(key, text(row.get("content")), unix(row.get("create_time"))))
    return Page(tuple(items), more(data))


def kuaishou_request(resource, cursor):
    return Plan("GET", "https://open.kuaishou.com/openapi/photo/list",
                dict(app_id=resource, count=20, **({"cursor": cursor} if cursor else {})))


def kuaishou(resource, body):
    require(type(body.get("result")) is int and body["result"] == 1, "upstream_error")
    rows = array(body.get("video_list"), 20)
    # Listing defines the next cursor by the oldest creation time. No has_more field.
    # Do not guess its time unit, or infer demand from comment_count.
    items = tuple(Item(token(obj(row).get("photo_id")), "") for row in rows)
    cursor = min(rows, key=lambda row: number(row.get("create_time")))["photo_id"] if rows else None
    return Page(items, cursor)


WECHAT = Adapter("wechat", "wechat_customer_service", "inquiry", "WeChat Customer Service",
                 ("tccc_advanced", "channel_admin_grant", "session_callback"), "verified_tccc_event",
                 event("Desk.SessionEventNotify"), wechat, 1, method="EVENT", isolated=False,
                 context=(("SdkAppid", "90005"), ("CallbackCommand", "Desk.SessionEventNotify")))

CONTRACTS = (
    Adapter("xiaohongshu", "inbound_consultation", "inquiry", "fixture-shop",
            ("merchant_miniapp", "customer_service_push"), "verified_decrypted_push",
            event("miniapp/customer-service/text"), xhs, 1, method="EVENT", isolated=False),
    WECHAT,
    replace(WECHAT, capability="official_account_inbox", resource="WeChat Official Account"),
    replace(WECHAT, capability="mini_program_inbox", resource="WeChat Mini Program"),
    Adapter("douyin", "authorized_video_comments", "comment", "@fixture+/=",
            ("ma.item.comment", "owner_grant"), "user_access_token_header",
            douyin_request, douyin, 20, isolated=False),
    Adapter("kuaishou", "authorized_videos", "catalog", "fixture-app",
            ("user_video_info",), "oauth_query", kuaishou_request, kuaishou, 20, isolated=True),
)
