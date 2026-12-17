"""Graph read contracts. Ignore all response URLs and all contact fields."""
from core import Problem, require
from .common import Adapter, Item, Page, Plan, array, iso, number, numeric_id, obj, text, token


def graph_request(host, version, edge, fields, **options):
    def build(resource, cursor):
        params = dict(fields=fields, limit=20, **options)
        if cursor is not None:
            params["after"] = cursor
        return Plan("GET", f"https://{host}/{version}/{numeric_id(resource)}/{edge}", params)
    return build


def graph_error(body):
    if "error" not in body:
        return
    code = number(obj(body["error"]).get("code"))
    if code in (102, 190):
        raise Problem("authorization_required")
    if code == 368:
        raise Problem("application_disabled")
    if code in (4, 17, 341):
        raise Problem("rate_limited")
    if code in (3, 10) or 200 <= code <= 299:
        raise Problem("permission_denied")
    raise Problem("upstream_error")


def graph_page(normalize):
    def parse(resource, body):
        graph_error(body)
        rows = array(body.get("data"), 20)
        items = []
        for row in rows:
            item = normalize(resource, obj(row))
            if item is not None:
                items.append(item)
        paging = obj(body.get("paging", {}))
        cursor = None
        # The presence of after alone does not indicate another page.
        if "next" in paging:
            require(isinstance(paging["next"], str) and paging["next"], "invalid_pagination")
            cursor = token(obj(paging.get("cursors")).get("after"))
        return Page(tuple(items), cursor, len(rows) - len(items))
    return parse


@graph_page
def facebook(resource, row):
    require(row.get("form_id") == resource, "resource_mismatch")
    key = numeric_id(row.get("id"))
    when = iso(row.get("created_time"))
    # This demo form asks exactly one allowlisted business question.
    fields = [f for f in array(row.get("field_data"), 100) if obj(f).get("name") == "service_request"]
    if not fields:
        return None
    require(len(fields) == 1, "ambiguous_field")
    answers = array(fields[0].get("values"), 10)
    return Item(key, text("\n".join(map(text, answers))), when)


@graph_page
def instagram(resource, row):
    key = numeric_id(row.get("id"))
    return Item(key, text(row.get("text")), iso(row.get("timestamp")))


@graph_page
def threads(resource, row):
    require(obj(row.get("root_post")).get("id") == resource
            and obj(row.get("replied_to")).get("id") == resource, "resource_mismatch")
    require(row.get("is_reply") is True and type(row.get("is_reply_owned_by_me")) is bool, "invalid_reply")
    if row["is_reply_owned_by_me"] or row.get("text") in (None, ""):
        return None
    return Item(numeric_id(row.get("id")), text(row.get("text")), iso(row.get("timestamp")))


CONTRACTS = (
    Adapter("facebook", "form_leads", "form", "90001",
            ("leads_retrieval", "ads_management", "pages_read_engagement", "pages_show_list",
             "pages_manage_ads", "page_lead_access"), "page_or_user_token",
            graph_request("graph.facebook.com", "v27.0", "leads", "created_time,id,form_id,field_data"),
            facebook, 20, isolated=False, handle_error=graph_error),
    Adapter("instagram", "owned_media_comments", "comment", "90002",
            ("instagram_business_basic", "instagram_business_manage_comments"), "instagram_user_token",
            graph_request("graph.instagram.com", "v27.0", "comments", "id,text,timestamp"),
            instagram, 20, isolated=False, handle_error=graph_error),
    Adapter("threads", "owned_post_replies", "reply", "90003",
            ("threads_basic", "threads_read_replies"), "threads_user_token",
            graph_request("graph.threads.com", "v1.0", "replies",
                          "id,text,timestamp,root_post,replied_to,is_reply,is_reply_owned_by_me", reverse="false"),
            threads, 20, isolated=False, handle_error=graph_error),
)
