"""Synthetic privacy, operator and retention checks. No customer database or network."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
sys.path.insert(0, str(ROOT/'app'))
import core
import intake
import mcp
import exports
import support

PROFILES = core.decode((ROOT/'profiles.json').read_text(encoding='utf-8'))
ITEM = dict(platform='fixture', source_id='fake-1', text='GEO quote synthetic-payload',
            alias='synthetic-alias', bio='synthetic-signature', author_ref='synthetic_ref')
FORM = dict(submission_ref='form_a', permission='allowed', service_request='GEO synthetic-payload')
STOP = dict(submission_ref='form_a', permission='withdrawn')
CLI = [sys.executable, '-I', '-B', '-S', str(ROOT/'run.py')]


class Lifecycle(unittest.TestCase):
    def test_delete_files(self):
        import ledger
        with testenv.TemporaryDirectory(dir=ROOT) as tmp:
            path = Path(tmp)/'local.sqlite'
            db = core.database(path)
            self.addCleanup(db.close)
            path.chmod(0o600)
            db.execute('PRAGMA journal_mode=WAL')
            ledger.bind(db,'owner','cli')
            core.create(db,'drop',core.task_config(PROFILES,'geo'))
            core.ingest(db,'drop',[ITEM],'json','private-basis')
            core.review(db,'drop',[1],'approved','private-review-note')
            def command(*extra):
                return json.loads(subprocess.check_output(CLI+['--state',tmp,'--operator','owner',
                    'delete-task','drop',*extra],timeout=15))
            plan = command()
            self.assertEqual(plan['reviews'],1)
            self.assertTrue(command('--apply',plan['plan_id'],'--confirm-erase')['deleted'])
            for f in Path(tmp).iterdir():
                for token in (b'synthetic-payload',b'private-review-note',b'private-basis'):
                    self.assertNotIn(token,f.read_bytes(),str(f))
            core.create(db,'drop',core.task_config(PROFILES,'geo'))
            core.ingest(db,'drop',[ITEM],'json','new-basis')
            self.assertEqual(core.search(db,'drop')['items'][0]['id'],2)
            db.close()

    def test_delete_task(self):
        import ledger, lifecycle, follow
        self.form(FORM)
        self.add()
        self.ticket(1)
        db = self.db
        args = db,'demo'
        pin = mcp.Server(*args,writable=True)
        core.review(*args,[1,2,3],'approved','unique-review')
        follow.save(*args,[dict(id=2,expected=0,status='won',note='unique-follow')])
        exports.new_batch(*args)
        ledger.bind(db,'owner','mcp')
        with self.assertRaisesRegex(core.Problem,'local_operator'):
            lifecycle.delete_task(*args)
        ledger.bind(db,'owner','cli')
        plan = lifecycle.delete_task(*args)
        self.form(STOP)
        with self.assertRaisesRegex(core.Problem,'plan_changed'):
            lifecycle.delete_task(*args,expected=plan['plan_id'],confirm=True)
        plan = lifecycle.delete_task(*args)
        self.assertEqual(plan['holds'],1)
        with self.assertRaisesRegex(core.Problem,'confirm_holds') as err:
            lifecycle.delete_task(*args,expected=plan['plan_id'],confirm=True)
        self.assertIn('re-import',core.error_detail(err.exception)['hint'])
        self.assertNotIn('re-import',core.error_detail(core.Problem('confirm_holds_required')).get('hint',''))
        lifecycle.delete_task(*args,expected=plan['plan_id'],confirm=True,confirm_holds=True)
        for word in ('synthetic-payload','unique-review','unique-follow','private-synthetic-basis'):
            self.assertNotIn(word,str(list(db.iterdump())))
        core.details(db,'other')
        core.create(*args,core.task_config(PROFILES,'geo'))
        self.add()
        with self.assertRaisesRegex(core.Problem,'task_changed_reconnect'):
            pin.invoke('review',dict(id=1,expected='pending',status='approved'))
        self.assertEqual(core.details(*args)['counts']['pending'],1)

    def test_follow_lifecycle(self):
        import follow, ledger, lifecycle
        db = self.db
        ledger.bind(db,'owner','cli')
        self.ticket(1)
        self.form(FORM)
        self.add()
        core.review(db,'demo',[1,2,3],'approved')
        items = [dict(id=i,status='won',expected=0,note='synthetic outcome') for i in (1,2,3)]
        follow.save(db,'demo',items)
        batch = exports.new_batch(db,'demo')['batch']
        self.ticket(2)
        core.review(db,'demo',[4],'approved')
        self.assertEqual(core.get(db,'demo',4)['follow']['version'],0)
        self.form(STOP)
        with db:
            db.execute("UPDATE leads SET observed='2020-01-01' WHERE id=3")
        policy = lifecycle.retention(db,'demo',days=1)
        lifecycle.retention(db,'demo',days=1,expected=policy['plan_id'])
        self.assertEqual(core.details(db,'demo')['follow_counts']['won'],0)
        self.assertEqual(exports.replay(db,'demo',batch)['skipped'],3)
        for ref in ('form_a',ITEM['source_id']):
            self.assertEqual(core.search(db,'demo',source_id=ref)['total'],0)
        for item in items:
            with self.assertRaisesRegex(core.Problem,'not_found'):
                follow.save(db,'demo',[dict(item,expected=1)])
        for mode,kwargs in [('withdrawn',{}),('expired',{}),('id',dict(ident=1))]:
            plan = lifecycle.purge(db,'demo',mode,**kwargs)
            self.assertEqual(plan['followups'],1)
            with db:
                db.execute("UPDATE followups SET version=version+1")
            with self.assertRaisesRegex(core.Problem,'plan_changed'):
                lifecycle.purge(db,'demo',mode,expected=plan['plan_id'],confirm=True,**kwargs)
            plan = lifecycle.purge(db,'demo',mode,**kwargs)
            lifecycle.purge(db,'demo',mode,expected=plan['plan_id'],confirm=True,**kwargs)
        self.assertNotIn('synthetic outcome',str(list(db.iterdump())))

    def test_assessment_is_bound_to_visible_version(self):
        import assessment, ledger, lifecycle
        ledger.bind(self.db,'owner','cli')
        self.ticket(1)
        self.form(FORM)
        a=dict(id=1,category='customer',reason='synthetic reason',expected=0)
        assessment.save(self.db,'demo',[a,dict(a,id=2)])
        self.ticket(2)
        self.assertIsNone(core.get(self.db,'demo',3)['assessment'])
        self.form(STOP)
        for ident in (1,2):
            with self.assertRaisesRegex(core.Problem,'not_found'):
                assessment.save(self.db,'demo',[dict(a,id=ident,expected=1)])
        for mode,opts in [('withdrawn',{}),('id',dict(ident=1))]:
            args=self.db,'demo',mode
            plan=lifecycle.purge(*args,**opts)
            lifecycle.purge(*args,**opts,expected=plan['plan_id'],confirm=True)
        self.assertNotIn(a['reason'],str(list(self.db.iterdump())))

    def setUp(self):
        self.db = core.database(':memory:')
        self.addCleanup(self.db.close)
        for task in ('demo','other'):
            core.create(self.db,task,core.task_config(PROFILES,'geo'))

    def form(self, *items):
        args = self.db, 'demo', 'inbox', 'private-synthetic-basis', core.dumps(items), 'json'
        return intake.process(*args, expected=intake.process(*args)['plan_id'], confirm_holds=True)

    def add(self, *items, task='demo'):
        return core.ingest(self.db,task,list(items) or [ITEM],'json','private-synthetic-basis')

    def test_snapshot_plans_and_review_content(self):
        import ledger, lifecycle, storage
        from contextlib import ExitStack, closing
        self.add()
        self.form(FORM)
        with ExitStack() as stack:
            def copy():
                folder = Path(stack.enter_context(testenv.TemporaryDirectory(dir=ROOT)))
                path = storage.database_path(folder)
                db = stack.enter_context(closing(core.database(path)))
                self.db.backup(db)
                path.chmod(0o600)
                ledger.bind(db,'owner','cli')
                return db

            a,b = copy(),copy()
            for db in (a,b):
                core.review(db,'demo',[1],'approved','original')
            tickets = support.Batch(core.dumps([dict(ticket_ref='abc',permission='withdrawn')]),'json')
            operations = [
                lambda d: lifecycle.retention(d,'demo',days=7),
                lambda d: core.checked_import(d,'demo',[ITEM],'json','demo',strip_query=True),
                lambda d: intake.process(d,'demo','inbox','demo',core.dumps([STOP]),'json'),
                lambda d: tickets.run(d,'demo','desk','demo')]
            for operation in operations:
                with self.subTest(operation=operation):
                    self.assertNotEqual(operation(a)['plan_id'],operation(b)['plan_id'])

            def purge(db,expected=None):
                return lifecycle.purge(db,'demo','id',ident=1,expected=expected,confirm=expected is not None)
            original = purge(b)['plan_id']
            with b:
                b.execute("UPDATE history SET note='independent' WHERE lead=1")
            local = purge(b)['plan_id']
            self.assertNotEqual(original,local)
            for token in (original,purge(a)['plan_id']):
                with self.assertRaisesRegex(core.Problem,'plan_changed'):
                    purge(b,token)
                self.assertEqual(core.get(b,'demo',1)['history'][0]['note'],'independent')
            self.assertEqual(purge(b,local)['erased'],1)

    def test_audit_is_transactional_minimal_and_task_bound(self):
        import ledger
        ledger.bind(self.db,'desk-a','desk')
        self.form(FORM)
        with self.assertRaisesRegex(core.Problem, 'missing_or_stale'):
            core.review(self.db,'demo',[1,9],'approved','private-note')
        ledger.bind(self.db,'worker-b','mcp')
        server = mcp.Server(self.db,'demo',writable=True)
        server.invoke('review',dict(id=1,status='approved',expected='pending',note='private-note'))
        ledger.bind(self.db,'owner','cli')
        self.form(STOP)
        rows = ledger.events(self.db,'demo')
        reviews = [r for r in rows if r['action']=='review']
        self.assertEqual(len(reviews),1)
        self.assertEqual((reviews[0]['operator'],reviews[0]['via'],reviews[0]['lead'],
                          reviews[0]['previous'],reviews[0]['current']),
                         ('worker-b','mcp',1,'pending','approved'))
        self.assertTrue(any(r['operator']=='desk-a' and r['action']=='add' for r in rows))
        self.assertTrue(any(r['operator']=='owner' and r['action']=='intake_hold' for r in rows))
        self.assertEqual(ledger.events(self.db,'demo',after=rows[0]['id'],limit=1),rows[1:2])
        self.assertFalse(any(r['lead'] for r in ledger.events(self.db,'other')))
        for secret in ('private-note','private-synthetic-basis','form_a','synthetic-payload'):
            self.assertNotIn(secret,core.dumps(rows))
        for val in ('', 'name@host.test', ' spaces ', '姓名', 'a'*41):
            with self.assertRaises(core.Problem):
                ledger.bind(self.db,val,'cli')
        self.assertFalse({'audit','purge','retention'} & set(server.tools))


    def test_withdrawal_purges_all_versions_without_erasing_the_hold(self):
        import ledger
        ledger.bind(self.db,'review-a','cli')
        self.form(FORM,dict(FORM,service_request='GEO second-synthetic-payload'))
        core.review(self.db,'demo',[1],'approved','private-note')
        self.form(STOP)
        self.assertEqual(core.search(self.db,'demo')['total'],0)
        self.assertEqual(self.db.execute('SELECT count(*) FROM leads').fetchone()[0],2)
        import lifecycle
        plan = lifecycle.purge(self.db,'demo','withdrawn')
        self.assertEqual(plan['ids'],[1,2])
        self.assertNotIn('payload',core.dumps(plan))
        with self.assertRaisesRegex(core.Problem,'confirm_erase_required'):
            lifecycle.purge(self.db,'demo','withdrawn',expected=plan['plan_id'])
        ledger.bind(self.db,'review-b','cli')
        with self.assertRaisesRegex(core.Problem,'plan_changed'):
            lifecycle.purge(self.db,'demo','withdrawn',expected=plan['plan_id'],confirm=True)
        ledger.bind(self.db,'review-a','cli')
        result = lifecycle.purge(self.db,'demo','withdrawn',expected=plan['plan_id'],confirm=True)
        self.assertEqual(result['erased'],2)
        for table in ('leads','history','intake_keys'):
            self.assertEqual(self.db.execute('SELECT count(*) FROM '+table).fetchone()[0],0)
        dump = '\n'.join(self.db.iterdump())
        for secret in ('private-note','private-synthetic-basis','synthetic-payload','form_a'):
            self.assertNotIn(secret,dump)
        self.assertEqual(self.form(FORM)['filtered'],{'withheld':1})
        self.add()
        self.assertEqual(core.get(self.db,'demo',3)['id'],3)
        self.assertEqual([r['lead'] for r in ledger.events(self.db,'demo') if r['action']=='erase'],[1,2])


    def test_specific_erase_binds_state_preserves_cursors_and_denies_exact_replay(self):
        import ledger, lifecycle
        with self.assertRaisesRegex(core.Problem,'local_operator_required'):
            lifecycle.purge(self.db,'demo','id',ident=1)
        ledger.bind(self.db,'review-a','cli')
        self.add()
        self.add(task='other')
        old = lifecycle.purge(self.db,'demo','id',ident=1)
        core.review(self.db,'demo',[1],'approved')
        core.review(self.db,'demo',[1],'pending',expected='approved')
        with self.assertRaisesRegex(core.Problem,'plan_changed'):
            lifecycle.purge(self.db,'demo','id',ident=1,expected=old['plan_id'],confirm=True)
        plan = lifecycle.purge(self.db,'demo','id',ident=1)
        with self.assertRaisesRegex(core.Problem,'not_found'):
            lifecycle.purge(self.db,'demo','id',ident=2)
        self.db.execute("""CREATE TRIGGER fail_test BEFORE DELETE ON leads
                           BEGIN SELECT RAISE(ABORT,'synthetic_rollback'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            lifecycle.purge(self.db,'demo','id',ident=1,expected=plan['plan_id'],confirm=True)
        self.assertFalse(ledger.exists(self.db,'erased_leads'))
        self.assertEqual(len(core.get(self.db,'demo',1)['history']),2)
        self.db.execute('DROP TRIGGER fail_test')
        lifecycle.purge(self.db,'demo','id',ident=1,expected=plan['plan_id'],confirm=True)
        self.assertEqual(core.get(self.db,'other',2)['id'],2)
        args = self.db, 'demo', [ITEM], 'json', 'synthetic'
        preview = core.checked_import(*args)
        self.assertEqual(preview['rows'][0]['reason'],'erased')
        self.assertEqual(core.checked_import(*args,expected=preview['plan_id'])['added'],0)
        self.assertEqual(self.add()['filtered'],{'erased':1})
        self.add(dict(ITEM,source_id='fake-3'))
        self.assertEqual(core.search(self.db,'demo',order='arrival',after_id=1)['next_after_id'],3)

    def ticket(self, index):
        one = dict(ticket_ref='case_a',role='customer',permission='allowed',revision=str(index),
                   turn='1',message='GEO quote synthetic-turn-'+str(index))
        batch = support.Batch(core.dumps([one]),'json')
        args = self.db,'demo','inbox','synthetic'
        return batch.run(*args,expected=batch.run(*args)['plan_id'],confirm_updates=True)

    def test_manual_case_erase_covers_retired_revisions_and_stops_restore(self):
        import ledger, lifecycle
        ledger.bind(self.db,'owner','cli')
        self.ticket(1)
        self.ticket(2)
        self.assertFalse(lifecycle.purge(self.db,'demo','withdrawn')['ids'])
        plan = lifecycle.purge(self.db,'demo','id',ident=1)
        self.assertEqual(plan['ids'],[1,2])
        lifecycle.purge(self.db,'demo','id',ident=1,expected=plan['plan_id'],confirm=True)
        self.assertFalse(self.db.execute('SELECT 1 FROM support_cases').fetchone())
        self.assertFalse(self.db.execute('PRAGMA foreign_key_check').fetchall())
        self.assertEqual(self.ticket(3)['filtered'],{'withheld':1})
        self.assertNotIn('synthetic-turn-', '\n'.join(self.db.iterdump()))


    def test_retention_gates_all_readers_and_reviews_before_explicit_cleanup(self):
        import ledger, lifecycle
        ledger.bind(self.db,'owner','cli')
        self.add(ITEM,dict(ITEM,source_id='fake-2'))
        self.add(task='other')
        core.review(self.db,'demo',[1],'approved')
        with self.db:
            self.db.execute("UPDATE leads SET observed='2000-01-01T00:00:00.000000+00:00' WHERE id IN (1,3)")
        server = mcp.Server(self.db,'demo',writable=True,allow_export=True)
        self.assertEqual(server.invoke('item',{'id':1})['id'],1)
        self.assertEqual(exports.approved(self.db,'demo',{})['total'],1)
        plan = lifecycle.retention(self.db,'demo',days=30)
        self.assertEqual((plan['expired'],plan['approved_expired']),(1,1))
        self.assertEqual(core.details(self.db,'demo')['total'],2)
        self.assertFalse(ledger.exists(self.db,'retention'))
        lifecycle.retention(self.db,'demo',days=30,expected=plan['plan_id'])
        self.assertEqual(lifecycle.policy(self.db,'demo')['days'],30)
        self.assertEqual(core.details(self.db,'other')['total'],1)
        self.assertEqual(core.details(self.db,'demo')['total'],1)
        self.assertEqual(server.invoke('list_items',{})['total'],1)
        self.assertEqual(server.invoke('export_approved',{})['total'],0)
        with self.assertRaisesRegex(core.Problem,'not_found'):
            server.invoke('item',{'id':1})
        with self.assertRaisesRegex(core.Problem,'missing_or_stale'):
            core.review(self.db,'demo',[1],'pending',expected='approved')
        with self.assertRaisesRegex(core.Problem,'retention_extension'):
            lifecycle.retention(self.db,'demo',days=31)
        plan = lifecycle.purge(self.db,'demo','expired')
        self.assertEqual(plan['ids'],[1])
        self.assertEqual(self.db.execute('SELECT count(*) FROM leads').fetchone()[0],3)
        lifecycle.purge(self.db,'demo','expired',expected=plan['plan_id'],confirm=True)
        self.assertEqual(self.db.execute('SELECT count(*) FROM leads').fetchone()[0],2)
        for bad in (0,-1,True,3651,'30'):
            with self.assertRaises(core.Problem):
                lifecycle.retention(self.db,'demo',days=bad)
        with self.assertRaisesRegex(core.Problem,'retention_not_set'):
            lifecycle.purge(self.db,'other','expired')

    def test_expiring_a_prior_ticket_does_not_hide_its_new_version(self):
        import ledger, lifecycle
        ledger.bind(self.db,'review-a','cli')
        self.ticket(1)
        self.ticket(2)
        with self.db:
            self.db.execute("UPDATE leads SET observed='2000-01-01T00:00:00.000000+00:00' WHERE id=1")
        plan = lifecycle.retention(self.db,'demo',days=7)
        lifecycle.retention(self.db,'demo',days=7,expected=plan['plan_id'])
        old = lifecycle.purge(self.db,'demo','expired')
        self.assertEqual(old['ids'],[1])
        lifecycle.purge(self.db,'demo','expired',expected=old['plan_id'],confirm=True)
        self.assertEqual(core.get(self.db,'demo',2)['support']['revision'],2)
        self.assertEqual(self.ticket(1)['filtered'],{'stale_revision':1})
        with self.db:
            self.db.execute("UPDATE leads SET observed='2000-01-01T00:00:00.000000+00:00'")
        new = lifecycle.purge(self.db,'demo','expired')
        lifecycle.purge(self.db,'demo','expired',expected=new['plan_id'],confirm=True)
        self.assertEqual(self.ticket(2)['filtered'],{'stale_revision':1})
        self.assertEqual(self.ticket(3)['added'],1)


    def test_cli_preview_uses_store_read_only_and_plan_requires_explicit_operator(self):
        with testenv.TemporaryDirectory() as folder:
            def cmd(*args,error=None,data=''):
                p = subprocess.run([*CLI,'--state',folder,*args],text=True,encoding='utf-8',input=data,capture_output=True)
                if error:
                    self.assertEqual(p.returncode,2)
                    self.assertEqual(json.loads(p.stderr)['error'],error)
                    return
                self.assertEqual(p.returncode,0,p.stderr)
                return json.loads(p.stdout)
            op = ['--operator','agent-a']
            cmd(*op,'create','demo','geo')
            cmd(*op,'import','demo','-','--basis','synthetic',data=core.dumps([ITEM]))
            self.assertEqual(cmd('audit','demo')[-1]['operator'],'agent-a')
            self.assertEqual(cmd('list','demo')['total'],1)
            path = Path(folder)/'local.sqlite'
            before = path.read_bytes()
            self.assertIsNone(cmd('retention','demo')['days'])
            cmd('retention','demo','--days','12',error='local_operator_required')
            cmd(*op,'retention','demo','--apply','0'*64,error='days_required')
            preview = cmd(*op,'retention','demo','--days','12')
            erase = cmd(*op,'purge','demo','--id','1')
            self.assertEqual(erase['would_erase'],1)
            cmd(*op,'purge','demo','--id','1','--apply',erase['plan_id'],error='confirm_erase_required')
            self.assertEqual(before,path.read_bytes())
            cmd(*op,'retention','demo','--days','12','--apply',preview['plan_id'])
            self.assertEqual(cmd('retention','demo')['days'],12)
            self.assertEqual(cmd(*op,'purge','demo','--expired')['would_erase'],0)
            self.assertEqual(cmd(*op,'purge','demo','--withdrawn')['would_erase'],0)
            self.assertEqual(cmd('audit','demo')[-1]['action'],'retention')

    def test_cli_erase_path_only_on_in_memory_synthetic_store(self):
        import ledger
        sys.path.insert(0,str(ROOT))
        import run
        ledger.bind(self.db,'owner','cli')
        self.add()
        argv = ['--operator','owner','purge','demo','--id','1']
        preview = run.execute(self.db,run.parser().parse_args(argv))
        args = run.parser().parse_args(argv+['--apply',preview['plan_id'],'--confirm-erase'])
        self.assertEqual(run.execute(self.db,args)['erased'],1)
        self.assertEqual(core.search(self.db,'demo')['total'],0)


    def test_bounded_sweeps_preserve_ids_and_version_watermarks(self):
        import ledger, lifecycle
        ledger.bind(self.db,'owner','cli')
        self.add(*(dict(ITEM,source_id='fixture-'+str(i)) for i in range(500)))
        self.add()
        with self.db:
            self.db.execute("UPDATE leads SET observed='2000-01-01T00:00:00.000000+00:00'")
        policy = lifecycle.retention(self.db,'demo',days=30)
        lifecycle.retention(self.db,'demo',days=30,expected=policy['plan_id'])
        for n,more in ((500,True),(1,False)):
            plan = lifecycle.purge(self.db,'demo','expired')
            self.assertEqual((plan['would_erase'],plan['more']),(n,more))
            lifecycle.purge(self.db,'demo','expired',expected=plan['plan_id'],confirm=True)
        self.assertEqual(lifecycle.policy(self.db,'demo')['expired'],0)
        self.add(dict(ITEM,source_id='unique'))
        self.assertEqual(core.get(self.db,'demo',502)['status'],'pending')
        self.assertEqual(len(ledger.events(self.db,'demo',limit=500)),500)

    def test_legacy_store_is_not_migrated_by_reads(self):
        import ledger, lifecycle
        self.db.execute('DROP TABLE audit_events')
        self.db.execute('PRAGMA query_only=ON')
        self.assertEqual(ledger.events(self.db,'demo'),[])
        self.assertIsNone(lifecycle.policy(self.db,'demo')['days'])
        ledger.bind(self.db,'owner','cli')
        self.assertFalse(lifecycle.purge(self.db,'demo','withdrawn')['ids'])
        self.assertFalse(ledger.exists(self.db,'audit_events'))
        self.db.execute('PRAGMA query_only=OFF')
        self.add()
        self.assertEqual(ledger.events(self.db,'demo')[0]['action'],'add')
        self.assertTrue(ledger.exists(self.db,'audit_events'))


    def test_minimal_evidence_surfaces_and_private_operator_notes(self):
        import views
        self.add()
        core.review(self.db,'demo',[1],'approved','private-review-note')
        server = mcp.Server(self.db,'demo',allow_export=True)
        item = core.get(self.db,'demo',1)
        self.assertEqual(item['history'][0]['note'],'private-review-note')
        local = core.search(self.db,'demo',alias='synthetic',bio='signature',author_ref='synthetic_ref')
        self.assertEqual(local['total'],1)
        agent = [server.call(dict(name=name,arguments=args)) for name,args in
                 [('item',dict(id=1)),('list_items',{}),('export_approved',{})]]
        for secret in ('private-review-note','private-synthetic-basis'):
            self.assertNotIn(secret,core.dumps(agent))
        for output in (core.dumps(local),core.dumps(agent),core.dumps(item),
                       views.render(self.db,'demo',{'id':'1'},'synthetic','',False),
                       core.dumps(exports.approved(self.db,'demo',{}))):
            for key in ('alias','bio','author_ref'):
                self.assertNotIn(ITEM[key],output)
        for name in ('list_items','export_approved'):
            for key in ('alias','bio','author_ref'):
                with self.assertRaises(mcp.Fault):
                    server.call(dict(name=name,arguments={key:'synthetic'}))
        self.assertEqual(exports.approved(self.db,'demo',{})['items'][0]['evidence_sha256'],
                         core.digest(item['evidence']))


    def test_unknown_regions_are_explicit_and_opt_in_without_guessing(self):
        import views
        cases = [dict(ITEM,source_id=str(n),region=region) for n,region in
                 enumerate(('', 'unknown','IP未知','미상','N/A','KR','US'))]
        core.create(self.db,'strict',core.task_config(PROFILES,'geo',['KR']))
        preview = core.checked_import(self.db,'strict',cases,'json','synthetic')
        self.assertEqual(preview['filtered'],{'region_unknown':5,'region':1})
        self.assertEqual(preview['rows'][0]['reason'],'region_unknown')
        self.assertEqual(preview['would_add'],1)
        cfg = core.task_config(PROFILES,'geo',['KR'],include_unknown_region=True)
        core.create(self.db,'open',cfg)
        result = self.add(*cases,task='open')
        self.assertEqual(result['filtered'],{'region':1})
        self.assertEqual(result['added'],6)
        self.assertEqual(core.search(self.db,'open',region='KR')['total'],1)
        self.assertNotIn('region',core.get(self.db,'open',1)['evidence'])
        for ui in ('zh','en','ko'):
            labels = views.labels(ui)
            self.assertIn(labels['unknown_included'],views.rules_panel(labels,cfg))
            self.assertTrue(labels['plan_region_unknown'] and labels['plan_erased'])
        with self.assertRaisesRegex(core.Problem,'region_filter_required'):
            core.task_config(PROFILES,'geo',include_unknown_region=True)


    def test_query_cleanup_is_opt_in_bounded_and_plan_bound(self):
        import selection
        path = 'https://example.invalid/watch'
        row = dict(ITEM,url=path+'?v=fake-1&utm_source=campaign-a')
        args = self.db,'demo',[row],'json','synthetic'
        with self.assertRaisesRegex(core.Problem,'unsafe_url'):
            core.checked_import(*args)
        with self.assertRaisesRegex(core.Problem,'unsafe_url'):
            selection.url(row['url'])
        plan = core.checked_import(*args,strip_query=True)
        self.assertTrue(plan['rows'][0]['query_stripped'])
        self.assertEqual(plan['query_stripped'],1)
        self.assertNotIn('campaign-a',core.dumps(plan))
        row['url'] = row['url'].replace('campaign-a','campaign-b')
        with self.assertRaisesRegex(core.Problem,'plan_changed'):
            core.checked_import(*args,strip_query=True,expected=plan['plan_id'])
        row['url'] = row['url'].replace('campaign-b','campaign-a')
        result = core.checked_import(*args,strip_query=True,expected=plan['plan_id'])
        self.assertEqual(result['added'],1)
        self.assertEqual(core.get(self.db,'demo',1)['evidence']['url'],path)
        self.assertNotIn('campaign-a','\n'.join(self.db.iterdump()))
        self.assertEqual(core.checked_import(*args,strip_query=True)['duplicates'],1)
        csv = 'platform,source_id,text,url\nfixture,s1,GEO quote,https://example.invalid/article?id=s1'
        report = core.checked_import(self.db,'demo',core.parse(csv,'csv'),'csv','synthetic',strip_query=True)
        self.assertEqual(report['query_stripped'],1)

    def test_credentials_redirects_and_ambiguous_queries_stay_rejected(self):
        url = 'https://example.invalid/story?'
        examples = ['','v=other','id=fake-1&v=fake-1','id=fake-1&id=fake-1','id=fake-1#part',
                    'utm_source=a&utm_source=b','utm_source=a%23','u=example','access_token=x',
                    'utm_source=red%26id%3D123','next=/login','id=fake-1;redirect=x','utm_medium=x+y',
                    'utm_campaign='+'a'*70,'utm_term=a@b.test','utm_source=','ID=fake-1']
        for value in [url+tail for tail in examples]+['https://example.invalid/login?id=fake-1',
                        'https://u@example.invalid/view?id=fake-1','http://example.invalid/p?id=fake-1']:
            with self.subTest(value=value),self.assertRaisesRegex(core.Problem,'row_1:unsafe_url'):
                core.checked_import(self.db,'demo',[dict(ITEM,url=value)],'json','synthetic',strip_query=True)
        with self.assertRaisesRegex(core.Problem,'query_source_id_required'):
            core.checked_import(self.db,'demo',[dict(ITEM,source_id='',url=url+'id=1')],
                                'json','synthetic',strip_query=True)
        self.assertFalse(self.db.execute('SELECT 1 FROM leads').fetchone())


    def test_minimized_cli_workflow(self):
        with testenv.TemporaryDirectory() as folder:
            def command(*args,data='',error=None):
                p = subprocess.run([*CLI,'--state',folder,*args],text=True,encoding='utf-8',input=data,capture_output=True)
                if error:
                    self.assertEqual((p.returncode,json.loads(p.stderr)['error']),(2,error))
                    return
                self.assertEqual(p.returncode,0,p.stderr)
                return json.loads(p.stdout)
            command('create','demo','geo','--region','KR','--include-unknown-region',
                    '--alias-block','private-alias-term')
            opts = ('import','demo','-','--basis','synthetic','--strip-query')
            data = core.dumps([dict(ITEM,url='https://example.invalid/a?id=fake-1&utm_source=trial')])
            command(*opts,data=data,error='preview_required')
            plan = command(*opts,'--dry-run',data=data)
            self.assertEqual(plan['would_add'],1)
            self.assertEqual(command(*opts,'--expect-plan',plan['plan_id'],data=data)['query_stripped'],1)
            view = command('show','demo','1')
            self.assertEqual(view['evidence']['url'],'https://example.invalid/a')
            for k in ('alias','bio','author_ref'):
                self.assertNotIn(k,view['evidence'])
            import storage
            db = storage.open_existing(Path(folder),readonly=True)
            try:
                self.assertNotIn('private-alias-term',core.dumps(mcp.Server(db,'demo').invoke('task_info',{})))
            finally:
                db.close()


    def test_ephemeral_mcp_session_never_opens_user_state(self):
        requests = [dict(jsonrpc='2.0',id=1,method='initialize',params=dict(
                        protocolVersion='2025-11-25',capabilities={},clientInfo=dict(name='test',version='1'))),
                    dict(jsonrpc='2.0',method='notifications/initialized')]
        selected = dict(platform='fixture',url='https://example.invalid/title',text='GEO quote')
        for rid,(name,args) in enumerate([('add_selection',selected),('list_items',{}),('item',dict(id=1))],2):
            requests.append(dict(jsonrpc='2.0',id=rid,method='tools/call',params=dict(name=name,arguments=args)))
        def launch(folder,entries,extra=()):
            return subprocess.run([*CLI,'--state',folder,'mcp','trial','--ephemeral','geo',
                                  '--selection-basis','synthetic',*extra],capture_output=True,
                                  input=''.join(core.dumps(r)+'\n' for r in entries),text=True,encoding='utf-8')
        with testenv.TemporaryDirectory() as directory:
            missing = Path(directory)/'must-not-exist'
            p = launch(missing,requests)
            self.assertEqual(p.returncode,0,p.stderr)
            def content(line):
                return core.decode(core.decode(line)['result']['content'][0]['text'])
            lines = p.stdout.splitlines()
            self.assertEqual(content(lines[1])['added'],1)
            self.assertEqual(content(lines[2])['total'],1)
            self.assertEqual(content(lines[3])['score'],100)
            second = launch(missing,requests[:2]+[requests[3]])
            self.assertEqual(content(second.stdout.splitlines()[-1])['total'],0)
            selected['text']='unrelated title'
            default=launch(missing,requests)
            self.assertEqual(content(default.stdout.splitlines()[2])['unmatched'],1)
            legacy=launch(missing,requests,['--discard-unmatched'])
            self.assertEqual(legacy.returncode,0,legacy.stderr)
            self.assertEqual(content(legacy.stdout.splitlines()[1])['filtered'],dict(off_topic=1))
            bad = launch(missing,(),['--browser-run','synthetic'])
            self.assertEqual(core.decode(bad.stderr)['error'],'ephemeral_grant_conflict')
            self.assertFalse(missing.exists())


if __name__ == '__main__':
    unittest.main()
