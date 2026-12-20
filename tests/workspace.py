"""Synthetic regression cases for contact warnings, workspace stdio and unmatched review."""
from contextlib import contextmanager
from concurrent.futures import ThreadPoolExecutor
import shutil
import csv
import json
import select
import sqlite3
import subprocess
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
sys.path.insert(0,str(ROOT/'app'))
import core
import exports
import ledger
import lifecycle
import storage
import views
import intake
import mcp
import selection
import support

PROFILES = core.decode((ROOT/'profiles.json').read_text(encoding='utf-8'))
DATES = ['SKU A02-123-4567B','SKU-02-123-4567','02-123 kg','02-12-2026','ready 2026-05-14 10:00','window 2026.01.05 - 2026.02.10',
         '1200-1500 2000-2500 kg','2028-02-29 12:30','2026-05-01 - 2026-05-30']
PHONES = ['02-123-4567','13812345678','138 1234 5678','010-1234-5678','+82 10 1234 5678']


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

    def test_chat_warnings(self):
        args = self.db,'cargo','web','test'
        for chat in ['加我微信 example_wx123','加微信 abc12345','WeChat ID: fake_001','QQ号 000000','ＱＱ：００００００']:
            text = 'freight quote '+chat
            form = dict(submission_ref='one',permission='allowed',service_request=text)
            case = dict(ticket_ref='one',role='customer',permission='allowed',revision='1',turn='1',message=text)
            for plan in [intake.process(*args,core.dumps(form),'json'),
                         support.Batch(core.dumps([case]),'json').run(*args),
                         core.checked_import(self.db,'cargo',[row(text)],'json','test')]:
                self.assertEqual(plan['possible_contact_rows'],[1])
                self.assertNotIn(chat,str(plan))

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


CLI = [sys.executable,'-ISB',str(ROOT/'run.py')]
WRITE = ['--allow-create','--import-basis','synthetic','--allow-review','--allow-export']


