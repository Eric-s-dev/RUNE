"""Prepare bounded, credential-free read requests. No transport or retries."""
from dataclasses import dataclass
import json
import re
from urllib.parse import urlencode

from core import decode, require
from .common import number, obj, status_error, token

# Bind each synthetic contract to one reviewed endpoint. A response can supply
# a pagination value, never the destination, path, method or selected fields.
READS = {
    ('douyin', 'authorized_video_comments'): ('open.douyin.com', '/api/apps/v1/item/list_comment/', 'cursor'),
    ('kuaishou', 'authorized_videos'): ('open.kuaishou.com', '/openapi/photo/list', 'cursor'),
    ('tiktok', 'mapped_form_sheet'): ('sheets.googleapis.com',
                                      '/v4/spreadsheets/fixture-sheet/values/Inbound!A1:B21', ''),
    ('tiktok', 'authorized_videos'): ('open.tiktokapis.com', '/v2/video/list/', 'cursor'),
    ('facebook', 'form_leads'): ('graph.facebook.com', '/v27.0/90001/leads', 'after'),
    ('instagram', 'owned_media_comments'): ('graph.instagram.com', '/v27.0/90002/comments', 'after'),
    ('threads', 'owned_post_replies'): ('graph.threads.com', '/v1.0/90003/replies', 'after'),
    ('youtube', 'comment_view'): ('youtube.googleapis.com', '/youtube/v3/commentThreads', 'pageToken'),
    ('x', 'own_mentions'): ('api.x.com', '/2/users/90004/mentions', 'pagination_token'),
}
# Check the *first* page independently of the request builder as well. Reusing
# build(..., None) for the baseline would accept widened fields on every page.
# Bind test resources too, even on paths where they are absent from the URL.
SCOPES = {
    ('douyin', 'authorized_video_comments'): ('@fixture+/=', dict(
        item_id='@fixture+/=', open_id='fixture-owner', count=20, cursor=0)),
    ('kuaishou', 'authorized_videos'): ('fixture-app', dict(app_id='fixture-app', count=20)),
    ('tiktok', 'mapped_form_sheet'): ('fixture-sheet', dict(
        majorDimension='ROWS', valueRenderOption='FORMATTED_VALUE')),
    ('tiktok', 'authorized_videos'): ('fixture-owner', dict(fields='id,create_time')),
    ('facebook', 'form_leads'): ('90001', dict(fields='created_time,id,form_id,field_data', limit=20)),
    ('instagram', 'owned_media_comments'): ('90002', dict(fields='id,text,timestamp', limit=20)),
    ('threads', 'owned_post_replies'): ('90003', dict(
        fields='id,text,timestamp,root_post,replied_to,is_reply,is_reply_owned_by_me',
        limit=20, reverse='false')),
    ('youtube', 'comment_view'): ('fixture0000', dict(
        part='snippet', videoId='fixture0000', textFormat='plainText', maxResults=20)),
    ('x', 'own_mentions'): ('90004', {'max_results':20, 'tweet.fields':'created_at'}),
}
MAX_RESPONSE = 512 * 1024


def _exact(actual, fixed):
    # JSON booleans and floats can compare equal to integer pagination values.
    return (type(actual) is dict and actual.keys() == fixed.keys()
            and all(type(actual[k]) is type(v) and actual[k] == v for k, v in fixed.items()))


@dataclass(frozen=True)
class Prepared:
    method: str
    host: str
    target: str
    headers: tuple
    payload: bytes

    def example(self):
        # Expose built-in synthetic traces only. No external response cursors.
        return dict(method=self.method, origin='https://' + self.host, target=self.target,
                    headers=dict(self.headers), body_utf8=self.payload.decode('utf-8'),
                    authentication=False, dispatched=False)


def checked_plan(adapter, cursor=None):
    key = (adapter.platform, adapter.capability)
    require(not adapter.event and key in READS, 'not_http_contract')
    host, path, field = READS[key]
    require(key in SCOPES and adapter.resource == SCOPES[key][0]
            and type(adapter.page_size) is int and adapter.page_size == 20,
            'request_scope_changed')
    post = key == ('tiktok', 'authorized_videos')
    if cursor is not None:
        require(field, 'invalid_pagination')
        if post or adapter.platform == 'douyin':
            number(cursor)
        else:
            token(cursor)
            if adapter.platform == 'x':
                require(re.fullmatch('[0-9a-vA-V]+={0,6}', cursor), 'invalid_pagination')
    request = adapter.build(adapter.resource, cursor)
    method = 'POST' if post else 'GET'
    require(request.method == adapter.method == method, 'unexpected_method')
    require(request.route == 'https://' + host + path, 'endpoint_changed')
    query, body = dict(SCOPES[key][1]), {'max_count':20} if post else {}
    if cursor is not None:
        (body if post else query)[field] = cursor
    require(type(request.query) is dict and request.query.keys() <= query.keys(), 'unexpected_parameter')
    require(type(request.body) is dict and request.body.keys() <= body.keys(), 'unexpected_body')
    require(_exact(request.query, query) and _exact(request.body, body)
            and request.json_content is (post or adapter.platform == 'douyin'), 'request_scope_changed')
    return request


def prepare(adapter, cursor=None):
    request = checked_plan(adapter, cursor)
    host, path, _ = READS[adapter.platform, adapter.capability]
    method, query, body = request.method, request.query, request.body
    target = path + ('?' + urlencode(query) if query else '')
    require(target.isascii() and len(target) <= 4096, 'oversized_target')
    headers = [('Accept', 'application/json')]
    if request.json_content:
        headers.append(('Content-Type', 'application/json'))
    payload = b''
    if method == 'POST':
        require(request.json_content and body.get('max_count') == adapter.page_size, 'unexpected_body')
        payload = json.dumps(body, separators=(',', ':'), allow_nan=False).encode('utf-8')
        headers.append(('Content-Length', str(len(payload))))
    return Prepared(method, host, target, tuple(headers), payload)


def response(status, media_type, raw, encoding='identity'):
    """Decode one already bounded synthetic response. Never follow URLs or decompress."""
    if type(status) is not int or status not in (200, 400, 401, 403):
        status_error(status)
    require(type(raw) is bytes and len(raw) <= MAX_RESPONSE, 'size_limit')
    require(encoding == 'identity', 'unexpected_encoding')
    if not (isinstance(media_type, str) and re.fullmatch(
            r'application/json(?:[ \t]*;[ \t]*charset[ \t]*=[ \t]*(?:"utf-8"|utf-8))?', media_type, re.I)):
        if status != 200:
            status_error(status)
        require(False, 'unexpected_content_type')
    if not raw and status != 200:
        status_error(status)
    try:
        data = raw.decode('utf-8')
    except UnicodeDecodeError:
        require(False, 'invalid_encoding')
    return dict(status=status, body=obj(decode(data)))
