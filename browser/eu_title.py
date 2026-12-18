"""Optional, one-shot macOS public procurement title check. No imports from run.py."""
from contextlib import contextmanager
from datetime import datetime
import argparse
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
import core
import selection
import ledger
from storage import private_directory

DEVELOPER = Path('/Applications/Xcode.app/Contents/Developer')
COMPILER = DEVELOPER / 'Toolchains/XcodeDefault.xctoolchain/usr/bin/swift-frontend'
SDK = DEVELOPER / 'Platforms/MacOSX.platform/Developer/SDKs/MacOSX.sdk'


@contextmanager
def engine(*,loopback=False):
    """Build only this checkout’s Swift source inside a private temporary directory."""
    core.require(sys.platform=='darwin' and COMPILER.is_file() and SDK.is_dir(),'webkit_unavailable')
    source = ROOT/'browser'/'one_title.swift'
    core.require(source.resolve()==source and source.is_file(),'missing_source')
    with tempfile.TemporaryDirectory(dir=ROOT,prefix='.review.') as tmp:
        work = Path(tmp)
        env = dict(HOME=tmp,TMPDIR=tmp,PATH='/usr/bin:/bin',LANG='en_US.UTF-8',
                   DEVELOPER_DIR=str(DEVELOPER),CLANG_MODULE_CACHE_PATH=str(work/'cache'))
        flags = ['-D','RUNE_LOOPBACK_TEST'] if loopback else []
        clang = COMPILER.parent/'clang'
        for tool in (COMPILER,clang):
            check = subprocess.run(['/usr/bin/codesign','--verify','--strict','-R=anchor apple',str(tool)],
                                   cwd=work,env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=15)
            core.require(check.returncode==0,'untrusted_compiler')
        obj,exe = work/'title.o', work/'title-host'
        cmds = [
            [str(COMPILER),'-frontend','-c','-swift-version','5','-sdk',str(SDK),
             '-module-cache-path',str(work/'cache'),*flags,str(source),'-o',str(obj)],
            [str(clang),'-isysroot',str(SDK),str(obj),'-L'+str(SDK/'usr/lib/swift'),
             '-framework','AppKit','-framework','WebKit','-framework','Foundation',
             '-lswiftCore','-o',str(exe)]]
        for cmd in cmds:
            result = subprocess.run(cmd,cwd=work,env=env,stdin=subprocess.DEVNULL,
                                    capture_output=True,timeout=90)
            if result.returncode:
                if loopback:
                    print(result.stderr.decode('utf-8','replace')[:1000],file=sys.stderr)
                raise core.Problem('webkit_build_failed')
        yield [str(exe)],env,work,loopback


def visit(program,url,title):
    cmd,env,work,loopback = program
    payload = core.dumps(dict(url=url,title=title)).encode()
    p = subprocess.run(cmd,cwd=work,env=env,input=payload,capture_output=True,timeout=28)
    if p.returncode and loopback:
        print(p.returncode,p.stderr.decode('utf-8','replace')[:540],file=sys.stderr)
    core.require(p.returncode==0 and 0<len(p.stdout)<2048,'webkit_failed')
    answer = core.decode(p.stdout.decode('utf-8'))
    core.require(isinstance(answer,dict),'webkit_failed')
    if answer==dict(status='matched',text=title):
        return answer
    core.require(set(answer)=={'status'} and isinstance(answer['status'],str) and
                 answer['status'] in STOP_END,'invalid_receipt')
    return answer


PATH = re.compile(r'https://op\.europa\.eu/en/web/public-procurement/procurement-details/-/procurement/'
                  r'([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})')


def clock():
    return time.time()


def public_dns():
    # Additional fail-closed preflight. WebKit handles its own TLS and DNS.
    ips = socket.getaddrinfo('op.europa.eu',443,type=socket.SOCK_STREAM)
    core.require(ips,'no_public_address')
    for *_,peer in ips:
        address=ipaddress.ip_address(peer[0])
        core.require(address.is_global and not address.is_multicast and not address.is_reserved
                     and not getattr(address,'ipv4_mapped',None),'no_public_address')


