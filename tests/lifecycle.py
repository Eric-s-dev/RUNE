"""Synthetic privacy, operator and retention checks. No customer database or network."""
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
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
        with tempfile.TemporaryDirectory() as folder:
            def cmd(*args,error=None,data=''):
                p = subprocess.run([*CLI,'--state',folder,*args],text=True,input=data,capture_output=True)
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


if __name__ == '__main__':
    unittest.main()
