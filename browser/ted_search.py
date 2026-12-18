"""Standalone TED Search API v3 reader for one active standard procurement reference.

No title, contact, body, free-form query or link traversal. Never imported by run.py.
"""
from contextlib import contextmanager
from datetime import datetime
import argparse
import http.client
import os
from pathlib import Path
import re
import signal
import socket
import ssl
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/'browser'),str(ROOT/'app')]
import core
from core import require
import eforms
import feeds
import public_guard

HOST = 'api.ted.europa.eu'
PATH = '/v3/notices/search'
ENDPOINT = 'https://' + HOST + PATH
CAP = 64 * 1024
FIELDS = ('publication-number','publication-date','notice-type','classification-cpv')
# A small product allowlist of EU performance locations. No inference of buyer location.
COUNTRIES = frozenset('AUT BEL BGR HRV CYP CZE DNK EST FIN FRA DEU GRC HUN IRL ITA LVA LTU LUX MLT NLD POL PRT ROU SVK SVN ESP SWE'.split())


def clock():
    return time.time()


def code(value):
    return (isinstance(value,str) and re.fullmatch('[0-9]{8}',value) and value!='00000000')


def validate(scope):
    require(isinstance(scope,dict) and set(scope)=={'cpv','country','permission_ref','valid_until'},
            'invalid_scope')
    require(code(scope['cpv']),'invalid_cpv')
    require(isinstance(scope['country'],str) and scope['country'] in COUNTRIES,'invalid_country')
    require(core.tag(scope['permission_ref'])!='fixture','fixture_only')
    expiry = datetime.fromisoformat(core.instant(scope['valid_until'])).timestamp()
    require(30 <= expiry-clock() <= 3600,'expired_or_too_long')


def body(scope):
    # Never accept operators, wildcards, caller-supplied field names or pagination.
    require(code(scope['cpv']) and scope['country'] in COUNTRIES,'invalid_scope')
    query = ('notice-type = cn-standard AND classification-cpv = ' + scope['cpv']
             + ' AND place-of-performance = ' + scope['country'])
    return dict(query=query, fields=list(FIELDS), page=1, limit=1, scope='ACTIVE',
                checkQuerySyntax=False, paginationMode='PAGE_NUMBER', onlyLatestVersions=True)


def parse_http(reply):
    status = reply.status
    if status!=200:
        if 300<=status<400:
            raise core.Problem('redirect')
        codes = {401:'http_unauthorized',403:'http_forbidden',404:'not_found',429:'rate_limited'}
        raise core.Problem(codes.get(status,'http_unavailable' if status>=500 else 'http_error'))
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


def exchange(channel,scope):
    # The wire encoder is shared with the loopback tests. Never follow a response URL.
    data=core.dumps(body(scope)).encode('ascii')
    head=(f'POST {PATH} HTTP/1.1\r\nHost: {HOST}\r\n'
          'User-Agent: RUNE-Procurement/0.2\r\nContent-Type: application/json\r\n'
          'Accept: application/json\r\nAccept-Encoding: identity\r\n'
          f'Content-Length: {len(data)}\r\nConnection: close\r\n\r\n')
    channel.sendall(head.encode('ascii')+data)
    with http.client.HTTPResponse(channel,method='POST') as reply:
        reply.begin()
        return parse_http(reply)


@contextmanager
def deadline():
    # This standalone command runs on the POSIX main thread. Bound DNS, TLS and
    # the entire read, in addition to individual socket operation timeouts.
    def stop(*unused):
        raise core.Problem('timeout')
    require(not any(signal.getitimer(signal.ITIMER_REAL)),'existing_timer')
    old=signal.signal(signal.SIGALRM,stop)
    try:
        signal.setitimer(signal.ITIMER_REAL,15)
        yield
    finally:
        signal.setitimer(signal.ITIMER_REAL,0)
        signal.signal(signal.SIGALRM,old)


def fetch(scope):
    validate(scope)
    # A raw fixed-peer connection must not silently work around local proxy or trust settings.
    restricted={'http_proxy','https_proxy','all_proxy','ssl_cert_file','ssl_cert_dir','sslkeylogfile'}
    require(not any(k.lower() in restricted and v for k,v in os.environ.items()),'network_policy_required')
    try:
        with deadline():
            address=feeds.public_address(HOST)
            context=ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
            context.minimum_version=ssl.TLSVersion.TLSv1_2
            context.load_default_certs()
            with socket.socket(socket.AF_INET,socket.SOCK_STREAM) as sock:
                sock.settimeout(5)
                sock.connect((address,443))
                with context.wrap_socket(sock,server_hostname=HOST) as tls:
                    require(tls.getpeername()==(address,443),'peer_mismatch')
                    validate(scope)
                    return exchange(tls,scope)
    except (socket.timeout,TimeoutError):
        raise core.Problem('timeout') from None
    except ssl.SSLError:
        raise core.Problem('tls_error') from None
    except (http.client.HTTPException,OSError):
        raise core.Problem('network_error') from None