class Workspace(unittest.TestCase):
    def test_industry_stdio(self):
        with self.session('--allow-create') as call:
            proposal = dict(business='expo',topics=['展会搭建'],intent=['造价'])
            self.assertTrue(self.tools['preview_profile']['annotations']['readOnlyHint'])
            trial = call('preview_profile',business='agency',topics=['招聘外包'],samples=['招聘外包怎么收费'])
            self.assertEqual(set(trial['removed_common']['exclude']),{'hiring','招聘','채용'})
            self.assertEqual(trial['removed_common']['intent'],['外包'])
            call('create_task','preview_required',task='expo',**proposal)
            call('preview_profile','sensitive_or_markup',samples=['a@b.invalid'],**proposal)
            plan = call('preview_profile',samples=['预算展会搭建','无关'],**proposal)
            self.assertEqual([v['status'] for v in plan['items']],['pending','unmatched'])
            call('create_task','plan_changed',task='expo',plan_id=plan['plan_id'],discard_unmatched=True,**proposal)
            self.assertFalse(self.folder.exists())
            self.assertEqual(call('create_task',task='expo',plan_id=plan['plan_id'],**proposal)['total'],0)
            for name in ['review','preview_import','export_approved','assess']:
                self.assertNotIn(name,self.tools)
        with self.session(*WRITE,'--allow-assess') as call:
            items=[row('展会搭建造价')]
            plan=call('preview_import',task='expo',items=items)
            call('confirm_import',task='expo',items=items,plan_id=plan['plan_id'])
            call('assess',task='expo',items=[dict(id=1,expected=0,category='customer',reason='询价')])
            call('review',task='expo',id=1,status='approved',expected='pending')
            self.assertEqual(call('item',task='expo',id=1)['status'],'approved')
            proposal = dict(business='expo',from_task='expo')
            plan=call('preview_profile',samples=['展会搭建造价'],**proposal)
            copy=call('create_task',task='copy',plan_id=plan['plan_id'],**proposal)
            self.assertEqual(copy['total'],0)
            self.assertEqual(copy['config'],call('task_info',task='expo')['config'])

    def test_assess_reconnect_priority_and_approved_export(self):
        rows=[row(text,str(i)) for i,text in enumerate(
              ('GEO quote','GEO','GEO quote','GEO','GEO','GEO','unrelated'))]
        def ids(page):
            return [item['id'] for item in page['items']]
        with self.session(*WRITE) as call:
            call('create_task',task='one',business='geo')
            plan=call('preview_import',task='one',items=rows)
            call('confirm_import',task='one',items=rows,plan_id=plan['plan_id'])
            call('assess','--allow-assess',task='one',items=[])
            self.assertEqual(call('list_items',task='one',order='score'),
                             call('list_items',task='one',order='priority'))
        with self.session('one','--allow-assess') as call:
            todo=call('list_items',assessment='none',order='arrival',status='pending')
            self.assertEqual(ids(todo),list(range(1,7)))
            items=[dict(id=i,category=c,expected=0,reason='Synthetic agent advice') for i,c in
                   [(1,'seller'),(2,'customer'),(3,'uncertain'),(4,'irrelevant'),(6,'seller'),(7,'customer')]]
            call('assess','invalid_category',items=items+[dict(items[0],category='approved')])
            self.assertEqual(call('list_items',assessment='none')['total'],6)
            self.assertEqual(call('assess',items=items)['updated'],6)
            self.assertEqual(ids(call('list_items')),[2,3,5,1,6,4])
            self.assertEqual(ids(call('list_items',order='score')),[3,1,6,5,4,2])
            self.assertEqual(call('task_info')['unmatched_customers'],1)
            self.assertEqual(ids(call('list_items',status='unmatched',assessment='customer')),[7])
            call('review','--allow-review')
            call('export_approved','--allow-export')
        with self.session('--allow-review','--allow-export') as call:
            self.assertEqual(ids(call('list_items',task='one',assessment='customer')),[2])
            self.assertEqual(call('item',task='one',id=2)['assessment']['version'],1)
            self.assertEqual(call('export_approved',task='one')['total'],0)
            call('review',task='one',id=2,expected='pending',status='approved')
            before=call('export_approved',task='one')
            self.assertEqual(ids(before),[2])
            self.assertEqual(set(before['items'][0]),set(exports.COLUMNS))
            with self.session('--allow-assess') as update:
                update('assess',task='one',items=[dict(items[1],expected=1,category='uncertain')])
            self.assertEqual(call('export_approved',task='one'),before)
        self.assertEqual(ids(json.loads(subprocess.check_output(
            self.cli+['list','one','--order','priority']))),[3,5,2,1,6,4])

    def test_assessment_access_and_session_identity(self):
        a=dict(id=1,category='customer',reason='Request',expected=0)
        with self.session(*WRITE) as call:
            call('create_task',task='one',business='geo')
            call('assess','--allow-assess',task='one',items=[a])
        with self.session('--allow-assess') as call:
            self.assertIn('assess',self.tools)
            self.assertNotIn('review',self.tools)
            with sqlite3.connect(self.path) as db:
                db.execute("UPDATE tasks SET created='replaced'")
            db.close()
            call('assess','task_changed_reconnect',task='one',items=[a])
        with self.session('one','--allow-assess') as call:
            if testenv.WINDOWS:
                with self.assertRaises(PermissionError):
                    self.path.rename(self.folder/'old')
                return
            old=self.path.rename(self.folder/'old')
            self.path.write_bytes(old.read_bytes())
            call('assess','database_changed_reconnect',items=[a])

    def setUp(self):
        tmp = testenv.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)/'new'
        self.path = self.folder/'local.sqlite'
        self.cli = CLI+['--state',str(self.folder)]

    def test_mode_hints(self):
        for code,flags in [('workspace_only',['demo','--allow-create']),
                           ('task_required',['--ephemeral','geo']),
                           ('ephemeral_required',['--discard-unmatched'])]:
            result = subprocess.run(self.cli+['mcp',*flags],capture_output=True)
            self.assertEqual(result.returncode,2)
            message = json.loads(result.stderr)
            self.assertEqual(message['error'],code)
            self.assertTrue(message.get('hint'))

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
                    self.assertTrue(testenv.pipe_ready(p.stdout,8))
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
            call('preview_import','split_sheet',task='demo',items=[{}]*637)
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

    def test_unmatched_decisions(self):
        with self.session(*WRITE) as call:
            call('create_task',task='new',business='logistics')
            call('create_task',task='old',business='geo',discard_unmatched=True)
            rows=[row('need a provider',str(i)) for i in range(3)]
            self.assertEqual(call('preview_import',task='old',items=rows)['filtered'],{'off_topic':3})
            plan=call('preview_import',task='new',items=rows)
            call('confirm_import',task='new',items=rows,plan_id=plan['plan_id'])
            self.assertEqual(call('list_items',task='new')['unmatched'],3)
            self.assertFalse(call('export_approved',task='new')['items'])
            items=call('list_items',task='new',status='unmatched')['items']
            self.assertEqual(len(items),3)
            for item,status in zip(items,('pending','approved','rejected')):
                args=dict(task='new',id=item['id'],status=status,expected='unmatched')
                call('review',**args)
                call('review','missing_or_stale',**args)
                self.assertEqual(call('item',task='new',id=item['id'])['history'][0]['previous'],'unmatched')
            self.assertEqual(call('export_approved',task='new')['total'],1)
            self.assertFalse(call('list_items',task='new')['unmatched'])

    def test_workspace_writes_cannot_cross_pins_or_holds(self):
        with self.session(*WRITE,'--selection-basis','synthetic') as call:
            for task in ('one','two'):
                call('create_task',task=task,business='geo')
            items=[row('GEO quote')]
            plan=call('preview_import',task='one',items=items)
            with sqlite3.connect(self.path) as db:
                db.execute("UPDATE tasks SET created='replaced' WHERE name='one'")
            db.close()
            call('confirm_import','task_changed_reconnect',task='one',items=items,plan_id=plan['plan_id'])
            call('create_task','task_changed_reconnect',task='one',business='geo')
            call('add_selection',task='two',url='https://example.invalid/a',**items[0])
            self.assertEqual(call('task_info',task='two')['total'],1)
            db=storage.open_existing(self.folder,readonly=False)
            try:
                ledger.bind(db,'tester','cli')
                purge=lifecycle.purge(db,'two','id',ident=1)
                lifecycle.purge(db,'two','id',ident=1,expected=purge['plan_id'],confirm=True)
            finally:
                db.close()
            plan=call('preview_import',task='two',items=items)
            self.assertEqual(plan['filtered'],{'erased':1})
            self.assertFalse(call('confirm_import',task='two',items=items,plan_id=plan['plan_id'])['added'])

    def test_corrupt_task_does_not_disable_workspace(self):
        for name in ('broken','other'):
            subprocess.check_output(self.cli+['create',name,'geo'])
        with sqlite3.connect(self.path) as db:
            db.execute("UPDATE tasks SET config=x'00' WHERE name='broken'")
        db.close()
        with self.session() as call:
            self.assertIn('other',call('list_tasks')['tasks'])
            call('task_info','invalid_task_record',task='broken')
            self.assertEqual(call('task_info',task='other')['total'],0)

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
            self.assertEqual(crash.returncode,9 if testenv.WINDOWS else -9)
            self.assertTrue(Path(str(self.path)+'-journal').exists())
            self.assertEqual(call('task_info',task='two')['total'],0)
            self.assertFalse(Path(str(self.path)+'-journal').exists())
            if testenv.WINDOWS:
                with self.assertRaises(PermissionError):
                    self.path.rename(self.folder/'old')
                return
            old=self.path.rename(self.folder/'old')
            self.path.write_bytes(old.read_bytes())
            call('list_tasks','database_changed_reconnect')
            call('task_info','database_changed_reconnect',task='two')



