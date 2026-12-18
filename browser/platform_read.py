"""GET-only credentialled reads, limited to explicit provider paths."""
import http.client
import re
import time
from urllib.parse import urlencode

import core
from core import require
import provider_errors
import read_https

HOSTS={'instagram':'graph.instagram.com','youtube':'youtube.googleapis.com'}
PATHS={'instagram':r'/v27\.0/(me|[0-9]{1,32}/(media|comments))',
       'youtube':r'/youtube/v3/videos'}


def exchange(channel, platform, path, params, secret):
    require(re.fullmatch(PATHS[platform],path),'invalid_route')
    require(re.fullmatch(r'[A-Za-z0-9._~+/=-]{16,4096}',secret),'invalid_credential')
    target=path+'?'+urlencode(params)
    require(secret not in target,'unsafe_request')
    header='Authorization: Bearer ' if platform=='instagram' else 'X-Goog-Api-Key: '
    request=(f'GET {target} HTTP/1.1\r\nHost: {HOSTS[platform]}\r\n'
             'User-Agent: RUNE/0.2\r\nAccept: application/json\r\nAccept-Encoding: identity\r\n'
             f'{header}{secret}\r\nConnection: close\r\n\r\n')
    channel.sendall(request.encode('ascii'))
    with http.client.HTTPResponse(channel,method='GET') as reply:
        reply.begin()
        data=provider_errors.response(reply,platform,secret)
    # Paging URLs can contain credentials. Retain only the presence of next.
    require(isinstance(data,dict),'invalid_response')
    if platform=='instagram' and isinstance(data.get('paging'),dict):
        paging=data['paging']
        for name in ('next','previous'):
            if name in paging:
                require(isinstance(paging[name],str) and paging[name],'invalid_pagination')
                paging[name]='present'
    require(secret not in core.dumps(data),'unsafe_response')
    return data


def reader(platform, secret, limit):
    require(platform in HOSTS and 1<=limit<=(5 if platform=='instagram' else 1),'request_limit')
    remaining=limit
    until=time.monotonic()+30

    def get(path, **params):
        nonlocal remaining
        require(remaining>0,'request_limit')
        require(time.monotonic()<until,'timeout')
        remaining-=1
        return read_https.fetch(HOSTS[platform],lambda tls: exchange(tls,platform,path,params,secret),until=until)

    return get