def validate(request):
    core.require(isinstance(request,dict) and set(request)==
                 {'url','title','profile','permission_ref','valid_until'},'invalid_scope')
    match = PATH.fullmatch(core.clean(request['url'],200))
    core.require(match and match[1].replace('-','').strip('0'),'invalid_scope')
    title = selection.excerpt(request['title'],200)
    core.require(title==title.strip() and not selection.barrier(title)
                 and not re.search(r'[\r\n\t<>]',title),'invalid_title')
    core.tag(request['permission_ref'])
    core.require(request['profile'] in ('logistics','geo'),'invalid_profile')
    return datetime.fromisoformat(core.instant(request['valid_until'])).timestamp()


def selected(req):
    # The official permanent URL already supplies an unambiguous source.
    return dict(platform='eu_tenders',text=req['title'],url=req['url'],language='en')


def review(req):
    """Use an isolated RUNE stdio process. The preview never uses a disk database."""
    validate(req)
    entry = selected(req)
    requests = [
        dict(jsonrpc='2.0',method='initialize',id=1,params=dict(protocolVersion='2025-11-25',
             capabilities={},clientInfo=dict(name='title-review',version='1'))),
        dict(jsonrpc='2.0',method='notifications/initialized'),
        dict(jsonrpc='2.0',method='tools/list',id=2,params={})]
    for i,(name,args) in enumerate([('add_selection',entry),('task_info',{}),('list_items',{}),
                                    ('item',dict(id=1))],3):
        requests.append(dict(jsonrpc='2.0',id=i,method='tools/call',params=dict(name=name,arguments=args)))
    cmd = [sys.executable,'-I','-S','-B',str(ROOT/'run.py'),'--operator','eu-reader',
           'mcp','eu-review','--ephemeral',req['profile'],'--selection-basis','eu/'+req['permission_ref']]
    with tempfile.TemporaryDirectory(dir=ROOT,prefix='.review.') as tmp:
        process = subprocess.run(cmd,cwd=tmp,env=dict(HOME=tmp,TMPDIR=tmp,PATH='/usr/bin:/bin',LANG='en_US.UTF-8'),
                     input=''.join(core.dumps(v)+'\n' for v in requests).encode(),capture_output=True,timeout=12)
        core.require(process.returncode==0 and not process.stderr and len(process.stdout)<=262144
                     and not list(Path(tmp).iterdir()),'stdio_failed')
    packets = [core.decode(line.decode()) for line in process.stdout.splitlines()]
    core.require(len(packets)==6 and all(p.get('id')==i and p.get('jsonrpc')=='2.0' and 'result' in p
                 for i,p in enumerate(packets,1)),'stdio_protocol')
    hello,tools,added,info,page,item = [p['result'] for p in packets]
    core.require(hello.get('protocolVersion')=='2025-11-25' and
                 sorted(t['name'] for t in tools['tools'])==
                 ['add_selection','item','list_items','sources','task_info'],'unexpected_permissions')

    def content(result):
        core.require(result['isError'] is False and len(result['content'])==1
                     and result['content'][0]['type']=='text','stdio_tool_error')
        return core.decode(result['content'][0]['text'])

    admission = content(added)
    count = content(info)['total']
    core.require(count==content(page)['total']==admission['added'],'count_mismatch')
    report = dict(status='filtered',records=count,model_turn=False,persisted=False,protocol='2025-11-25',
                  filtered=admission['filtered'])
    if not count:
        core.require(item.get('isError') is True,'unexpected_item')
        return report
    evidence = content(item)
    core.require(evidence['evidence']==entry and evidence['status']=='pending','evidence_mismatch')
    return dict(report,status='verified',same_evidence=True,score=evidence['score'])


SAFE_END = {'verified','filtered'}
STOP_END = {'scope_changed','challenge','access_denied','redirect','rate_limited','timeout',
            'login_required','host_error','network_error','response_type','too_large','http_error',
            'tls_error','not_found','http_forbidden','http_unauthorized','http_unavailable'}