class Queue(unittest.TestCase):
    def test_competing_advice_and_audit_rollback(self):
        import assessment, threading
        db=self.db
        core.ingest(db,'new',[row('GEO'),row('GEO quote','b')],'json','test')
        a=dict(id=1,category='customer',reason='Estimate',expected=0)
        barrier=threading.Barrier(2,timeout=5)
        def race(category):
            other=storage.open_existing(self.folder,readonly=False)
            try:
                barrier.wait()
                assessment.save(other,'new',[dict(a,category=category)])
                return category
            except core.Problem as error:
                return str(error)
            finally:
                other.close()
        with ThreadPoolExecutor(max_workers=2) as pool:
            outcomes=list(pool.map(race,['customer','uncertain']))
        winner=core.get(db,'new',1)['assessment']
        self.assertCountEqual(outcomes,['stale_assessment',winner['category']])
        db.execute("""CREATE TRIGGER test_error BEFORE INSERT ON audit_events
                      WHEN NEW.action='assess' AND NEW.lead=2
                      BEGIN SELECT RAISE(ABORT,'abort'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            assessment.save(db,'new',[dict(a,expected=1),dict(a,id=2)])
        self.assertEqual(core.get(db,'new',1)['assessment'],winner)
        self.assertIsNone(core.get(db,'new',2)['assessment'])
        self.assertEqual(len([e for e in ledger.events(db,'new') if e['action']=='assess']),1)

    def test_assessment_filters_counts_and_cursor(self):
        import assessment
        db=self.db
        core.ingest(db,'new',[row('GEO',str(i)) for i in range(6)]+[row('other')],'json','test')
        def page(**opts):
            return core.search(db,'new',**opts)
        self.assertEqual(page(assessment='none')['total'],6)
        self.assertEqual(page(assessment='seller')['total'],0)
        self.assertFalse(ledger.exists(db,'assessments'))
        with self.assertRaises(core.Problem):
            page(assessment='approved')
        cursor=0
        found=[]
        while True:
            batch=page(order='arrival',after_id=cursor,limit=2,assessment='none')
            if not batch['items']:
                break
            cursor=batch['next_after_id']
            ids=[r['id'] for r in batch['items']]
            found.extend(ids)
            assessment.save(db,'new',[dict(id=i,category=assessment.CATEGORIES[i%4],
                                          reason='Short reason',expected=0) for i in ids])
        self.assertEqual(found,list(range(1,7)))
        assessment.save(db,'new',[dict(id=7,category='customer',reason='Request',expected=0)])
        self.assertEqual(page()['unmatched_customers'],1)
        self.assertEqual(core.details(db,'new')['unmatched_customers'],1)
        self.assertEqual(page(status='unmatched',assessment='customer')['items'][0]['id'],7)
        self.assertEqual(page(assessment='none')['total'],0)
        for category in assessment.CATEGORIES:
            result=json.loads(subprocess.check_output(CLI+['--state',str(self.folder),'list','new',
                                                           '--assessment',category]))
            self.assertEqual(result,page(assessment=category))
            for item in result['items']:
                self.assertEqual(item['assessment']['category'],category)
                self.assertEqual(item['assessment'],core.get(db,'new',item['id'])['assessment'])
        core.review(db,'new',[7],'pending',expected='unmatched')
        self.assertEqual(page()['unmatched_customers'],0)

    def test_assessment_retention_and_purge_plan(self):
        import assessment
        db=self.db
        core.ingest(db,'new',[row('other')],'json','test')
        a=dict(id=1,category='customer',reason='private-synthetic-advice',expected=0)
        assessment.save(db,'new',[a])
        target=self.folder/'backup'
        testenv.mkdir(target)
        storage.snapshot(self.folder,target)
        backup=storage.open_existing(target,readonly=True)
        self.addCleanup(backup.close)
        self.assertEqual(core.get(backup,'new',1)['assessment']['reason'],a['reason'])
        with db:
            db.execute("UPDATE leads SET observed='2001-01-01'")
        plan=lifecycle.retention(db,'new',days=1)
        lifecycle.retention(db,'new',days=1,expected=plan['plan_id'])
        with self.assertRaisesRegex(core.Problem,'not_found'):
            assessment.save(db,'new',[dict(a,expected=1)])
        plan=lifecycle.purge(db,'new','expired')
        with db:
            db.execute("UPDATE assessments SET reason=reason||' changed'")
        with self.assertRaisesRegex(core.Problem,'plan_changed'):
            lifecycle.purge(db,'new','expired',expected=plan['plan_id'],confirm=True)
        plan=lifecycle.purge(db,'new','expired')
        lifecycle.purge(db,'new','expired',expected=plan['plan_id'],confirm=True)
        self.assertNotIn(a['reason'].encode(),(self.folder/'local.sqlite').read_bytes())
        self.assertFalse(db.execute('SELECT * FROM assessments').fetchall())
        with self.assertRaisesRegex(core.Problem,'not_found'):
            assessment.save(db,'new',[a])

    def test_advice_is_atomic_versioned_and_separate(self):
        import assessment
        db=self.db
        core.ingest(db,'new',[row('GEO'),row('unknown','b')],'json','test')
        a=dict(id=1,category='customer',reason='Wants an estimate',expected=0)
        b=dict(a,id=2,category='uncertain')
        for bad in [None,dict(b,id=True),dict(b,id=3),dict(b,category='approved'),
                    dict(b,expected=False),dict(b,note='no'),dict(b,expected=2)]+[
                    dict(b,reason=s) for s in ('','a'*241,'a@b.com','<script>','<b>hi</b>',
                    '加微信 abc12345','QQ: 000000','010-1234-5678','\u200b＝x','@cmd','a\nb','\tb','https://example.invalid')]:
            with self.assertRaises(core.Problem) as error:
                assessment.save(db,'new',[a,bad])
            self.assertEqual(error.exception.details['row'],2)
            self.assertFalse(ledger.exists(db,'assessments'))
        assessment.save(db,'new',[a,b,dict(b,category='seller')])
        for ident,status,category in [(1,'pending','customer'),(2,'unmatched','seller')]:
            item=core.get(db,'new',ident)
            self.assertEqual((item['status'],item['history']),(status,[]))
            advice=item['assessment']
            self.assertEqual((advice['category'],advice['version']),(category,1))
            self.assertTrue(advice['at'])
        self.assertEqual(exports.approved(db,'new',{})['total'],0)
        with self.assertRaisesRegex(core.Problem,'stale_assessment'):
            assessment.save(db,'new',[dict(b,expected=1),a])
        self.assertEqual(core.get(db,'new',2)['assessment']['version'],1)
        assessment.save(db,'new',[dict(a,expected=1,category='irrelevant')])
        events=[e for e in ledger.events(db,'new') if e['action']=='assess']
        self.assertEqual((len(events),events[-1]['previous'],events[-1]['current']),
                         (3,'customer','irrelevant'))
        self.assertNotIn(a['reason'],str(events))

    def setUp(self):
        tmp = testenv.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.db = core.database(storage.database_path(self.folder))
        (self.folder/'local.sqlite').chmod(0o600)
        self.addCleanup(self.db.close)
        ledger.bind(self.db,'tester','cli')
        core.create(self.db,'new',core.task_config(PROFILES,'geo'))

    def test_queue_and_explicit_filters(self):
        rows = [row('need a provider'),row('need a provider'),row('GEO'),row('hiring'),row('bad'),
                dict(row('other'),region='KR')]
        core.create(self.db,'strict',core.task_config(PROFILES,'geo',regions=['SG'],block=['bad']))
        args=self.db,'strict',[dict(r,region=r.get('region','SG')) for r in rows],'json','test'
        plan=core.checked_import(*args)
        self.assertEqual(plan['rows'][0]['status'],'unmatched')
        result=core.checked_import(*args,expected=plan['plan_id'])
        self.assertEqual(result['filtered'],dict(region=1,excluded=1,blocked=1))
        self.assertEqual((result['added'],result['duplicates'],result['unmatched']),(2,1,1))
        page=core.search(self.db,'strict')
        self.assertEqual((page['total'],page['unmatched']),(1,1))
        self.assertEqual(core.search(self.db,'strict',status='unmatched')['items'][0]['id'],1)
        self.assertEqual(ledger.events(self.db,'strict')[1]['current'],'unmatched')
        self.assertFalse(exports.approved(self.db,'strict',{})['items'])
        for lang,label in [('zh','待确认'),('ko','확인 필요'),('en','Unmatched')]:
            html,_=views.render(self.db,'strict',dict(ui=lang,status='unmatched'),'token','',True)
            self.assertIn(label,html)
            self.assertIn('need a provider',html)
            self.assertNotIn('./export?',html)
        with self.assertRaises(core.Problem):
            views.check_query(dict(status='unmatched'),page_export=True)

    def test_retention_snapshot_purge_replay(self):
        args=self.db,'new',[row('other')],'json','test'
        core.ingest(*args)
        target=self.folder/'copy'
        testenv.mkdir(target)
        self.assertEqual(storage.snapshot(self.folder,target)['items'],1)
        db=storage.open_existing(target,readonly=True)
        self.addCleanup(db.close)
        self.assertEqual(core.get(db,'new',1)['status'],'unmatched')
        with self.db:
            self.db.execute("UPDATE leads SET observed='2001-01-01'")
        plan=lifecycle.retention(self.db,'new',days=1)
        lifecycle.retention(self.db,'new',days=1,expected=plan['plan_id'])
        self.assertEqual(core.search(self.db,'new')['unmatched'],0)
        plan=lifecycle.purge(self.db,'new','expired')
        lifecycle.purge(self.db,'new','expired',expected=plan['plan_id'],confirm=True)
        self.assertEqual(core.ingest(*args)['filtered'],{'erased':1})

    def test_forms_tickets_holds_and_privacy(self):
        for kind in ['form','ticket']:
            def run(rows,**opts):
                batch=(intake if kind=='form' else support).Batch(core.dumps(rows),'json')
                args=self.db,'new',kind,'test'
                plan=batch.run(*args)
                return batch.run(*args,expected=plan['plan_id'],confirm_holds=True,**opts)
            def make(ref,permission,text):
                if kind=='form':
                    return dict(submission_ref=ref,permission=permission,service_request=text)
                return dict(ticket_ref=ref,permission=permission,message=text,turn='1',revision='1',role='customer')
            items=[make('a','allowed','other'),make('b','declined','private_b'),make('c','unknown','private_c')]
            result=run(items)
            self.assertEqual(result['unmatched'],1)
            self.assertEqual(core.search(self.db,'new')['unmatched'],1)
            self.assertNotIn('private_',str(list(self.db.iterdump())))
            self.assertEqual(run([items[0]])['duplicates'],1)
            self.assertEqual(run([make('a','withdrawn','')])['hidden'],1)
            self.assertFalse(core.search(self.db,'new')['unmatched'])
            self.assertEqual(run([items[0]])['added'],0)

    def test_cli_opt_out_and_review(self):
        cli=CLI+['--state',str(self.folder)]
        def run(*args):
            return json.loads(subprocess.check_output(cli+list(args)))
        run('create','old','geo','--discard-unmatched')
        self.assertEqual(core.ingest(self.db,'old',[row('other')],'json','test')['filtered'],{'off_topic':1})
        core.ingest(self.db,'new',[row('other')],'json','test')
        self.assertEqual(run('list','new','--status','unmatched')['total'],1)
        run('review','new','rejected','1','--expected','unmatched')
        self.assertEqual(run('show','new','1')['history'][0]['previous'],'unmatched')


class Plugin(unittest.TestCase):
    def test_skill_covers_assessment_and_human_authority(self):
        skill=(self.install/'skills/local-review/SKILL.md').read_text('utf-8')
        for term in ('assessment=none','next_after_id','status=unmatched','order=arrival',
                     'assess','--allow-assess','unverified','review','export_approved',
                     'complete=true','leads sales','rescore_command','Never run',
                     'preview_profile','from_task','use_common','plan_id','synthetic samples','topics'):
            self.assertIn(term,skill)

    def test_follow_grant(self):
        self.cli('grant','set','--allow-review')
        data = self.cli('grant','show')
        self.assertFalse(data.pop('allow_follow'))
        self.file.write_text(json.dumps(data))
        with self.session() as (tools,call):
            self.assertNotIn('follow',tools)
            call('follow','set --allow-follow')
        self.cli('grant','set','--allow-follow')
        with self.session() as (tools,call):
            self.assertEqual(tools,self.BASE|{'preview_profile','create_task','follow'})

    def test_separate_assessment_grant_and_legacy_file(self):
        self.cli('grant','set','--allow-review')
        data=self.cli('grant','show')
        self.assertFalse(data.pop('allow_assess'))
        self.file.write_text(json.dumps(data))
        with self.session() as (tools,call):
            self.assertEqual(tools,self.BASE|{'preview_profile','create_task','review'})
            call('assess','set --allow-assess')
        self.cli('grant','set','--allow-assess')
        with self.session() as (tools,call):
            self.assertEqual(tools,self.BASE|{'preview_profile','create_task','assess'})
            call('review','set --allow-review')
        self.file.write_text(json.dumps(dict(data,allow_assess=1)))
        with self.session(warning=True) as (tools,_):
            self.assertEqual(tools,self.BASE)

    BASE = {'list_tasks','task_info','list_items','item','sources'}

    def setUp(self):
        temp = testenv.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = Path(temp.name)
        # verify.py puts HOME below the checkout. Use a separate installation
        # so the fixture state stays outside the running plugin even in CI.
        self.install = self.package('操作 目录')
        self.command = [sys.executable,'-ISB',str(self.install/'run.py')]
        self.folder = testenv.user_state(self.home)
        self.file = self.folder/'plugin-grants.json'
        self.env = testenv.child_env(self.home)
        if not testenv.WINDOWS:
            self.env['PATH'] = temp.name
            (self.home/'python3').symlink_to(sys.executable)

    def cli(self,*args,fail=False):
        p = subprocess.run(self.command+list(args),cwd=self.home,env=self.env,capture_output=True,timeout=8)
        self.assertEqual(bool(p.returncode),fail,p.stderr)
        return p.stderr if fail else json.loads(p.stdout)

    @contextmanager
    def session(self,cmd=None,warning=False):
        with subprocess.Popen(cmd or self.command+['plugin'],cwd=self.home,env=self.env,
                              stdin=subprocess.PIPE,stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE,bufsize=0) as p:
            def rpc(method,**params):
                msg = dict(jsonrpc='2.0',method=method,params=params)
                if method != 'notifications/initialized':
                    msg['id']=1
                p.stdin.write((json.dumps(msg)+'\n').encode())
                if 'id' in msg:
                    self.assertTrue(testenv.pipe_ready(p.stdout,8))
                    raw = p.stdout.readline()
                    self.assertNotIn(b'synthetic-basis',raw)
                    self.assertNotIn(str(self.home).encode(),raw)
                    return json.loads(raw)
            def call(name,deny='',**args):
                reply = rpc('tools/call',name=name,arguments=args)
                if deny:
                    self.assertIn('grant '+deny,reply['error']['data']['expected'])
                    self.assertIn('reconnect',str(reply))
                    return
                self.assertFalse(reply['result']['isError'],reply)
                return json.loads(reply['result']['content'][0]['text'])
            try:
                rpc('initialize',protocolVersion=mcp.LEGACY[0],capabilities={},
                    clientInfo=dict(name='fixture',version='1'))['result']
                rpc('notifications/initialized')
                tools = {t['name'] for t in rpc('tools/list')['result']['tools']}
                yield tools,call
            finally:
                p.stdin.close()
                self.assertEqual(p.wait(timeout=8),0)
                log = p.stderr.read()
                if warning:
                    self.assertIn(b'Read-only',log)
                else:
                    self.assertEqual(log,b'')

    def test_plugin_custom_task(self):
        command = self.command[:-1]+[str(self.install/'plugin.py'),'plugin']
        options = dict(business='signs',topics=['店招','shop sign','간판'])
        with self.session(command) as (tools,call):
            self.assertEqual(len(tools),7)
            plan = call('preview_profile',samples=['店招多少钱','We provide shop sign design','간판 견적'],**options)
            self.assertFalse(self.folder.exists())
            self.assertEqual(call('create_task',task='shop',plan_id=plan['plan_id'],**options)['total'],0)
            call('preview_import','set --import-basis')
            call('review','set --allow-review')
            call('assess','set --allow-assess')
            call('export_approved','set --allow-export')
        self.assertFalse(self.file.exists())
        self.assertNotIn('店招多少钱'.encode(),(self.folder/'local.sqlite').read_bytes())
        self.cli('grant','set','--import-basis','synthetic','--allow-assess','--allow-review')
        with self.session(command) as (_,call):
            args = dict(task='shop',items=[row('간판 견적')])
            plan = call('preview_import',**args)
            call('confirm_import',plan_id=plan['plan_id'],**args)
            call('assess',task='shop',items=[dict(id=1,category='customer',reason='견적 요청',expected=0)])
            call('review',task='shop',id=1,status='approved',expected='pending')
            item = call('item',task='shop',id=1)
            self.assertEqual((item['assessment']['category'],item['status']),('customer','approved'))

    def test_shared_state(self):
        self.env['XDG_DATA_HOME']='relative'
        self.cli('--state','other','--user-state','tasks',fail=True)
        self.cli('--state','other','grant','show',fail=True)
        self.assertEqual(self.cli('grant','show'),{})
        with self.session() as (tools,call):
            self.assertEqual(tools,self.BASE|{'preview_profile','create_task'})
            self.assertEqual(call('list_tasks')['tasks'],[])
            call('review','set --allow-review')
            self.assertFalse(self.folder.exists())
            call('create_task',task='one',business='geo')
        self.assertEqual(testenv.mode(self.folder),0o700)
        self.assertEqual(self.cli('--user-state','tasks'),['one'])
        key = 'LOCALAPPDATA' if testenv.WINDOWS else 'XDG_DATA_HOME'
        self.env[key]=str(self.home/'other')
        dest = self.home/'other/rune'
        testenv.mkdir(dest)
        self.cli('--state',str(self.folder),'snapshot',str(dest))
        self.assertEqual(self.cli('--user-state','tasks'),['one'])
        self.cli('--state',str(self.folder),'snapshot',str(dest),fail=True)
        self.env['PLUGIN_DATA']=self.env[key]
        self.assertIn(b'unsafe_user_state',self.cli('plugin',fail=True))
        del self.env['PLUGIN_DATA']
        self.env[key]=str(self.install)
        self.assertIn(b'unsafe_user_state',self.cli('plugin',fail=True))

    def test_home(self):
        if testenv.WINDOWS:
            for base in ('', 'relative', str(self.home/'absent')):
                self.env['LOCALAPPDATA']=base
                self.assertIn(b'LOCALAPPDATA',self.cli('plugin',fail=True))
            return
        for home in ('','relative',None,str(self.home)):
            if home is None:
                del self.env['HOME']
            else:
                self.env['HOME']=home
            self.home.chmod(0o500)
            try:
                self.assertIn(b'HOME',self.cli('plugin',fail=True))
            finally:
                self.home.chmod(0o700)

    def test_grant(self):
        for bad in (['--operator','session-bad'],['--allow-export-context'],
                    ['--selection-basis','02-123-4567'],['--import-basis=-option']):
            self.cli('grant','set',*bad,fail=True)
        self.assertFalse(self.folder.exists())
        self.cli('grant','set','--operator','tester','--allow-review','--allow-export',
                 '--allow-export-context','--import-basis','synthetic-basis','--selection-basis','fixture')
        self.assertEqual(testenv.mode(self.file),0o600)
        self.assertEqual(self.cli('grant','show')['operator'],'tester')
        with self.session(self.command+['--user-state','mcp']) as (tools,_):
            self.assertEqual(tools,self.BASE)
        with self.session() as (tools,call):
            self.assertEqual(tools,self.BASE|{'preview_profile','create_task','preview_import','confirm_import',
                                             'review','add_selection','export_approved'})
            call('create_task',task='one',business='geo')
            args=dict(task='one',items=[row('sample')])
            plan=call('preview_import',**args)
            call('confirm_import',plan_id=plan['plan_id'],**args)
            call('item',task='one',id=1)
        self.cli('grant','set','--allow-export')
        with self.session() as (tools,call):
            self.assertEqual(tools,self.BASE|{'preview_profile','create_task','export_approved'})
            call('export_approved','set --allow-export --allow-export-context',task='one',include_context=True)
        self.cli('grant','revoke')
        self.assertFalse(self.file.exists())
        with self.session() as (tools,_):
            self.assertEqual(tools,self.BASE|{'preview_profile','create_task'})

    def test_invalid_grants(self):
        self.cli('grant','set','--allow-review')
        data = self.cli('grant','show')
        for raw in ['{','[]','{}','{"allow_review":false,'+json.dumps(data)[1:],
                    json.dumps(data)+' '*4096, *(json.dumps(dict(data,**patch)) for patch in
                    [dict(extra=True),dict(allow_review=1),dict(operator='session-abc'),
                     dict(import_basis='-bad'),dict(selection_basis=None),dict(allow_export_context=True)])]:
            self.file.write_text(raw)
            with self.session(warning=True) as (tools,call):
                self.assertEqual(tools,self.BASE)
                call('create_task','revoke')
        self.file.write_text(json.dumps(data))
        testenv.share(self.file)
        with self.session(warning=True) as (tools,_):
            self.assertEqual(tools,self.BASE)
        testenv.share(self.file,False)
        target = self.file.rename(self.folder/'copy')
        self.file.symlink_to(target)
        with self.session(warning=True) as (tools,_):
            self.assertEqual(tools,self.BASE)
        self.cli('grant','revoke')
        self.assertTrue(target.is_file())


    def package(self,name):
        root = self.home/name
        root.mkdir()
        for path in ('plugin.py','run.py','profiles.json','plugin.json','mcp.json','mcp_config.json'):
            shutil.copyfile(ROOT/path,root/path)
        for directory in ('app','.claude-plugin','.agents/plugins','skills'):
            shutil.copytree(ROOT/directory,root/directory,ignore=shutil.ignore_patterns('__pycache__'))
        return root

    def launch(self,root,path):
        server = json.loads((root/path).read_text('utf-8'))['mcpServers']['rune']
        var = '${CLAUDE_PLUGIN_ROOT}' if path.startswith('.claude') else '${PLUGIN_ROOT}'
        self.assertEqual(server['command'],'python3')
        self.assertEqual(server['args'],['-I','-S','-B',var+'/plugin.py','plugin'])
        return [sys.executable if testenv.WINDOWS else server['command']]+[a.replace(var,str(root)) for a in server['args']]

    def test_manifests(self):
        import notice
        root=self.package('安装 版本')
        for path in ('plugin.json','.claude-plugin/plugin.json'):
            manifest=json.loads((root/path).read_text('utf-8'))
            self.assertEqual(manifest['version'],notice.VERSION)
            self.assertEqual(manifest['license'],notice.SPDX)
            self.assertEqual(manifest['name'],'rune')
            self.assertNotIn('hooks',manifest)
            self.assertEqual(manifest['author'],dict(name='Eric-s-dev'))
        for path in ('.claude-plugin/marketplace.json','.agents/plugins/marketplace.json'):
            market=json.loads((root/path).read_text('utf-8'))
            self.assertEqual(market['name'],'rune-local')
            entry,=market['plugins']
            self.assertEqual(entry['name'],'rune')
            self.assertEqual(entry['source'],'./' if path.startswith('.claude') else dict(source='local',path='./'))
        self.assertTrue((root/'skills/local-review/SKILL.md').is_file())
        for i,path in enumerate(('.claude-plugin/plugin.json','mcp.json','mcp_config.json')):
            with self.session(self.launch(root,path)) as (tools,call):
                self.assertEqual(tools,self.BASE|{'preview_profile','create_task'})
                self.assertEqual(len(call('list_tasks')['tasks']),i)
                call('create_task',task='test'+str(i),business='geo')
        upgrade=self.package('升级 版本')
        shutil.rmtree(root)
        with self.session(self.launch(upgrade,'mcp.json')) as (_,call):
            self.assertEqual(call('list_tasks')['tasks'],['test0','test1','test2'])
        shutil.rmtree(upgrade)
        self.assertEqual(len(self.cli('--user-state','tasks')),3)

    def test_parallel_hosts(self):
        root=self.package('并发 测试')
        with self.session(self.launch(root,'mcp.json')) as (_,first), \
                self.session(self.launch(root,'.claude-plugin/plugin.json')) as (_,second):
            first('create_task',task='start',business='geo')
            self.assertEqual(second('list_tasks')['tasks'],['start'])
            def write(call,name):
                for i in range(4):
                    task=name+str(i)
                    call('create_task',task=task,business='geo')
                    self.assertIn(task,call('list_tasks')['tasks'])
            with ThreadPoolExecutor(max_workers=2) as pool:
                list(pool.map(write,[first,second],['a','b']))
            self.assertEqual(first('list_tasks'),second('list_tasks'))
            self.assertEqual(len(first('list_tasks')['tasks']),9)

    def test_bootstrap(self):
        import ast
        path=ROOT/'plugin.py'
        ast.parse(path.read_text('utf-8'),feature_version=(3,6))
        for patch,expected in [('sys.version_info=(3,8)',b'Python 3.9'),
                               ("sys.modules['sqlite3']=None",b'SQLite')]:
            result=subprocess.run([sys.executable,'-ISB','-c',
                'import sys,runpy;'+patch+';runpy.run_path(sys.argv[1])',str(path)],
                cwd=self.home,env=self.env,capture_output=True,timeout=8)
            self.assertNotEqual(result.returncode,0)
            self.assertIn(expected,result.stderr)
            self.assertNotIn(b'Traceback',result.stderr)


def sample_counts():
    """Count true inquiries on the default list, all misses, and unrelated default hits."""
    with (ROOT/'examples/keyword-review.csv').open(encoding='utf-8',newline='') as stream:
        samples=list(csv.DictReader(stream))
    results={}
    for business in ('geo','logistics'):
        data=[r for r in samples if r['business']==business]
        db=core.database(':memory:')
        try:
            core.create(db,business,core.task_config(PROFILES,business))
            rows=[dict(row(r['text'],str(i)),language=r['language']) for i,r in enumerate(data)]
            core.ingest(db,business,rows,'json','synthetic')
            page=core.search(db,business)
            hits={int(r['source_id']) for r in page['items']}
            missed={int(r['source_id']) for r in core.search(db,business,status='unmatched')['items']}
            inquiries={i for i,r in enumerate(data) if r['inquiry']=='yes'}
            if not inquiries <= hits | missed:
                raise AssertionError('A synthetic inquiry was dropped')
            results[business]={'保留':len(hits & inquiries),'待确认':len(missed),'误收':len(hits-inquiries)}
        finally:
            db.close()
    return results


class Keywords(unittest.TestCase):
    def test_synthetic_counts(self):
        self.assertEqual(sample_counts(),{'geo':{'保留':2,'待确认':3,'误收':0},
                                          'logistics':{'保留':3,'待确认':2,'误收':0}})


if __name__ == "__main__":
    if sys.argv[1:]==['--sample']:
        print(core.dumps(sample_counts()))
    else:
        unittest.main()
