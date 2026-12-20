"""One authorized HTTPS endpoint per invocation. No ambient cookies or proxies."""
import email.utils
import http.client
import ipaddress
import re
import socket
import ssl
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlsplit
from datetime import timezone
if __name__ == "__main__":
    sys.path.insert(0, str(Path(__file__).resolve().parent))
from site_policy import SOCIAL, excluded
from core import Problem, clean, decode, dumps, instant, link, require, tag
import time
import portable

NETWORK_ENABLED = False  # Offline distribution. No configuration override.
CAP = 512 * 1024
TYPES = ('application/rss+xml', 'application/atom+xml', 'application/xml', 'text/xml')


def endpoint(url):
    link(url)
    u = urlsplit(url)
    labels = u.hostname.split('.')
    require(len(u.hostname) < 254 and len(labels) >= 2 and re.fullmatch('[a-z]{2,24}', labels[-1])
            and all(re.fullmatch('[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', label) for label in labels)
            and labels[-1] not in ('internal','localhost','local','lan','home','test','invalid','example','onion','arpa')
            and re.fullmatch('/[a-zA-Z0-9_./~-]*', u.path)
            and not any(p in ('.','..') for p in u.path.split('/')) and '//' not in u.path,
            "invalid_endpoint")
    require(not excluded(u.hostname, SOCIAL), 'platform_not_feed')
    return u


def authorize(policy, name, task):
    tag(name)
    require(isinstance(policy, dict) and name in policy, "source_not_allowed")
    spec = policy[name]
    require(isinstance(spec, dict) and set(spec) == {'url','basis','task','allow'}
            and spec['allow'] is True and spec['task'] == tag(task)
            and len(clean(spec['basis'], 240).strip()) >= 8, "permission_required")
    endpoint(spec['url'])
    return spec


def reserve(db, spec):
    # An attempt consumes the slot even on failure. One rate limit per host across tasks.
    host = endpoint(spec['url']).hostname
    now = int(time.time())
    with db:
        db.execute("CREATE TABLE IF NOT EXISTS feed_attempts(host TEXT PRIMARY KEY, attempted INTEGER)")
        result = db.execute("""INSERT INTO feed_attempts(host,attempted) VALUES(?,?)
           ON CONFLICT(host) DO UPDATE SET attempted=excluded.attempted
           WHERE feed_attempts.attempted <= excluded.attempted - 900""", (host, now))
        require(result.rowcount == 1, "feed_cooldown")


def public_address(host):
    # A records only. Avoid search domains, IP literals, IPv6 transition tunnels and re-resolution.
    answers = socket.getaddrinfo(host + '.', 443, socket.AF_INET, socket.SOCK_STREAM)
    require(answers, "no_addresses")
    for answer in answers:
        ip = ipaddress.IPv4Address(answer[4][0])
        require(ip.is_global and not ip.is_multicast and not ip.is_reserved
                and not ip.is_loopback and not ip.is_link_local and not ip.is_unspecified
                and not ip.is_private and not any(ip in ipaddress.ip_network(net) for net in
                     ('192.0.0.0/24','192.88.99.0/24','100.64.0.0/10','168.63.129.16/32')),
                "non_public_address")
    return answers[0][4][0]


def read_response(resp):
    require(not 300 <= resp.status < 400, "redirect_denied")
    require(resp.status == 200, "http_" + str(resp.status))
    require(resp.getheader('Content-Type','').split(';')[0].strip().lower() in TYPES, "not_xml")
    require(resp.getheader('Content-Encoding','identity').lower() == 'identity', "encoding_denied")
    size = resp.getheader('Content-Length')
    transfer = resp.getheader('Transfer-Encoding')
    require(transfer is None or (transfer.lower() == 'chunked' and size is None), 'invalid_framing')
    if size is not None:
        require(re.fullmatch('[0-9]{1,9}', size) and int(size) <= CAP, "size_limit")
    body = resp.read(CAP+1)
    require(len(body) <= CAP, "size_limit")
    require(size is None or len(body) == int(size), "truncated")
    return body


def fetch(url):
    require(NETWORK_ENABLED, 'offline_build')
    u = endpoint(url)
    addr = public_address(u.hostname)
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_default_certs()
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as tcp:
        tcp.settimeout(5)
        tcp.connect((addr, 443))
        with ctx.wrap_socket(tcp, server_hostname=u.hostname) as tls:
            require(tls.getpeername()[0] == addr, "peer_mismatch")
            request = ('GET ' + u.path + ' HTTP/1.1\r\nHost: ' + u.hostname +
                       '\r\nUser-Agent: LocalFeedReader/0.1\r\nAccept: application/atom+xml, application/rss+xml, application/xml, text/xml\r\nAccept-Encoding: identity\r\nConnection: close\r\n\r\n')
            tls.sendall(request.encode('ascii'))
            with http.client.HTTPResponse(tls) as resp:
                resp.begin()
                return read_response(resp)


class BoundedTree(ET.TreeBuilder):
    def __init__(self):
        super().__init__()
        self.depth = self.nodes = 0

    def start(self, tag, attrs):
        self.depth += 1
        self.nodes += 1
        require(self.depth <= 32 and self.nodes <= 5000 and len(attrs) <= 40, 'xml_limit')
        return super().start(tag,attrs)

    def end(self, tag):
        self.depth -= 1
        return super().end(tag)


