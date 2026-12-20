"""No public traffic. Exercise the actual HTTP wire format with a loopback responder."""
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import socket
import subprocess
import sys
from threading import Thread
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
sys.path[:0] = [str(ROOT/'browser'),str(ROOT/'app')]
import desk
import ted_search as ted
import core
import selection

SCOPE = dict(cpv='63521000',country='DEU',permission_ref='permission-a',valid_until='2030-01-01T13:00:00Z')
ITEM = {'publication-number':'000000-2030', 'notice-type':'cn-standard',
        'classification-cpv':['63521000'], 'publication-date':'2030-01-01+01:00',
        'links':{'html':{'eng':'https://example.invalid/do-not-follow'}}}
DATA = dict(totalNoticeCount=4,timedOut=False,notices=[ITEM])
CLI = [sys.executable,'-I','-S','-B',str(ROOT/'browser/ted_search.py')]


class Page(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_POST(self):
        body = self.rfile.read(int(self.headers['Content-Length']))
        self.server.seen.append((self.path,self.headers,json.loads(body)))
        status,extra,data = self.server.reply
        self.send_response(status)
        for k,v in extra:
            self.send_header(k,v)
        self.end_headers()
        self.wfile.write(data)


@contextmanager
def response(status=200,*,extra=None,raw=None,mime='application/json',length=True):
    data = json.dumps(DATA).encode() if raw is None else raw
    headers = [('Content-Type',mime),*(extra or [])]
    if length:
        headers.append(('Content-Length',str(len(data))))
    with desk.LoopbackServer(('127.0.0.1',0),Page) as server:
        server.reply = status,headers,data
        server.seen = []
        server.timeout = 4
        worker = Thread(target=server.handle_request,daemon=True)
        worker.start()
        with socket.create_connection(server.server_address,timeout=4) as sock:
            yield sock,server.seen
        worker.join(5)
        if worker.is_alive():
            raise RuntimeError('server_did_not_stop')


class Search(unittest.TestCase):
    def setUp(self):
        clock = patch.object(ted,'clock',return_value=1893501000)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        tmp = testenv.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_preview_is_offline_and_narrow(self):
        with patch('socket.getaddrinfo',side_effect=AssertionError), \
                patch.object(ted,'fetch',side_effect=AssertionError):
            plan=ted.execute(SCOPE)
            self.assertFalse(plan['network'])
            self.assertFalse(list(self.root.iterdir()))
            self.assertEqual(plan['status'],'preview')
            self.assertEqual(plan['method'],'POST')
            self.assertEqual(plan['endpoint'],'https://api.ted.europa.eu/v3/notices/search')
            body=plan['body']
            self.assertEqual(body,dict(page=1,limit=1,paginationMode='PAGE_NUMBER',
                         query='notice-type = cn-standard AND classification-cpv = 63521000 AND place-of-performance = DEU',
                         fields=['publication-number','publication-date','notice-type','classification-cpv'],
                         scope='ACTIVE',onlyLatestVersions=True,checkQuerySyntax=False))
            alt=ted.execute(dict(SCOPE,cpv='79340000',country='BEL'))
            self.assertNotEqual(alt['scope_digest'],plan['scope_digest'])
            self.assertIn('79340000',alt['body']['query'])
            for change in [dict(country='DE'),dict(country='XXX'),dict(country='DEU OR FRA'),
                           dict(cpv='6352*'),dict(cpv=63521000),dict(cpv='０'*8),dict(cpv='00000000'),
                           dict(url='https://example.invalid'),dict(authorization='no'),dict(fields=[]),
                           dict(permission_ref=''),dict(permission_ref='fixture'),dict(page=2),dict(query=''),
                           dict(valid_until='2030-01-01T12:30:01Z'),dict(valid_until='2030-01-02T12:30:00Z')]:
                with self.subTest(change=change),self.assertRaises(core.Problem):
                    ted.execute(dict(SCOPE,**change))
            with self.assertRaisesRegex(core.Problem,'scope_changed'):
                ted.execute(dict(SCOPE,country='BEL'),confirmed=plan['scope_digest'],actor='demo',guard_dir=self.root)
            with self.assertRaisesRegex(core.Problem,'guard_and_operator_required'):
                ted.execute(SCOPE,confirmed=plan['scope_digest'])
            self.assertFalse(list(self.root.iterdir()))

    def test_wire_sends_only_the_fixed_public_request(self):
        with response() as (sock,seen):
            data=ted.exchange(sock,SCOPE)
            self.assertEqual(data,DATA)
        self.assertEqual(len(seen),1)
        path,headers,body=seen[0]
        self.assertEqual(path,'/v3/notices/search')
        self.assertEqual(headers['Host'],'api.ted.europa.eu')
        self.assertEqual(body,ted.execute(SCOPE)['body'])
        self.assertEqual({k.lower() for k in headers},
                         {'content-type','accept','accept-encoding','host','content-length','connection','user-agent'})
        self.assertNotIn('permission-a',json.dumps(body))
        self.assertNotIn('Authorization',headers)
        self.assertNotIn('Cookie',headers)

    def test_refusal_malformed_and_oversize(self):
        for args,reason in [
            (dict(status=301,extra=[('Location','https://example.invalid/blocked')]),'redirect'),
            (dict(status=401),'http_unauthorized'),(dict(status=403),'http_forbidden'),
            (dict(status=429),'rate_limited'),(dict(status=500),'http_unavailable'),
            (dict(status=400),'http_error'),(dict(mime='text/html'),'response_type'),
            (dict(extra=[('Content-Encoding','gzip')]),'encoding_denied'),
            (dict(extra=[('Transfer-Encoding','chunked')]),'invalid_framing'),
            (dict(extra=[('Content-Length','3')]),'invalid_framing'),
            (dict(length=False),'invalid_framing'),(dict(raw=b'x'*(ted.CAP+1)),'too_large'),
            (dict(raw=b'{"x":0,"x":1}'),'invalid_json'),
            (dict(raw=b'{"bad":"\xff"}'),'invalid_json')]:
            with self.subTest(reason=reason):
                with response(**args) as (sock,seen):
                    with self.assertRaisesRegex(core.Problem,reason):
                        ted.exchange(sock,SCOPE)
                    self.assertEqual(len(seen),1)

    def test_projection_unique_review_and_approved_export(self):
        import exports
        row = ted.project(DATA,SCOPE,synthetic=True)
        self.assertEqual(set(row),{'platform','source_id','context','text','url'})
        self.assertTrue(row['url'].startswith('https://fixture.example.invalid/'))
        self.assertNotIn('do-not-follow',json.dumps(row))
        self.assertNotIn('DEU',json.dumps(row))
        self.assertIsNone(ted.project(dict(totalNoticeCount=0,notices=[]),SCOPE,synthetic=True))
        profiles = core.decode((ROOT/'examples/tenders.json').read_text('utf-8'))
        db=core.database(':memory:')
        self.addCleanup(db.close)
        core.create(db,'demo',core.task_config(profiles,'tenders'))
        self.assertEqual(selection.receive(db,'demo',row,'synthetic')['added'],1)
        self.assertEqual(selection.receive(db,'demo',row,'synthetic')['duplicates'],1)
        item=core.get(db,'demo',1)
        self.assertEqual((item['score'],item['status'],item['reasons']['intent']),(50,'pending',[]))
        self.assertEqual(item['evidence'],row)
        self.assertEqual(exports.approved(db,'demo',{})['total'],0)
        core.review(db,'demo',[1],'approved')
        self.assertEqual(exports.approved(db,'demo',{})['total'],1)

    def test_unexpected_personal_or_inconsistent_fields_stop(self):
        for change in [dict(extra='foreign'),{'notice-title':{'eng':'no'}},
                       {'notice-type':'can-standard'},{'classification-cpv':['79340000']},
                       {'classification-cpv':['63521000','noncode']},{'publication-date':'2030-02-31'},
                       {'publication-number':'000000-2029'},{'publication-number':'invalid'},
                       {'publication-number':'123-2030'}]:
            with self.subTest(change=change),self.assertRaises(core.Problem):
                ted.project(dict(DATA,notices=[dict(ITEM,**change)]),SCOPE,synthetic=True)
        for change in [dict(timedOut=True),dict(totalNoticeCount=0),dict(totalNoticeCount=True),
                       dict(iterationNextToken='forbidden'),dict(notices=[]),dict(notices=[ITEM,ITEM]),
                       dict(notices='unknown'),dict(unknown='x')]:
            with self.subTest(fields=list(change)),self.assertRaises(core.Problem):
                ted.project(dict(DATA,**change),SCOPE,synthetic=True)
        with self.assertRaisesRegex(core.Problem,'synthetic_id_mismatch'):
            ted.project(DATA,SCOPE,synthetic=False)

    def test_cpv_tree_and_local_diagnostic(self):
        scope=dict(SCOPE,cpv='79340000')
        def sample(*codes):
            return dict(DATA,notices=[dict(ITEM,**{'classification-cpv':list(codes)})])
        row=ted.project(sample('79100000','79341000'),scope,synthetic=True)
        self.assertIn('79341000',row['text'])
        self.assertNotIn('79340000',row['text'])
        profiles=core.decode((ROOT/'examples/tenders.json').read_text('utf-8'))
        db=core.database(':memory:')
        self.addCleanup(db.close)
        core.create(db,'demo',core.task_config(profiles,'tenders'))
        self.assertEqual(selection.receive(db,'demo',row,'synthetic')['added'],1)
        with self.assertRaises(core.Problem):
            ted.project(sample('31000000'),dict(scope,cpv='30000000'),synthetic=True)
        bad=sample('79300000','79350000')
        bad['notices'][0]['publication-number']='1-2030'
        with patch.object(ted,'fetch',return_value=bad),self.assertRaises(core.Problem) as error:
            ted.execute(scope,confirmed=ted.execute(scope)['scope_digest'],actor='demo',guard_dir=self.root)
        self.assertEqual(error.exception.diagnostic,dict(count=2,valid=True,same_division=True))
        journal=(self.root/'eu-title.jsonl').read_text('utf-8')
        self.assertIn('validation_failed',journal)
        self.assertNotIn('79350000',journal)
        with self.assertRaisesRegex(core.Problem,'cooldown'):
            ted.execute(SCOPE,confirmed=ted.execute(SCOPE)['scope_digest'],actor='demo',guard_dir=self.root)

    def test_confirmation_expiry_audit_and_shared_cooldown(self):
        import eu_title
        plan=ted.execute(SCOPE)
        opts=dict(confirmed=plan['scope_digest'],guard_dir=self.root,actor='demo')
        with patch.object(ted,'fetch',side_effect=core.Problem('http_forbidden')) as fetch:
            with self.assertRaisesRegex(core.Problem,'http_forbidden'):
                ted.execute(SCOPE,**opts)
            with self.assertRaisesRegex(core.Problem,'already_attempted'):
                ted.execute(SCOPE,**opts)
            self.assertEqual(fetch.call_count,1)
            journal=(self.root/'eu-title.jsonl').read_text('ascii')
            self.assertNotIn(SCOPE['cpv'],journal)
            self.assertNotIn(SCOPE['permission_ref'],journal)
            self.assertEqual([json.loads(l)['status'] for l in journal.splitlines()],['started','http_forbidden'])
            with patch.object(eu_title,'clock',return_value=self.clock.return_value+120):
                with self.assertRaisesRegex(core.Problem,'cooldown'):
                    with eu_title.reserve(self.root,'demo',dict(scope_digest='0'*64,status='preview')):
                        self.fail('same guard must refuse')
            self.clock.return_value+=3600
            with self.assertRaisesRegex(core.Problem,'expired_or_too_long'):
                ted.execute(SCOPE,**opts)

    def test_approved_query_checks_receipt_and_ignores_links(self):
        sample=dict(DATA,notices=[dict(ITEM,**{'publication-number':'123456-2030'})])
        with patch.object(ted,'fetch',return_value=sample) as read, \
                patch('socket.getaddrinfo',side_effect=AssertionError):
            plan=ted.execute(SCOPE)
            result=ted.execute(SCOPE,confirmed=plan['scope_digest'],actor='demo',guard_dir=self.root)
            self.assertEqual(read.call_count,1)
            self.assertTrue(result['network'])
            self.assertEqual(result['status'],'projected')
            self.assertNotIn('123456',json.dumps(result))
            self.assertNotIn('do-not-follow',json.dumps(result))
            self.assertFalse(result['persisted'])
            self.assertNotIn('123456',(self.root/'eu-title.jsonl').read_text('ascii'))
        row=ted.project(sample,SCOPE,synthetic=False)
        self.assertEqual(row['url'],'https://ted.europa.eu/en/notice/-/detail/123456-2030')
        self.assertEqual(row['source_id'],'ted-2030-n123456')
        self.assertEqual(selection.excerpt(row['source_id'],80),row['source_id'])
        with patch.dict('os.environ',{},clear=True), \
                patch('socket.getaddrinfo',return_value=[(socket.AF_INET,1,0,'',('192.168.1.2',443))]), \
                patch('socket.socket',side_effect=AssertionError):
            if testenv.WINDOWS:
                from contextlib import nullcontext
                with patch.object(ted.read_https,'deadline',return_value=nullcontext()), self.assertRaisesRegex(core.Problem,'non_public_address'):
                    ted.fetch(SCOPE)
            else:
                with self.assertRaisesRegex(core.Problem,'non_public_address'):
                    ted.fetch(SCOPE)

    def test_endpoint_tls_timeout_and_expired_grant_are_not_overridable(self):
        from unittest.mock import MagicMock
        import ssl
        if testenv.WINDOWS:
            from contextlib import nullcontext
            with patch.dict('os.environ',{},clear=True), self.assertRaisesRegex(core.Problem,'live_read_requires_posix_timeout'):
                ted.fetch(SCOPE)
            timer = patch.object(ted.read_https,'deadline',return_value=nullcontext())
            timer.start()
            self.addCleanup(timer.stop)
        context=MagicMock()
        tls=context.wrap_socket.return_value.__enter__.return_value
        addr='93.184.216.34'
        tls.getpeername.return_value=(addr,443)
        with patch.dict('os.environ',{},clear=True), \
                patch.object(ted.read_https.feeds,'public_address',return_value=addr) as dns, \
                patch.object(ssl,'SSLContext',return_value=context) as tls_client, \
                patch('socket.socket') as sockets,patch.object(ted,'exchange',return_value=DATA) as send:
            tcp=sockets.return_value.__enter__.return_value
            self.assertEqual(ted.fetch(SCOPE),DATA)
            dns.assert_called_once_with('api.ted.europa.eu')
            tcp.connect.assert_called_once_with((addr,443))
            tls_client.assert_called_once_with(ssl.PROTOCOL_TLS_CLIENT)
            context.wrap_socket.assert_called_once_with(tcp,server_hostname='api.ted.europa.eu')
            send.assert_called_once_with(tls,SCOPE)
            tls.getpeername.return_value=('127.0.0.1',443)
            with self.assertRaisesRegex(core.Problem,'peer_mismatch'):
                ted.fetch(SCOPE)
            context.wrap_socket.side_effect=ssl.SSLCertVerificationError()
            with self.assertRaisesRegex(core.Problem,'tls_error'):
                ted.fetch(SCOPE)
            tcp.connect.side_effect=socket.timeout()
            with self.assertRaisesRegex(core.Problem,'timeout'):
                ted.fetch(SCOPE)
            with patch.dict('os.environ',{'HTTPS_PROXY':'https://example.invalid'}):
                with self.assertRaisesRegex(core.Problem,'network_policy_required'):
                    ted.fetch(SCOPE)
            self.assertEqual(send.call_count,1)
        if not testenv.WINDOWS:
            import signal
            self.assertFalse(any(signal.getitimer(signal.ITIMER_REAL)))

    def test_complete_demo_from_cli_to_review_export_and_audit(self):
        candidate=subprocess.check_output(CLI+['--demo','--emit-selection'],timeout=8,cwd=self.root)
        state=self.root/'local'
        def run(*argv,data=b''):
            cmd=[sys.executable,'-I','-S','-B',str(ROOT/'run.py'),'--operator','demo-a','--state',str(state)]
            return json.loads(subprocess.check_output([*cmd,*argv],input=data,cwd=self.root,timeout=8))
        run('create','rfq','tenders','--profiles',str(ROOT/'examples/tenders.json'))
        args=('import','rfq','-','--format','json','--basis','synthetic')
        self.assertEqual(run(*args,data=candidate)['added'],1)
        self.assertEqual(run(*args,data=candidate)['duplicates'],1)
        self.assertEqual(run('show','rfq','1')['score'],50)
        self.assertEqual(run('export','rfq')['total'],0)
        run('review','rfq','approved','1','--expected','pending')
        self.assertEqual(run('export','rfq')['total'],1)
        audit=run('audit','rfq')
        self.assertIn('demo-a',json.dumps(audit))
        self.assertNotIn('63521000',json.dumps(audit))
        self.assertEqual(run('sources')['connected'],[])
        self.assertFalse(run('sources')['optional_public_readers']['ted_search']['live_verified'])

    def test_demo_cannot_be_live_and_no_state_is_created(self):
        def run(*args,stdin=''):
            return subprocess.run(CLI+list(args),input=stdin,text=True,encoding='utf-8',capture_output=True,
                                  cwd=self.root,env=testenv.child_env(self.root),timeout=10)
        demo=run('--demo')
        self.assertEqual(demo.returncode,0,demo.stderr)
        self.assertEqual(json.loads(demo.stdout)['network'],False)
        selection_result=run('--demo','--emit-selection')
        self.assertEqual(json.loads(selection_result.stdout),ted.project(DATA,SCOPE,synthetic=True))
        for args in [['--demo','--confirm-public-search','0'*64],['--demo','--operator','demo'],
                     ['--emit-selection'],['--confirm-public-search',''],[]]:
            p=run(*args,stdin='{' if not args else '{"extra":"untrusted-input"}')
            self.assertEqual(p.returncode,2)
            self.assertFalse(p.stdout)
            self.assertNotIn('untrusted',p.stderr)
        self.assertFalse(list(self.root.iterdir()))


if __name__=='__main__':
    unittest.main()
