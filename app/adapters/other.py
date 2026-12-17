"""Isolated contracts. Do not pass these items to the evidence store or ranker."""
import re

from core import Problem, require
from .common import (Adapter, Item, Page, Plan, array, event, iso, more, number,
                     numeric_id, obj, text, token, unix)


def tiktok_request(resource, cursor):
    body = dict(max_count=20)
    if cursor is not None:
        body["cursor"] = cursor
    return Plan("POST", "https://open.tiktokapis.com/v2/video/list/",
                dict(fields="id,create_time"), body, json_content=True)


def tiktok_error(body):
    code = obj(body.get("error")).get("code")
    require(isinstance(code, str), "invalid_payload")
    if code != "ok":
        raise Problem({"access_token_invalid": "authorization_required",
                       "scope_not_authorized": "permission_denied",
                       "rate_limit_exceeded": "rate_limited"}.get(code, "upstream_error"))


def tiktok(resource, body):
    tiktok_error(body)
    data = obj(body.get("data"))
    items = tuple(Item(numeric_id(obj(row).get("id")), "", unix(row.get("create_time")))
                  for row in array(data.get("videos"), 20))
    return Page(items, more(data))


def youtube_request(resource, cursor):
    params = dict(part="snippet", videoId=resource, textFormat="plainText", maxResults=20)
    if cursor is not None:
        params["pageToken"] = cursor
    return Plan("GET", "https://youtube.googleapis.com/youtube/v3/commentThreads", params)


def youtube_error(body):
    if "error" in body:
        for err in array(obj(body["error"]).get("errors", []), 16):
            if obj(err).get("reason") == "quotaExceeded":
                raise Problem("quota_exhausted")
        raise Problem("permission_denied" if obj(body["error"]).get("code") == 403 else "upstream_error")


def youtube(resource, body):
    youtube_error(body)
    items = []
    for thread in array(body.get("items"), 20):
        snippet = obj(obj(thread).get("snippet"))
        require(snippet.get("videoId") == resource, "resource_mismatch")
        comment = obj(snippet.get("topLevelComment"))
        fields = obj(comment.get("snippet"))
        require(fields.get("videoId", resource) == resource, "resource_mismatch")
        text(fields.get("textDisplay"))
        items.append(Item(token(comment.get("id")), "", iso(fields.get("publishedAt"))))
    return Page(tuple(items), token(body["nextPageToken"]) if "nextPageToken" in body else None)


def x_request(resource, cursor):
    params = {"max_results": 20, "tweet.fields": "created_at"}
    if cursor is not None:
        params["pagination_token"] = cursor
    return Plan("GET", f"https://api.x.com/2/users/{numeric_id(resource)}/mentions", params)


def mentions(resource, body):
    meta = obj(body.get("meta"))
    count = number(meta.get("result_count"))
    rows = array(body.get("data", []), 20)
    require(count == len(rows), "count_mismatch")
    items = []
    for row in rows:
        text(obj(row).get("text"))
        items.append(Item(numeric_id(row.get("id")), "", iso(row.get("created_at"))))
    cursor = None
    if "next_token" in meta:
        cursor = token(meta["next_token"])
        require(re.fullmatch("[0-9a-vA-V]+={0,6}", cursor), "invalid_pagination")
    return Page(tuple(items), cursor)


def reddit(resource, body):
    # After the onCommentCreate safety check, never onCommentSubmit.
    require(body.get("type") == "CommentCreate", "unsupported_event")
    row = obj(body.get("comment"))
    require(row.get("postId") == resource, "resource_mismatch")
    text(row.get("body"))
    key = token(row.get("id"))
    require(re.fullmatch(r"t1_[a-z0-9]+", key), "invalid_identifier")
    return Page((Item(key, ""),))


CONTRACTS = (
    Adapter("tiktok", "authorized_videos", "catalog", "fixture-owner",
            ("login_kit", "tiktok_api_approval", "user.info.basic", "video.list"), "user_bearer",
            tiktok_request, tiktok, 20, method="POST", isolated=True, handle_error=tiktok_error),
    Adapter("youtube", "comment_view", "comment", "fixture0000",
            ("public_published", "youtube_data_api"), "project_key_or_oauth",
            youtube_request, youtube, 20, isolated=True, handle_error=youtube_error),
    Adapter("x", "own_mentions", "mention", "90004",
            ("tweet.read", "users.read", "approved_use", "credits"),
            "oauth2_user", x_request, mentions, 20, isolated=True),
    Adapter("reddit", "community_comment_event", "comment", "t3_fixture",
            ("installed_community", "api_approval", "written_commercial_approval"),
            "devvit_context", event("onCommentCreate"), reddit, 1, method="EVENT", isolated=True,
            context=(("subredditName", "fixture_community"),)),
)