def xml_root(body):
    """Shared bounded UTF-8 parser for local and synthetic XML sources."""
    require(0 < len(body) <= CAP, "size_limit")
    text = body.decode("utf-8-sig")
    require('\x00' not in text and not re.search(r'<!\s*(?:DOCTYPE|ENTITY)', text, re.I), "unsafe_xml")
    try:
        return ET.fromstring(text, parser=ET.XMLParser(target=BoundedTree()))
    except (ET.ParseError, LookupError):
        raise Problem("invalid_xml") from None


_BLOCK_TAGS = frozenset("""
    address article aside blockquote br caption dd details dialog div dl dt fieldset
    figcaption figure footer form h1 h2 h3 h4 h5 h6 header hgroup hr li main menu nav
    ol p pre section summary table tbody td tfoot th thead tr ul
""".split())


def _field(entry, name):
    element = entry.find(name)
    if element is None:
        return ''
    parts = []

    def boundary():
        if parts and not parts[-1][-1].isspace():
            parts.append('\n')

    def visit(node):
        if node.text:
            parts.append(node.text)
        for child in node:
            block = child.tag.rsplit('}',1)[-1].lower() in _BLOCK_TAGS
            if block:
                boundary()
            visit(child)
            if block:
                boundary()
            if child.tail:
                parts.append(child.tail)

    visit(element)
    return ''.join(parts)


def _without_date_comments(raw):
    # Only balanced trailing comments may follow the zone. Ignore quoted parentheses.
    start = raw.find('(')
    if start == -1:
        return raw
    depth = 0
    escaped = False
    for char in raw[start:]:
        if escaped:
            escaped = False
        elif char == '(':
            depth += 1
        elif not depth:
            require(char.isspace(), 'invalid_time')
        elif char == ')':
            depth -= 1
        elif char == '\\':
            escaped = True
    require(depth == 0, 'invalid_time')
    return raw[:start]


def _rss_date(raw):
    text = _without_date_comments(raw).strip()
    require(re.search(r'\s[0-9]{1,2}:[0-9]{2}(?::[0-9]{2})?\s+'
                      r'(?:[+-](?:[01][0-9]|2[0-3])[0-5][0-9]|[a-zA-Z]+)$',text), 'invalid_time')
    try:
        date = email.utils.parsedate_to_datetime(text)
        require(date.tzinfo, 'invalid_time')
        return date.astimezone(timezone.utc).isoformat()
    except (ValueError, TypeError, IndexError, OverflowError):
        raise Problem('invalid_time') from None


def parse_feed(body, name):
    root = xml_root(body)
    ns = '{http://www.w3.org/2005/Atom}'
    atom = root.tag == ns+'feed'
    require(atom or root.tag == 'rss' and root.find('channel') is not None, 'unsupported_feed')
    entries = root.findall(ns+'entry' if atom else 'channel/item')
    require(len(entries) <= 100, "entry_limit")
    records = []
    for entry in entries:
        prefix = ns if atom else ''
        title = _field(entry,prefix+'title')
        summary = _field(entry,ns+'summary' if atom else 'description')
        value = '\n'.join(x.strip() for x in [title, summary] if x.strip())
        require(value, 'empty_entry')
        if atom:
            url = next((a.get('href') for a in entry.findall(ns+'link') if a.get('rel','alternate')=='alternate'), None)
            key = entry.findtext(ns+'id')
            date = entry.findtext(ns+'published')
        else:
            url = entry.findtext('link')
            key = entry.findtext('guid')
            date = entry.findtext('pubDate')
        row = dict(platform='feed', text=value)
        if url:
            row['url'] = link(url.strip())
        require(key or url, "missing_source")
        row['source_id'] = name + '/' + clean((key or url).strip(), 159)
        if date:
            if atom:
                instant(date.strip())
                row['published'] = date.strip()
            else:
                row['published'] = _rss_date(date)
        records.append(row)
    return records


def download(spec, name):
    require(NETWORK_ENABLED, 'offline_build')
    # Watchdog also bounds DNS lookup and slow trickle responses.
    try:
        result = subprocess.run([sys.executable, '-I', '-S', '-B', str(Path(__file__).resolve())],
                                input=dumps(spec).encode(), capture_output=True, timeout=15, env=portable.child_env())
    except subprocess.TimeoutExpired:
        raise Problem("feed_timeout") from None
    if result.returncode:
        reason = result.stderr.decode('ascii','replace')
        raise Problem(reason if re.fullmatch('[a-z_0-9]{1,50}', reason) else "feed_error")
    try:
        return parse_feed(result.stdout, name)
    except Problem:
        raise
    except (ValueError, TypeError, OverflowError, IndexError):
        raise Problem('invalid_feed_data') from None


if __name__ == '__main__':
    try:
        require(NETWORK_ENABLED, 'offline_build')
        spec = decode(sys.stdin.buffer.read(8193).decode())
        require(isinstance(spec,dict), 'permission_required')
        authorize({'entry':spec}, 'entry', spec.get('task'))
        sys.stdout.buffer.write(fetch(spec['url']))
    except Exception as err:
        sys.stderr.write(str(err) if isinstance(err, Problem) else "network_error")
        sys.exit(1)
