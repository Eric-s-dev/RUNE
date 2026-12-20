"""Fixed-host transport for standalone operator commands only."""
from contextlib import contextmanager
import http.client
import os
import re
import signal
import socket
import ssl
import time

import core
from core import require
import feeds

HOSTS = ('api.ted.europa.eu','graph.instagram.com','youtube.googleapis.com')
CAP = 64 * 1024


def parse_http(reply):
    status = reply.status
    if status!=200:
        if 300<=status<400:
            raise core.Problem('redirect')
        codes = {401:'http_unauthorized',403:'http_forbidden',404:'not_found',429:'rate_limited'}
        raise core.Problem(codes.get(status,'http_unavailable' if status>=500 else 'http_error'))
    return json_body(reply)


def json_body(reply):
    media = reply.getheader('Content-Type','').lower()
    require(re.fullmatch(r'application/json(?:\s*;\s*charset\s*=\s*(?:"utf-8"|utf-8))?',media),'response_type')
    require(reply.getheader('Content-Encoding','identity').lower()=='identity','encoding_denied')
    require(not reply.getheader('Location'),'redirect')
    size = reply.getheader('Content-Length')
    te = reply.getheader('Transfer-Encoding')
    require((size is None and te is not None and te.lower()=='chunked') or
            (te is None and size is not None and re.fullmatch('[0-9]{1,9}',size)),'invalid_framing')
    require(size is None or int(size)<=CAP,'too_large')
    raw=reply.read(CAP+1)
    require(len(raw)<=CAP,'too_large')
    require(size is None or len(raw)==int(size),'truncated')
    try:
        return core.decode(raw.decode('utf-8'))
    except (ValueError,UnicodeError):
        raise core.Problem('invalid_json') from None


@contextmanager
def deadline(until):
    # This standalone command runs on the POSIX main thread. Bound DNS, TLS and
    # the entire read, in addition to individual socket operation timeouts.
    require(os.name=='posix','live_read_requires_posix_timeout')
    def stop(*unused):
        raise core.Problem('timeout')
    require(not any(signal.getitimer(signal.ITIMER_REAL)),'existing_timer')
    old=signal.signal(signal.SIGALRM,stop)
    try:
        seconds=15 if until is None else min(15,until-time.monotonic())
        require(seconds>0,'timeout')
        signal.setitimer(signal.ITIMER_REAL,seconds)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,old)


def fetch(host, exchange, *, until=None):
    require(host in HOSTS,'invalid_host')
    # A raw fixed-peer connection must not silently work around local proxy or trust settings.
    restricted={'http_proxy','https_proxy','all_proxy','ssl_cert_file','ssl_cert_dir','sslkeylogfile'}
    require(not any(k.lower() in restricted and v for k,v in os.environ.items()),'network_policy_required')
    try:
        with deadline(until):
            address=feeds.public_address(host)
            context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.minimum_version=ssl.TLSVersion.TLSv1_2
            context.load_default_certs()
            with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
                sock.settimeout(5)
                sock.connect((address,443))
                with context.wrap_socket(sock,server_hostname=host) as tls:
                    require(tls.getpeername()==(address,443),'peer_mismatch')
                    return exchange(tls)
    except (socket.timeout,TimeoutError):
        raise core.Problem('timeout') from None
    except ssl.SSLError:
        raise core.Problem('tls_error') from None
    except (http.client.HTTPException,OSError):
        raise core.Problem('network_error') from None
