"""Synthetic operator sessions. Loopback only, never touch any actual credentials."""
from contextlib import redirect_stderr, redirect_stdout
from http.server import BaseHTTPRequestHandler
import io
import json
from pathlib import Path
import secrets
import socket
import subprocess
import sys
import tempfile
from threading import Thread
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'browser'),str(ROOT/'app')]
import connect
import core
import credentials
import desk
import exports
import intake
import labels
import ledger
import lifecycle
import owned_comments as ig
import platform_read
import storage
import views

TIME='2030-01-01T00:00:00+0000'
ME=dict(user_id='101',id='201')
MEDIA=dict(id='301',owner=dict(id='201'),timestamp=TIME,media_type='IMAGE')
COMMENT=dict(id='401',timestamp=TIME,text='Need a freight quote')
EMPTY=dict(data=[])
PUBLIC=dict(items=[dict(status=dict(privacyStatus='public'))])


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_GET(self):
        server=self.server
        url=urlsplit(self.path)
        field='Authorization' if server.platform=='instagram' else 'X-Goog-Api-Key'
        prefix='Bearer ' if server.platform=='instagram' else ''
        server.calls.append((self.command,url.path,parse_qs(url.query),
                             self.headers[field]==prefix+server.secret,
                             server.secret in self.path,self.headers['Host']))
        status,body=server.responses.pop(0)
        raw=json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type','application/json; charset=UTF-8')
        self.send_header('Content-Length',str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


class Live(unittest.TestCase):
    def setUp(self):
        self.secret=secrets.token_urlsafe(36)
        temp=tempfile.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(temp.cleanup)
        self.root=Path(temp.name)
        self.server=desk.Local(('127.0.0.1',0),Handler)
        self.addCleanup(self.server.server_close)
        self.server.timeout=3
        self.server.platform='instagram'
        self.server.secret=self.secret
        self.server.responses=[]
        self.server.calls=[]
        self.mock(connect,'GUARD',new=self.root/'journal')
        self.mock(connect,'ROOT',new=self.root)
        self.mock(credentials,'terminal',return_value=None)
        self.mock(credentials.getpass,'getpass',return_value=self.secret)
        self.mock(platform_read.read_https,'fetch',side_effect=self.loopback)

    def mock(self,obj,name,**kwargs):
        p=patch.object(obj,name,**kwargs)
        self.addCleanup(p.stop)
        return p.start()

    def loopback(self,host,send,*,until):
        self.assertEqual(host,platform_read.HOSTS[self.server.platform])
        self.assertTrue(self.server.responses)
        worker=Thread(target=self.server.handle_request,daemon=True)
        worker.start()
        try:
            with socket.create_connection(self.server.server_address,timeout=3) as sock:
                return send(sock)
        finally:
            worker.join(4)
            self.assertFalse(worker.is_alive())

    def feed(self,*pages):
        self.server.responses.extend((200,p) for p in pages)

    def run_cli(self,*args,approve=True):
        out,err=io.StringIO(),io.StringIO()
        def answer(prompt):
            if not approve:
                return ''
            if 'YES' in prompt:
                return 'YES'
            data=json.loads(out.getvalue().splitlines()[-1])
            return data.get('scope_digest') or data['plan_id']
        with redirect_stdout(out),redirect_stderr(err),patch('builtins.input',side_effect=answer):
            status=connect.cli(list(args))
        self.assertFalse(self.secret in out.getvalue()+err.getvalue())
        for path in self.root.rglob('*'):
            if path.is_file():
                self.assertFalse(self.secret.encode() in path.read_bytes())
        return status,[json.loads(s) for s in out.getvalue().splitlines()],err.getvalue()

    def store(self):
        db=core.database(storage.database_path(self.root/'.state'))
        self.addCleanup(db.close)
        ledger.bind(db,'demo','cli')
        core.create(db,'sample',core.task_config(json.loads((ROOT/'profiles.json').read_text()),'logistics'))
        return db

    def test_offline_and_interactive_gates(self):
        status,rows,_=self.run_cli('instagram','media')
        self.assertEqual(status,0)
        self.assertFalse(rows[0]['network'])
        self.assertTrue(self.run_cli('instagram','media','--run',approve=False)[1][-1]['cancelled'])
        for argv in [('instagram','media','--secret',self.secret),('instagram','check'),
                     ('instagram','comments','--task','sample','--media','1'),
                     ('youtube','comments'),('youtube','check','--video','a/b'),
                     ('youtube','check','--video','fixture0000','--task','sample')]:
            self.assertEqual(self.run_cli(*argv)[0],2)
        credentials.getpass.getpass.assert_not_called()
        self.assertFalse(self.server.calls)
        self.assertFalse(connect.GUARD.exists())
        p=subprocess.run([sys.executable,'-I','-S','-B',str(ROOT/'browser/connect.py'),
                          'instagram','media','--run'],capture_output=True,input=b'',timeout=5)
        self.assertEqual(json.loads(p.stderr),dict(error='tty_required'))

    def test_ownership_cursor_and_get_only(self):
        paging=dict(next='https://example.invalid/'+self.secret,cursors=dict(after='next+/='))
        self.feed(ME,dict(data=[],paging=paging),dict(data=[MEDIA],paging=paging))
        status,rows,_=self.run_cli('instagram','media','--run')
        self.assertEqual(status,0)
        self.assertEqual(len(rows[-1]['media']),1)
        self.assertNotIn('owner',str(rows[-1]))
        calls=self.server.calls
        self.assertEqual([c[1] for c in calls],['/v27.0/me']+['/v27.0/101/media']*2)
        self.assertEqual(calls[2][2]['after'],['next+/='])
        self.assertTrue(all(c[0]=='GET' and c[3:] == (True,False,'graph.instagram.com') for c in calls))
        self.assertIn('cooldown',self.run_cli('instagram','media','--run')[2])
        self.assertEqual(len(calls),3)
        get=platform_read.reader('instagram',self.secret,2)
        self.feed(ME,dict(data=[dict(MEDIA,owner=dict(id='501'))]))
        with self.assertRaisesRegex(core.Problem,'owner_mismatch'):
            ig.read(get,'0'*64)
        with self.assertRaisesRegex(core.Problem,'request_limit'):
            get('/v27.0/me')
        with patch.object(platform_read.time,'monotonic',side_effect=[0,31]):
            expired=platform_read.reader('instagram',self.secret,1)
            with self.assertRaisesRegex(core.Problem,'timeout'):
                expired('/v27.0/me')
        self.assertFalse(any('/comments' in c[1] for c in calls))
        self.feed(ME,dict(data=[MEDIA]))
        with self.assertRaisesRegex(core.Problem,'media_not_owned'):
            ig.read(platform_read.reader('instagram',self.secret,3),'0'*64)

    def test_retention_plan_review_export_withdraw_erase(self):
        db=self.store()
        choice=core.digest(['media','101','201','301'])
        args=['instagram','comments','--task','sample','--media',choice,'--run']
        self.assertIn('set_retention_first',self.run_cli(*args)[2])
        self.assertFalse(self.server.calls)
        self.assertEqual(self.run_cli('instagram','retention','--task','sample','--run')[0],0)
        self.assertEqual(ledger.retention_days(db,'sample'),30)
        self.feed(ME,dict(data=[MEDIA]),dict(data=[COMMENT],paging=dict(
            next='https://example.invalid/'+self.secret,cursors=dict(after='cursor'))),
            dict(data=[dict(COMMENT,id='402',text='freight 0123456789'),
                       dict(COMMENT,id='403',text='freight a'+'@'+'example.invalid')]))
        status,rows,err=self.run_cli(*args)
        self.assertEqual(status,0,err)
        self.assertEqual(rows[-1]['added'],1)
        self.assertEqual(rows[-2]['blocked'],2)
        self.assertNotIn('0123456789',str(rows))
        self.assertTrue(all(c[0]=='GET' and c[3] and not c[4] for c in self.server.calls))
        self.assertEqual(self.server.calls[-1][1],'/v27.0/301/comments')
        self.assertEqual(self.server.calls[-1][2],dict(fields=['id,text,timestamp'],limit=['20'],after=['cursor']))
        item=core.get(db,'sample',1)
        self.assertEqual((item['score'],item['status']),(100,'pending'))
        self.assertEqual(item['evidence']['platform'],core.IG_INTERACTION)
        for lang in labels.LANGUAGES:
            t=labels.labels(lang)
            self.assertIn(t['ig_notice'],views.evidence_panel(t,item))
            self.assertIn(t['ig_notice'],views.table(t,{},core.search(db,'sample'),False))
        self.assertFalse(exports.approved(db,'sample',{})['total'])
        core.review(db,'sample',[1],'approved')
        for fmt in ('json','csv'):
            self.assertIn(b'No marketing consent',exports.serialize(exports.approved(db,'sample',{}),fmt))
        ref=item['evidence']['source_id']
        raw=core.dumps(dict(submission_ref=ref,permission='withdrawn'))
        batch=intake.Batch(raw,'json')
        inputs=(db,'sample',ig.SOURCE,'withdrawal')
        plan=batch.run(*inputs)
        batch.run(*inputs,expected=plan['plan_id'],confirm_holds=True)
        self.assertFalse(exports.approved(db,'sample',{})['total'])
        plan=lifecycle.purge(db,'sample','withdrawn')
        lifecycle.purge(db,'sample','withdrawn',expected=plan['plan_id'],confirm=True)
        self.assertFalse(db.execute('SELECT 1 FROM leads').fetchone())
        self.feed(ME,dict(data=[MEDIA]),dict(data=[dict(COMMENT,text='edited freight')]))
        again=ig.read(platform_read.reader('instagram',self.secret,5),choice)
        self.assertEqual(ig.review(db,'sample',again,lambda plan:True)['added'],0)

    def test_error_redaction_no_retry_and_separate_journals(self):
        self.server.responses.append((403,dict(error=self.secret)))
        status,_,err=self.run_cli('instagram','media','--run')
        self.assertEqual(status,2)
        self.assertIn('http_forbidden',err)
        self.assertEqual(len(self.server.calls),1)
        self.assertIn('cooldown',self.run_cli('instagram','media','--run')[2])
        self.server.platform='youtube'
        self.feed(PUBLIC)
        status,rows,err=self.run_cli('youtube','check','--video','fixture0000','--run')
        self.assertEqual(status,0,err)
        self.assertEqual(rows[-1],dict(youtube='public_video_check_passed'))
        self.assertEqual(len(self.server.calls),2)
        self.assertEqual(self.server.calls[-1],('GET','/youtube/v3/videos',
            dict(id=['fixture0000'],part=['status'],fields=['items(status/privacyStatus)']),
            True,False,'youtube.googleapis.com'))
        self.assertFalse((self.root/'.state').exists())
        self.assertEqual(len(list(connect.GUARD.iterdir())),2)
        for path in connect.GUARD.iterdir():
            self.assertNotIn('fixture0000',path.read_text())

    def test_echo_and_unexpected_content_fail_closed(self):
        choice=core.digest(['media','101','201','301'])
        for change in [dict(text=self.secret),dict(username='unrequested'),dict(replies=[]),
                       dict(parent_id='501'),dict(text='login required')]:
            self.feed(ME,dict(data=[MEDIA]),dict(data=[dict(COMMENT,**change)]))
            with self.assertRaises(core.Problem):
                ig.read(platform_read.reader('instagram',self.secret,5),choice)
        self.feed(dict(error=dict(message=self.secret)))
        self.assertIn('unsafe_response',self.run_cli('instagram','media','--run')[2])
        with patch.object(credentials,'obtain',side_effect=core.Problem(self.secret)):
            self.assertIn('local_error',self.run_cli('instagram','media','--run')[2])

    def test_keychain_acl_and_no_secret_arguments(self):
        with patch.object(sys,'platform','darwin'),patch.object(subprocess,'run') as run:
            run.return_value=subprocess.CompletedProcess([],0,(self.secret+'\n').encode())
            for action in ('save','status','delete','read'):
                result=credentials.keychain('instagram',action)
                args=run.call_args.args[0]
                self.assertFalse(self.secret in str(run.call_args))
                if action=='save':
                    self.assertEqual(args[-3:],['-T','','-w'])
                    self.assertNotIn('-U',args)
                if action=='status':
                    self.assertNotIn('-w',args)
                if action=='read':
                    self.assertTrue(result==self.secret)
            run.return_value=subprocess.CompletedProcess([],44)
            self.assertFalse(credentials.keychain('instagram','status')['configured'])
            self.assertIn('keychain_failed',self.run_cli('instagram','media','--keychain','--run')[2])
        self.assertFalse(self.server.calls)

    def test_nonpublic_quota_and_redirect_stop_without_extra_calls(self):
        for status,payload in [(200,dict(items=[dict(status=dict(privacyStatus='unlisted'))])),
                               (429,dict(error=self.secret)),(302,dict(next=self.secret))]:
            self.server.platform='youtube'
            self.server.responses.append((status,payload))
            with patch.object(connect,'GUARD',self.root/('case'+str(status))):
                code,rows,_=self.run_cli('youtube','check','--video','fixture0000','--run')
                self.assertEqual(code,2)
                self.assertEqual(len(rows),1)
        self.assertEqual(len(self.server.calls),3)
        self.assertFalse((self.root/'.state').exists())


if __name__=='__main__':
    unittest.main()