def project(result,scope,*,synthetic):
    """Reject extra response fields. Links are opaque, never used or returned."""
    require(type(synthetic) is bool,'invalid_mode')
    require(isinstance(result,dict) and {'notices','totalNoticeCount'}<=set(result)
            <= {'notices','totalNoticeCount','timedOut','iterationNextToken'},'invalid_result')
    require(result.get('timedOut',False) is False,'timeout')
    require(result.get('iterationNextToken') is None,'unexpected_cursor')
    size,items=result['totalNoticeCount'],result['notices']
    require(type(size) is int and 0<=size<2**63 and isinstance(items,list)
            and len(items)==min(size,1),'invalid_count')
    if not size:
        return None
    item=items[0]
    require(isinstance(item,dict) and set(FIELDS)<=set(item)<=set(FIELDS)|{'links'},'unexpected_fields')
    require('links' not in item or isinstance(item['links'],dict),'invalid_links')
    number=core.clean(item['publication-number'],13)
    require(re.fullmatch('[0-9]{1,8}-[0-9]{4}',number),'invalid_publication_id')
    serial,year=number.split('-')
    require((int(serial)==0)==synthetic,'synthetic_id_mismatch')
    date=eforms.publication_day(core.clean(item['publication-date'],16))
    require(date[:4]==year,'publication_year_mismatch')
    require(item['notice-type']=='cn-standard','unexpected_notice_type')
    codes=item['classification-cpv']
    # CPV divisions have two significant digits, even when the second is zero.
    target=scope['cpv']
    require(code(target),'invalid_cpv')
    prefix=target[:max(2,len(target.rstrip('0')))]
    valid=isinstance(codes,list) and 1<=len(codes)<=256 and all(code(v) for v in codes)
    matches=[v for v in codes if v.startswith(prefix)] if valid else []
    if not matches:
        error=core.Problem('classification_mismatch')
        error.diagnostic=dict(count=len(codes) if isinstance(codes,list) else None,
                              valid=bool(valid),same_division=bool(valid and any(
                                  v.startswith(prefix[:2]) for v in codes)))
        raise error
    matched=target if target in matches else matches[0]
    base='https://fixture.example.invalid' if synthetic else 'https://ted.europa.eu'
    # A reference, not a quote or contact. Build the permalink from the ID alone.
    return dict(platform='ted_sample' if synthetic else 'ted_search',
                source_id='ted-'+year+'-n'+str(int(serial)),
                text='classification-cpv '+matched+' / cpv-prefix '+prefix+' / notice-type cn-standard',
                context='TED / publication-date '+date[:10]+(' / synthetic' if synthetic else ''),
                url=base+'/en/notice/-/detail/'+number)


def result_for(report,scope,data,*,synthetic,emit):
    row=project(data,scope,synthetic=synthetic)
    report.update(status='empty' if row is None else 'projected',
                  candidates=int(row is not None),synthetic=synthetic,persisted=False)
    if emit:
        require(row is not None,'no_candidate')
        return row
    # Links and even the public identifier are opt-in. No response body in receipts.
    return report


def execute(scope,*,confirmed=None,actor=None,guard_dir=None,emit=False):
    validate(scope)
    plan=dict(endpoint=ENDPOINT,method='POST',body=body(scope))
    digest=core.digest(['rune-ted-search-v1',scope,plan])
    report=dict(status='preview',network=False,scope_digest=digest)
    if confirmed is None:
        require(not emit and actor is None and guard_dir is None,'confirmation_required')
        return dict(report,**plan)
    require(confirmed==digest,'scope_changed')
    with public_guard.reserve(guard_dir,actor,report,clock=clock):
        try:
            validate(scope)
            report['network']=True
            data=fetch(scope)
            report['status']='validation_failed'
            validate(scope)
            return result_for(report,scope,data,synthetic=False,emit=emit)
        except core.Problem as problem:
            if str(problem) in public_guard.STOP_END:
                report['status']=str(problem)
            raise


def demo(emit):
    scope=dict(cpv='63521000',country='DEU')
    notice={'publication-number':'000000-2030','notice-type':'cn-standard',
            'publication-date':'2030-01-01+01:00','classification-cpv':['63521000']}
    return result_for(dict(network=False,body=body(scope)),scope,
                      dict(totalNoticeCount=1,notices=[notice],timedOut=False),
                      synthetic=True,emit=emit)


def main():
    os.umask(0o077)
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode and os.name=='posix',
            'isolated_posix_python_required')
    parser=argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--demo',action='store_true',help='Use one fixed synthetic notice with no network')
    parser.add_argument('--emit-selection',action='store_true',help='Print only the checked candidate for operator review')
    parser.add_argument('--confirm-public-search',metavar='SCOPE_DIGEST',
                        help='Confirm one new, independently authorized search with no outstanding access restrictions')
    parser.add_argument('--guard-dir',type=Path,help='Same private absolute directory used by the EU title reader')
    parser.add_argument('--operator',help='Local operator code without personal information')
    args=parser.parse_args()
    if args.demo:
        require(args.confirm_public_search is None and args.guard_dir is None and args.operator is None,
                'fixture_only')
        report=demo(args.emit_selection)
    else:
        raw=sys.stdin.buffer.read(4097)
        require(len(raw)<=4096,'scope_too_large')
        scope=core.decode(raw.decode('utf-8'))
        report=execute(scope,confirmed=args.confirm_public_search,actor=args.operator,
                       guard_dir=args.guard_dir,emit=args.emit_selection)
    print(core.dumps(report))


if __name__=='__main__':
    try:
        main()
    except KeyboardInterrupt:
        sys.exit(130)
    except (ValueError,TypeError,KeyError,OSError,OverflowError) as error:
        result=dict(error=str(error) if isinstance(error,core.Problem) else 'host_error')
        if hasattr(error,'diagnostic'):
            result['diagnostic']=error.diagnostic
        print(core.dumps(result),file=sys.stderr)
        sys.exit(2)
