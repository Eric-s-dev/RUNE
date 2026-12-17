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
MAX_RESPONSE = 512 * 1024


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


def prepare(adapter, cursor=None):
    key = (adapter.platform, adapter.capability)
    require(not adapter.event and key in READS, 'not_http_contract')
    host, path, field = READS[key]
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
    first = adapter.build(adapter.resource, None)
    query, body = dict(first.query), dict(first.body)
    if cursor is not None:
        (body if post else query)[field] = cursor
    require(request.query == query and request.body == body
            and request.json_content == first.json_content, 'request_scope_changed')
    require(set(query) <= {'fields', 'count', 'item_id', 'open_id', 'app_id', 'cursor', 'after',
                           'limit', 'reverse', 'part', 'videoId', 'textFormat', 'maxResults',
                           'pageToken', 'max_results', 'tweet.fields', 'pagination_token',
                           'majorDimension', 'valueRenderOption'}, 'unexpected_parameter')
    require(set(body) <= ({'max_count', 'cursor'} if post else set()), 'unexpected_body')
    target = path + ('?' + urlencode(query) if query else '')
    require(target.isascii() and len(target) <= 4096, 'oversized_target')
    headers = [('Accept', 'application/json')]
    if request.json_content:
        headers.append(('Content-Type', 'application/json'))
    payload = b''
    if post:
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
