"""Apple WebKit probe tests. Compiled test mode accepts only a loopback test path."""
from http.server import BaseHTTPRequestHandler
import json
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
sys.path.insert(0,str(ROOT/'browser'))
sys.path.insert(0,str(ROOT/'app'))

import desk

TEXT = 'Synthetic freight quote'
URL = 'https://op.europa.eu/en/web/public-procurement/procurement-details/-/procurement/00000000-0000-0000-0000-000000000000'


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_GET(self):
        self.server.requests.append((self.command,self.path,self.headers.get('Cookie'),
                                     self.headers.get('Authorization')))
        mode = self.server.mode
        if self.path!='/title':
            self.send_error(404)
            return
        if mode=='redirect':
            self.send_response(302)
            self.send_header('Location','/outside')
            self.end_headers()
            return
        title = 'Unexpected text' if mode=='changed' else TEXT
        html = f"""<!doctype html><title>{title} - EU tenders - Publications Office of the EU</title>
          <script>document.title='bad';fetch('/js')</script><img src="/image">
          <link rel="stylesheet" href="/style"><iframe src="/frame"></iframe>
          <h1>{title}</h1>"""
        if mode=='challenge':
            html += '<input type=password>'
        raw = html.encode('utf-8')
        self.send_response({'rate':429,'missing':404,'denied':403,'down':503}.get(mode,200))
        self.send_header('Content-Type','text/plain' if mode=='plain' else 'text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(raw)))
        self.send_header('Set-Cookie','local=synthetic')
        self.end_headers()
        self.wfile.write(raw)


@unittest.skipUnless(sys.platform=='darwin','Apple WebKit requires macOS')
class WebKit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import eu_title as host
        if not host.COMPILER.is_file() or not host.SDK.is_dir() or not (host.COMPILER.parent/'clang').is_file():
            raise unittest.SkipTest('Native title check needs installed Apple Xcode')
        cls.session = host.engine(loopback=True)
        cls.program = cls.session.__enter__()
        cls.addClassCleanup(cls.session.__exit__,None,None,None)
        cls.http = desk.LoopbackServer(('127.0.0.1',0),Handler)
        cls.addClassCleanup(cls.http.server_close)
        thread = threading.Thread(target=cls.http.serve_forever,daemon=True)
        thread.start()
        cls.addClassCleanup(cls.http.shutdown)
        cls.url = f'http://127.0.0.1:{cls.http.server_port}/title'

    def read(self, mode):
        import eu_title as host
        self.http.requests = []
        self.http.mode = mode
        reply = host.visit(self.program,self.url,TEXT)
        self.assertEqual(self.http.requests,[('GET','/title',None,None)])
        return reply

    def test_one_document_no_scripts_images_frames_or_auth(self):
        import eu_title as host
        for _ in range(2):
            match = self.read('ok')
            self.assertEqual(match,dict(status='matched',text=TEXT))
            req = dict(url=URL.replace('0','1'),title=match['text'],permission_ref='fixture',
                       profile='logistics',valid_until='2030-01-01T13:00:00Z')
            report = host.review(req)
            self.assertEqual((report['status'],report['same_evidence'],report['records']),('verified',True,1))
            self.assertFalse(report['persisted'])

    def test_redirect_rate_limit_gate_and_mismatch_stop(self):
        for mode,expected in [('redirect',('redirect','access_denied','network_error')),
                              ('rate',('rate_limited',)),('challenge',('challenge',)),
                              ('changed',('scope_changed',)),('denied',('http_forbidden',)),
                              ('missing',('not_found',)),('down',('http_unavailable',)),
                              ('plain',('response_type',))]:
            with self.subTest(mode=mode):
                result=self.read(mode)
                self.assertIn(result['status'],expected)
                self.assertEqual(set(result),{'status'})


class TitleScope(unittest.TestCase):
    def setUp(self):
        import eu_title
        self.host = eu_title
        tmp = testenv.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        clock = patch.object(self.host,'clock',return_value=1893501000)
        self.clock = clock.start()
        self.addCleanup(clock.stop)
        self.req = dict(url=URL.replace('0','1'),title=TEXT,permission_ref='fixture',
                        profile='logistics',valid_until='2030-01-01T13:00:00Z')

    def test_no_default_network_or_scope_expansion(self):
        from core import Problem
        with patch.object(self.host,'engine',side_effect=AssertionError), \
                patch('socket.getaddrinfo',side_effect=AssertionError):
            result = self.host.run(self.req)
            self.assertEqual(result['status'],'preview')
            self.assertFalse(result['network'])
            self.assertNotIn(TEXT,json.dumps(result))
            self.assertFalse(list(self.folder.iterdir()))
            for change in [dict(url=URL),dict(url=self.req['url']+'?foo=1'),dict(url='https://127.0.0.1/'),
                           dict(url=self.req['url'].replace('op.europa.eu','op.europa.eu.invalid')),
                           dict(url=self.req['url'].replace('/en/','/login/')),dict(username='forbidden'),
                           dict(valid_until='2029-01-01T00:00:00Z'),dict(valid_until='2031-01-01T00:00:00Z'),
                           dict(title='sample@example.invalid'),dict(title='captcha'),dict(title='a'*201)]:
                with self.subTest(fields=list(change)),self.assertRaises(Problem):
                    self.host.run(dict(self.req,**change))

    def test_private_dns_and_unmatched_approval_stop_before_read(self):
        from core import Problem
        import socket
        with patch('socket.getaddrinfo',return_value=[
                (socket.AF_INET,socket.SOCK_STREAM,0,'',('127.0.0.1',443))]):
            with self.assertRaisesRegex(Problem,'no_public_address'):
                self.host.public_dns()
        with patch.object(self.host,'engine',side_effect=AssertionError):
            with self.assertRaisesRegex(Problem,'scope_changed'):
                self.host.run(self.req,confirmed='1'*64)

    def test_selection_crosses_real_stdio_with_no_echo_or_state(self):
        with patch('portable.child_env',wraps=testenv.child_env) as child:
            report = self.host.review(self.req)
        child.assert_called_once()
        self.assertEqual((report['status'],report['records'],report['score']),('verified',1,100))
        self.assertTrue(report['same_evidence'])
        self.assertFalse(report['model_turn'] or report['persisted'])
        self.assertNotIn(TEXT,json.dumps(report))
        self.assertNotIn(self.req['url'],json.dumps(report))
        filtered = self.host.review(dict(self.req,title='Synthetic unrelated title'))
        self.assertEqual((filtered['status'],filtered['records']),('filtered',0))
        self.assertNotIn('unrelated',json.dumps(filtered))

    def permit(self,request=None):
        request = request or self.req
        return self.host.run(request,confirmed=self.host.core.digest(request),actor='demo-a',guard_dir=self.folder)

    def test_host_cannot_substitute_another_title_or_reuse_expired_approval(self):
        from core import Problem
        with patch.object(self.host,'engine') as ctx,patch.object(self.host,'public_dns'), \
                patch.object(self.host,'visit',return_value=dict(status='matched',text='different')), \
                patch.object(self.host,'review',side_effect=AssertionError):
            with self.assertRaisesRegex(Problem,'scope_changed'):
                self.permit()
            ctx.assert_called_once()
            self.clock.return_value += 86401
            future = dict(self.req,valid_until='2030-01-02T13:00:00Z')
            with patch.object(self.host,'clock',side_effect=[1893587400]*3+[1893590000]*2):
                with self.assertRaisesRegex(Problem,'expired_or_too_long'):
                    self.permit(future)
        self.assertEqual([r['status'] for r in self.history()],['started','host_error']*2)

    def history(self):
        rows = (self.folder/'eu-title.jsonl').read_text('ascii')
        for value in (TEXT,self.req['url'],self.req['permission_ref']):
            self.assertNotIn(value,rows)
        records = list(map(json.loads,rows.splitlines()))
        self.assertTrue(all(set(r)=={'operator','at','scope','status'} and r['operator']=='demo-a' for r in records))
        return records

    def test_operator_replay_success_interval_and_stop_cooldown(self):
        from core import Problem
        with patch.object(self.host,'engine') as engine,patch.object(self.host,'public_dns'), \
                patch.object(self.host,'visit',return_value=dict(status='matched',text=TEXT)) as grant:
            with self.assertRaisesRegex(Problem,'guard_and_operator_required'):
                self.host.run(self.req,confirmed=self.host.core.digest(self.req))
            engine.assert_not_called()
            self.assertFalse(list(self.folder.iterdir()))
            self.assertEqual(self.permit()['status'],'verified')
            with self.assertRaisesRegex(Problem,'already_attempted'):
                self.permit()
            self.clock.return_value+=59
            other = dict(self.req,permission_ref='another')
            with self.assertRaisesRegex(Problem,'cooldown'):
                self.permit(other)
            self.clock.return_value+=1
            grant.return_value=dict(status='http_forbidden')
            self.assertEqual(self.permit(other)['status'],'http_forbidden')
            self.clock.return_value+=600
            with self.assertRaisesRegex(Problem,'cooldown'):
                self.permit(dict(self.req,permission_ref='not-a-retry'))
            self.assertEqual(grant.call_count,2)
            self.assertEqual([r['status'] for r in self.history()],
                             ['started','verified','started','http_forbidden'])

    def test_incomplete_locked_or_unsafe_guard_stops_before_dns(self):
        from core import Problem
        file = self.folder/'eu-title.jsonl'
        log = dict(status='started',operator='demo-a',scope='0'*64,at=1)
        with patch.object(self.host,'engine',side_effect=AssertionError), \
                patch.object(self.host,'public_dns',side_effect=AssertionError):
            with self.host.reserve(self.folder,'demo-a',dict(status='started',scope_digest='a'*64)):
                with self.assertRaisesRegex(Problem,'busy'):
                    self.permit()
            for content,reason in [(json.dumps(log)+'\n','interrupted_read'),('bad','invalid_guard')]:
                file.write_text(content,'ascii')
                with self.assertRaisesRegex(Problem,reason):
                    self.permit()
            testenv.share(file)
            with self.assertRaisesRegex(Problem,'unsafe_guard'):
                self.permit()
            other = self.folder/'sub'
            testenv.mkdir(other)
            (other/'eu-title.jsonl').symlink_to(file)
            with self.assertRaises(Problem if testenv.WINDOWS else OSError):
                self.host.run(self.req,confirmed=self.host.core.digest(self.req),actor='demo-a',guard_dir=other)
            self.assertEqual(file.read_text('ascii'),'bad')


if __name__=='__main__':
    unittest.main()
