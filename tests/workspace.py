"""Synthetic regression cases for contact warnings, workspace stdio and unmatched review."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
import core
import intake
import mcp
import selection
import support

PROFILES = core.decode((ROOT/'profiles.json').read_text(encoding='utf-8'))
DATES = ['ready 2026-05-14 10:00','window 2026.01.05 - 2026.02.10',
         '1200-1500 2000-2500 kg','2028-02-29 12:30','2026-05-01 - 2026-05-30']
PHONES = ['13812345678','138 1234 5678','010-1234-5678','+82 10 1234 5678']


def row(text, ident='a'):
    return dict(platform='local',source_id=ident,text=text)


class Numbers(unittest.TestCase):
    def setUp(self):
        self.db = core.database(':memory:')
        self.addCleanup(self.db.close)
        core.create(self.db,'cargo',core.task_config(PROFILES,'logistics'))

    def test_import_warnings(self):
        rows = [row('freight quote '+s) for s in DATES+PHONES+['PO 4500123456']]
        rows.append(dict(row('freight'),context=PHONES[0]))
        args = self.db,'cargo',rows,'json','test'
        plan = core.checked_import(*args)
        for report in [plan,core.checked_import(*args,expected=plan['plan_id']),
                       core.checked_import(*args,direct=True)]:
            self.assertEqual(report['possible_contact_rows'],list(range(len(DATES)+1,len(rows)+1)))
            self.assertNotIn(PHONES[0],str(report))
            self.assertNotIn('4500123456',str(report))

    def test_strict_channels(self):
        def check(s):
            text = 'freight quote '+s
            form = dict(submission_ref='one',permission='allowed',service_request=text)
            case = dict(ticket_ref='one',role='customer',permission='allowed',revision='1',turn='1',message=text)
            args = self.db,'cargo','web','test'
            return [lambda: intake.process(*args,core.dumps(form),'json'),
                    lambda: support.Batch(core.dumps([case]),'json').run(*args),
                    lambda: selection.receive(self.db,'cargo',dict(row(text),url='https://example.invalid/a'),'test')]
        for s in DATES:
            for call in check(s):
                call()
        bad = ['138 1234 5678-1200 kg','+82 10 1234 5678-2500 kg','010 - 1234 - 5678 kg','PO 4500123456','2026-02-30 10:00','010-1234-5678 kg']+PHONES
        for phone in PHONES:
            for context in DATES:
                bad.extend([context+' '+phone,phone+' '+context])
        for s in bad:
            for call in check(s):
                with self.subTest(text=s), self.assertRaisesRegex(core.Problem,'sensitive_or_markup'):
                    call()

    def test_readable_status(self):
        result=mcp.Server(self.db,'cargo').call(dict(name='list_items',arguments=dict(status='no')))
        self.assertIn('empty',json.loads(result['content'][0]['text'])['expected'])

import select
import sqlite3
import subprocess
import tempfile
from contextlib import contextmanager

CLI = [sys.executable,'-ISB',str(ROOT/'run.py')]
WRITE = ['--allow-create','--import-basis','synthetic','--allow-review','--allow-export']


class Workspace(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)/'new'
        self.path = self.folder/'local.sqlite'
        self.cli = CLI+['--state',str(self.folder)]

    @contextmanager
    def session(self,*flags):
        with subprocess.Popen(self.cli+['mcp',*flags],stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,bufsize=0) as p:
            def send(method,params,notify=False):
                msg = dict(jsonrpc='2.0',method=method,params=params)
                if not notify:
                    msg['id']=1
                p.stdin.write((json.dumps(msg)+'\n').encode())
                if not notify:
                    self.assertTrue(select.select([p.stdout],[],[],8)[0])
                    line = p.stdout.readline()
                    if not line:
                        self.fail(p.stderr.read())
                    return json.loads(line)
            try:
                send('initialize',dict(protocolVersion=mcp.LEGACY[0],capabilities={},
                                       clientInfo=dict(name='offline',version='1')))['result']
                send('notifications/initialized',{},True)
                self.tools = {t['name']:t for t in send('tools/list',{})['result']['tools']}
                def call(name,fail=None,**args):
                    reply=send('tools/call',dict(name=name,arguments=args))
                    if fail:
                        self.assertTrue('error' in reply or reply['result']['isError'],name)
                        self.assertIn(fail,str(reply))
                        return
                    self.assertFalse(reply['result']['isError'],str(reply)[:300])
                    return json.loads(reply['result']['content'][0]['text'])
                yield call
            finally:
                p.stdin.close()
                code=p.wait(timeout=8)
                if sys.exc_info()[0] is None:
                    self.assertEqual(code,0,p.stderr.read())

    def test_empty_and_disabled(self):
        with self.session() as call:
            self.assertEqual(set(self.tools),{'list_tasks','task_info','list_items','item','sources'})
            self.assertIn('--allow-create',call('list_tasks')['hint'])
            call('task_info','unknown_task',task='demo')
            for name,flag in [('create_task','--allow-create'),('preview_import','--import-basis'),
                              ('confirm_import','--import-basis'),('add_selection','--selection-basis'),
                              ('review','--allow-review'),('export_approved','--allow-export')]:
                call(name,flag)
            self.assertFalse(self.folder.exists())
            subprocess.check_output(self.cli+['create','cli','geo'])
            self.assertEqual(call('list_tasks')['tasks'],['cli'])
        with self.session('cli') as call:
            self.assertEqual(len(self.tools),4)
            call('list_items','unknown field',task='other')

    def test_preview_and_permissions(self):
        preview=subprocess.run(self.cli+['preview','generic',*WRITE],capture_output=True,check=True)
        args=json.loads(preview.stdout)['mcpServers']['local_review']['args']
        self.assertCountEqual(args[args.index('mcp')+1:],WRITE)
        self.assertFalse(self.folder.exists())
        with self.session('--allow-create') as call:
            call('create_task',task='demo',business='geo')
            call('preview_import','--import-basis')
            call('review','--allow-review')
        with self.session('--import-basis','test') as call:
            call('create_task','--allow-create')
            call('preview_import','unknown field',task='demo',items=[],path='/synthetic')
            call('preview_import','unknown field',task='demo',items=[],basis='fake')
            call('preview_import','wrong type',task='demo',items='file')
            call('preview_import','Request too large',task='demo',items=[row('x'*66000)])
            call('preview_import','reserved_intake_source',task='demo',items=[dict(row('GEO'),platform='rune_form_a')])
            call('confirm_import','required',task='demo',items=[])
            self.assertEqual(call('task_info',task='demo')['total'],0)

    def test_roundtrip(self):
        items = [row('GEO quote'),row('GEO quote'),row('AI search','b')]
        with self.session(*WRITE) as call:
            self.assertFalse(call('list_tasks')['tasks'])
            for task in ('first','second'):
                call('create_task',task=task,business='geo')
            plan=call('preview_import',task='first',items=items)
            self.assertEqual((plan['would_add'],plan['duplicates']),(2,1))
            for task,rows in [('second',items),('first',items[:-1])]:
                call('confirm_import','plan_changed',task=task,items=rows,plan_id=plan['plan_id'])
            self.assertEqual(call('confirm_import',task='first',items=items,plan_id=plan['plan_id'])['added'],2)
            call('confirm_import','plan_changed',task='first',items=items,plan_id=plan['plan_id'])
            for item in call('list_items',task='first')['items']:
                call('review',task='first',id=item['id'],expected='pending',status='approved')
            first = call('export_approved',task='first',limit=1)
            last = call('export_approved',task='first',limit=1,after_id=first['next_after_id'])
            self.assertEqual([p['items'][0]['id'] for p in (first,last)],[1,2])
            self.assertIsNone(last['next_after_id'])
        with self.session() as call:
            self.assertEqual(call('task_info',task='first')['counts']['approved'],2)
            self.assertEqual(call('task_info',task='second')['total'],0)

    def test_pin_and_recovery(self):
        for name in ('one','two'):
            subprocess.check_output(self.cli+['create',name,'geo'])
        with self.session() as call:
            self.assertEqual(call('list_tasks')['tasks'],['one','two'])
            with sqlite3.connect(self.path) as db:
                db.execute("UPDATE tasks SET created='replaced' WHERE name='one'")
            db.close()
            call('list_items','task_changed_reconnect',task='one')
            call('list_tasks')
            call('task_info','task_changed_reconnect',task='one')
            crash = subprocess.run([sys.executable,'-ISB','-c',"""
import sqlite3,os,sys
db=sqlite3.connect(sys.argv[1])
db.execute('PRAGMA cache_size=1')
db.execute('PRAGMA cache_spill=1')
db.executemany("INSERT INTO history VALUES(1,'a','b','c',?)",[('x'*3000,)]*400)
os.kill(os.getpid(),9)
""",str(self.path)],timeout=8)
            self.assertEqual(crash.returncode,-9)
            self.assertTrue(Path(str(self.path)+'-journal').exists())
            self.assertEqual(call('task_info',task='two')['total'],0)
            self.assertFalse(Path(str(self.path)+'-journal').exists())
            old=self.path.rename(self.folder/'old')
            self.path.write_bytes(old.read_bytes())
            call('list_tasks','database_changed_reconnect')
            call('task_info','database_changed_reconnect',task='two')


if __name__ == "__main__":
    unittest.main()