def prior(log, digest, now):
    """Fail closed on an interrupted or damaged ledger. Do not rotate automatically."""
    newest = None
    raw = log.read(2_000_001)
    core.require(len(raw) < 1_999_000,'guard_full')
    for index,line in enumerate(raw.splitlines(keepends=True)):
        core.require(line.endswith(b'\n') and len(line)<=512,'invalid_guard')
        row = core.decode(line.decode('ascii'))
        core.require(isinstance(row,dict) and set(row)=={'operator','at','scope','status'}
                     and type(row['at']) is int and 0<=row['at']<=now and
                     isinstance(row['scope'],str) and re.fullmatch('[0-9a-f]{64}',row['scope'])
                     and isinstance(row['status'],str) and ledger.operator(row['operator']),'invalid_guard')
        core.require(not newest or row['at']>=newest['at'],'invalid_guard')
        if index%2==0:
            core.require(row['status']=='started','invalid_guard')
        else:
            core.require(row['status'] in SAFE_END|STOP_END and row['scope']==newest['scope']
                         and row['operator']==newest['operator'],'invalid_guard')
        newest = row
        core.require(row['scope']!=digest,'already_attempted')
    if newest:
        core.require(newest['status']!='started','interrupted_read')
        interval = 60 if newest['status'] in SAFE_END else 86400
        core.require(now-newest['at']>=interval,'cooldown')


@contextmanager
def reserve(folder, actor, report):
    """Single operator-owned journal. A reservation is durable before DNS or navigation."""
    import fcntl
    import stat
    core.require(folder and ledger.operator(actor),'guard_and_operator_required')
    folder = Path(folder)
    core.require(folder.is_absolute() and folder.resolve(strict=True)==folder,'unsafe_guard')
    private_directory(folder)
    directory = os.open(folder,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fd = os.open('eu-title.jsonl',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_APPEND|os.O_NONBLOCK,
                     0o600,dir_fd=directory)
    finally:
        os.close(directory)
    with os.fdopen(fd,'a+b') as log:
        info = os.fstat(fd)
        core.require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==os.getuid()
                     and not info.st_mode & 0o077,'unsafe_guard')
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise core.Problem('busy') from None
        log.seek(0)
        scope = report['scope_digest']
        prior(log,scope,int(clock()))

        def record(status):
            row = dict(operator=actor,scope=scope,at=int(clock()),status=status)
            log.write((core.dumps(row)+'\n').encode('ascii'))
            log.flush()
            os.fsync(fd)

        record('started')
        try:
            yield
        finally:
            outcome = report['status']
            record(outcome if outcome in SAFE_END|STOP_END else 'host_error')


def run(request,*,confirmed=None,guard_dir=None,actor=None):
    deadline = validate(request)

    def check_time():
        core.require(30<=deadline-clock()<=3600,'expired_or_too_long')

    check_time()
    report = dict(scope_digest=core.digest(request),network=False,status='preview')
    if confirmed is None:
        return report
    core.require(confirmed==report['scope_digest'],'scope_changed')
    with reserve(guard_dir,actor,report):
        with engine() as program:
            check_time()
            public_dns()
            check_time()
            result = visit(program,request['url'],request['title'])
            report.update(network=True,status=result['status'])
            if result['status']!='matched':
                return report
            core.require(result.get('text')==request['title'],'scope_changed')
            check_time()
        report.update(review(request))
    return report


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__,allow_abbrev=False)
    parser.add_argument('--confirm-public-read',metavar='SCOPE_DIGEST',
                        help='Confirm a current licence, a non-personal title and one anonymous read')
    parser.add_argument('--guard-dir',type=Path,help='Private absolute directory for the local rate and audit journal')
    parser.add_argument('--operator',help='Non-identifying local operator tag for the journal')
    parser.add_argument('--emit-selection',action='store_true',
                        help='Return the matched selection instead of a redacted receipt')
    args = parser.parse_args()
    core.require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
                 'use_python_isolation_flags')
    raw = sys.stdin.buffer.read(4097)
    core.require(len(raw)<=4096,'scope_too_large')
    request = core.decode(raw.decode('utf-8'))
    core.require(not args.emit_selection or args.confirm_public_read,'confirmation_required')
    if args.confirm_public_read:
        validate(request)
        core.require(request['permission_ref']!='fixture' and
                     not request['url'].endswith('/11111111-1111-1111-1111-111111111111'),'fixture_only')
    result = run(request,confirmed=args.confirm_public_read,guard_dir=args.guard_dir,actor=args.operator)
    ok = result['status'] in ('verified','preview','filtered')
    if args.emit_selection and result['status'] in SAFE_END:
        result = selected(request)
    print(core.dumps(result),file=sys.stdout if ok else sys.stderr)
    return 0 if ok else 2


if __name__=='__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        sys.exit(130)
    except (ValueError,TypeError,KeyError,OSError,subprocess.SubprocessError) as error:
        print(core.dumps(dict(error=str(error) if isinstance(error,core.Problem) else 'host_error')),file=sys.stderr)
        sys.exit(2)
