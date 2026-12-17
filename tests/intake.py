"""Permission-aware intake checks using only invented records and loopback."""
import csv
import hashlib
import http.client
import io
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'app'))

import core
import exports
import intake
import mcp
import storage

CLI = [sys.executable, '-I', '-S', '-B', str(ROOT/'run.py')]
PROFILES = core.decode((ROOT/'profiles.json').read_text(encoding='utf-8'))
ONE = dict(submission_ref='demo_a', permission='allowed', service_request='GEO quote', region='SG')
STOP = dict(submission_ref='demo_a', permission='withdrawn')


class Intake(unittest.TestCase):
    def setUp(self):
        self.db = core.database(':memory:')
        self.addCleanup(self.db.close)
        for name, business in [('sales','geo'), ('other','geo'), ('cargo','logistics')]:
            core.create(self.db, name, core.task_config(PROFILES,business))

    def plan(self, data, *, task='sales', source='web', basis='synthetic', **options):
        return intake.process(self.db,task,source,basis,core.dumps(data),'json',**options)

    def apply(self, data, **params):
        plan = self.plan(data, **params)
        return self.plan(data, **params, expected=plan['plan_id'], confirm_holds=True)

    def test_profile_replay_and_summary(self):
        for task, added, matches in [('sales',4,5), ('cargo',3,4)]:
            with self.subTest(task=task):
                args = self.db, task, 'web', 'synthetic', intake.sample('inquiries')
                plan = intake.process(*args)
                self.assertEqual((plan['received'], plan['would_add'], plan['duplicates']), (13,added,1))
                self.assertEqual((plan['new_holds'],plan['would_hide']), (1,0))
                self.assertEqual(intake.log(self.db,task), [])
                self.assertFalse(core.details(self.db,task)['total'])
                self.assertNotIn('GEO',core.dumps(plan))
                with self.assertRaisesRegex(core.Problem, 'confirm_holds_required'):
                    intake.process(*args,expected=plan['plan_id'])
                ack = intake.process(*args,expected=plan['plan_id'],confirm_holds=True)
                self.assertEqual((ack['added'],ack['duplicates']),(added,1))
                replay = intake.process(*args)
                self.assertEqual((replay['would_add'],replay['duplicates'],replay['new_holds']),
                                 (0,matches,0))
                intake.process(*args,expected=replay['plan_id'])
                self.assertEqual(core.details(self.db,task)['total'],added)
                log = intake.log(self.db,task)
                self.assertEqual(len(log),2)
                self.assertEqual(log[1]['basis_sha256'], core.digest('synthetic'))
                for term in ('GEO','quote','synthetic','SG'):
                    self.assertNotIn(term, core.dumps(log))

    def test_refusal_precedence_and_data_minimization(self):
        for i, state in enumerate(['declined', 'withdrawn','unknown','']):
            row = dict(ONE, permission=state,service_request='synthetic-do-not-keep')
            originals = [ONE,row] if i%2 else [row,ONE]
            batch = intake.Batch(core.dumps(originals),'json')
            self.assertNotIn('service_request',str(batch.rows))
            snippets=[]
            result = self.plan(originals,preview_rows=snippets)
            self.assertTrue(all(not r['excerpt'] for r in snippets))
            self.assertFalse(result['would_add'])
            self.apply(originals,source=f'web{i}')
            new = self.plan(ONE,source=f'web{i}')
            self.assertEqual(new['would_add'], int(state in ('','unknown')))
        self.assertNotIn('synthetic-do-not-keep',''.join(self.db.iterdump()))
        self.assertFalse(core.details(self.db,'sales')['total'])

    def test_hold_scope_versions_and_all_readers(self):
        self.apply([ONE,dict(ONE,service_request='Another GEO quote')])
        self.apply(ONE,task='other')
        self.apply(ONE,source='store')
        core.review(self.db,'sales',[1,2,4],'approved')
        plan = self.plan(STOP)
        self.assertEqual((plan['would_hide'],plan['approved_to_hide']), (2,2))
        self.apply(STOP)
        self.assertEqual([r['id'] for r in core.search(self.db,'sales')['items']],[4])
        self.assertEqual(core.details(self.db,'sales')['counts'],dict(pending=0,approved=1,rejected=0))
        self.assertEqual(core.get(self.db,'other',3)['evidence']['source_id'],'demo_a')
        with self.assertRaisesRegex(core.Problem,'not_found'):
            core.get(self.db,'sales',1)
        with self.assertRaisesRegex(core.Problem,'missing_or_stale'):
            core.review(self.db,'sales',[4,1],'pending',expected='approved')
        self.assertEqual(core.get(self.db,'sales',4)['status'],'approved')
        self.assertEqual([r['id'] for r in exports.approved(self.db,'sales',{})['items']], [4])
        agent=mcp.Server(self.db,'sales',allow_export=True)
        self.assertEqual(agent.invoke('list_items',{})['total'],1)
        self.assertEqual(agent.invoke('export_approved',{})['total'],1)
        self.assertEqual(agent.invoke('task_info',{})['total'],1)
        with self.assertRaisesRegex(core.Problem,'not_found'):
            agent.invoke('item',{'id':2})
        blocked = self.apply([ONE,dict(ONE,service_request='GEO pricing')])
        self.assertEqual(blocked['filtered'],{'withheld':2})
        self.assertEqual(self.apply(STOP)['new_holds'],0)
        with self.assertRaisesRegex(core.Problem,'reserved_intake_source'):
            core.ingest(self.db,'sales',[dict(platform='rune_form_web',source_id='demo_a',
                        text='GEO pricing')],'csv','synthetic')

    def test_stale_approval_and_single_use_plan(self):
        self.apply(ONE)
        original = self.plan(STOP)
        core.review(self.db, 'sales', [1], 'approved')
        core.review(self.db, 'sales', [1], 'pending', expected='approved')
        with self.assertRaisesRegex(core.Problem,'plan_changed'):
            self.plan(STOP,expected=original['plan_id'],confirm_holds=True)
        self.assertEqual(core.details(self.db,'sales')['total'],1)
        preview = self.plan(ONE)
        for data,options in [(dict(ONE,region='GB'),{}), (ONE,dict(source='shop')),
                             (ONE,dict(basis='other')), (ONE,dict(task='other'))]:
            with self.assertRaisesRegex(core.Problem,'plan_changed'):
                self.plan(data,expected=preview['plan_id'], **options)
        self.plan(ONE,expected=preview['plan_id'])
        with self.assertRaisesRegex(core.Problem,'plan_changed'):
            self.plan(ONE,expected=preview['plan_id'])

    def test_uncommitted_schema_and_failed_hold_are_atomic(self):
        with patch('core._insert',side_effect=sqlite3.OperationalError):
            with self.assertRaises(sqlite3.OperationalError):
                self.apply([ONE,dict(STOP,submission_ref='elsewhere')])
        self.assertFalse(intake._initialized(self.db))
        self.apply(ONE)
        with patch('core._insert',side_effect=sqlite3.OperationalError):
            with self.assertRaises(sqlite3.OperationalError):
                self.apply([STOP,dict(ONE,submission_ref='b')])
        self.assertEqual(core.details(self.db,'sales')['total'],1)
        self.assertEqual(len(intake.log(self.db,'sales')),1)
        self.assertEqual(self.plan(ONE)['duplicates'],1)
        self.assertEqual(self.db.execute('SELECT count(*) FROM intake_holds').fetchone()[0],0)

    def test_columns_formats_and_newlines(self):
        mapping={'source_id':'등록번호','permission':'처리','text':'문의내용','context':'사업'}
        key='등록번호\t처리\t문의내용\t사업\r\n'
        tsv=key+'a2\tallowed\t"AI 검색\r\n견적"\t교육\r\n'
        args = self.db,'sales','kr','synthetic','\ufeff'+tsv,'tsv',mapping
        result = intake.process(*args)
        self.assertEqual(result['rows'][0]['score'],100)
        intake.process(*args, expected=result['plan_id'])
        item=core.get(self.db,'sales',1)
        self.assertEqual(item['evidence']['text'],'AI 검색\n견적')
        self.assertEqual((item['evidence']['platform'],item['origin']), ('rune_form_kr','intake:kr'))
        self.assertNotIn('permission',item['evidence'])
        self.assertNotIn('등록번호',core.dumps(item))
        for name,expected in [('sales',1),('cargo',1)]:
            data=intake.process(self.db,name,'store','synthetic',
                   (ROOT/'examples/inquiries-zh.csv').read_text(encoding='utf-8'), 'csv',
                   core.decode((ROOT/'examples/inquiry-map.json').read_text(encoding='utf-8')))
            self.assertEqual(data['would_add'],expected)
            self.assertEqual(data['filtered']['unknown'],1)

    def test_bad_inputs_do_not_leak_or_write(self):
        for changes in [dict(contact='synthetic-hidden'),dict(permission='yes'),
                        dict(submission_ref='A B'),dict(submission_ref='12345678900'),
                        dict(service_request='<script>GEO</script>'),dict(service_request='GEO a@example.invalid'),
                        dict(region='＝cmd'),dict(service_request='  \u200b+SUM(1)'),dict(context='验证码'),
                        dict(region=None),dict(language='GEO\n'),dict(published='yesterday'),
                        dict(url='https://example.invalid/oauth/token'),dict(url='https://name@example.invalid')]:
            with self.subTest(field=list(changes)):
                with self.assertRaises(core.Problem) as ex:
                    self.plan([ONE,dict(ONE,**changes)])
                self.assertNotIn('synthetic-hidden',str(ex.exception))
        for raw,fmt in [('a,a\n1,2\n','csv'),('[]','json'),('{"a":1,"a":2}','json'),
                        ('submission_ref,permission\nq,unknown,extra','csv'),
                        ('submission_ref,permission\nq,"allowed','csv'),
                        ('ä'*(intake.LIMIT//2 + 1),'csv')]:
            with self.assertRaises(core.Problem):
                intake.process(self.db,'sales','web','fixture',raw,fmt)
        with self.assertRaises(core.Problem):
            self.plan([ONE]*501)
        with self.assertRaises(core.Problem):
            self.plan(ONE, basis='cookie=not-a-real-secret')
        with self.assertRaises(core.Problem):
            self.plan(ONE, mapping={'source_id':'ref','permission':'ＲＥＦ'})
        self.assertFalse(intake.log(self.db,'sales'))
        self.assertEqual(core.details(self.db,'sales')['total'],0)



class Cli(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.state = self.root/'state'
        self.command = [*CLI,'--state',str(self.state)]
        self.file = 'examples/inquiries.csv'
        self.base = ['intake', 'sales', self.file, '--source','web','--basis','synthetic']
        self.invoke('create','sales','geo')

    def invoke(self,*args,stdin=b'',error=None):
        p=subprocess.run(self.command+list(args),input=stdin,capture_output=True,cwd=ROOT,timeout=12)
        self.assertEqual(p.returncode,2 if error else 0,p.stderr[:130])
        if error:
            self.assertFalse(p.stdout)
            self.assertEqual(json.loads(p.stderr),dict(error=error))
            return
        self.assertFalse(p.stderr)
        return json.loads(p.stdout)

    def test_cli_preview_apply_and_snapshot(self):
        db = self.state/'local.sqlite'
        before = hashlib.sha256(db.read_bytes()).digest()
        plan = self.invoke(*self.base)
        self.assertEqual(hashlib.sha256(db.read_bytes()).digest(),before)
        self.assertEqual(self.invoke('intake-log','sales'),[])
        args = self.base+['--apply',plan['plan_id']]
        self.invoke(*args,error='confirm_holds_required')
        self.assertEqual(self.invoke(*args,'--confirm-holds')['added'],4)
        self.invoke(*args,'--confirm-holds',error='plan_changed')
        self.invoke('review','sales','approved','2')
        self.assertEqual(self.invoke('export','sales')['total'],1)
        stop = self.base.copy()
        stop[2]='examples/withdrawals.csv'
        summary = self.invoke(*stop)
        self.assertEqual(summary['approved_to_hide'],1)
        result=self.invoke(*stop,'--apply',summary['plan_id'],'--confirm-holds')
        self.assertEqual((result['approved_hidden'],result['hidden']),(1,1))
        self.assertEqual(self.invoke('export','sales')['total'],0)
        self.invoke('show','sales','2',error='not_found')
        self.assertEqual(self.invoke('list','sales','--region','CA')['total'],0)
        backup = self.root/'backup'
        backup.mkdir(mode=0o700)
        self.invoke('snapshot',str(backup))
        self.command[-1] = str(backup)
        self.assertEqual(len(self.invoke('intake-log','sales')),2)
        self.assertEqual(self.invoke('list','sales')['total'],3)
        self.assertEqual(self.invoke(*self.base)['would_add'],0)
        self.invoke('show','sales','2',error='not_found')

    def test_concurrent_writers_require_a_new_preview(self):
        plan = self.invoke(*self.base)
        argv = self.command+self.base+['--apply',plan['plan_id'],'--confirm-holds']
        children = [subprocess.Popen(argv,cwd=ROOT,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,
                                     stderr=subprocess.PIPE) for _ in range(2)]
        try:
            results = [p.communicate(timeout=15) for p in children]
            self.assertEqual(sorted(p.returncode for p in children), [0,2])
            self.assertEqual([json.loads(err) for _,err in results if err],[{'error':'plan_changed'}])
            self.assertEqual([json.loads(out)['added'] for out,_ in results if out],[4])
            self.assertEqual(len(self.invoke('intake-log','sales')),1)
        finally:
            for child in children:
                if child.poll() is None:
                    child.kill()
                    child.communicate()

    def test_stdin_and_mapping(self):
        args = self.base.copy()
        args[2]='-'
        args.extend(['--format','json'])
        self.invoke(*args,stdin=b'{}',error='row_1:invalid_header')
        self.invoke(*args,stdin=b'null',error='expected_1_to_500')
        self.invoke(*args,'--confirm-holds',stdin=core.dumps(ONE).encode(),error='preview_required')
        original = self.invoke(*args,stdin=core.dumps(ONE).encode())
        modified = dict(ONE,service_request='changed GEO quote')
        self.invoke(*args,'--apply',original['plan_id'],stdin=core.dumps(modified).encode(),
                    error='plan_changed')
        self.assertEqual(self.invoke(*args,'--apply',original['plan_id'],
                                     stdin=core.dumps(ONE).encode())['added'],1)
        args = self.base.copy()
        args[2]='examples/inquiries-zh.csv'
        self.invoke(*args,error='row_1:unexpected_column')
        args.extend(['--mapping','examples/inquiry-map.json'])
        custom = self.invoke(*args)
        self.assertEqual((custom['would_add'],custom['rows'][0]['score']),(1,80))
        self.invoke(*args,'--apply',custom['plan_id'])
        self.assertEqual(self.invoke('info','sales')['total'],2)


if __name__=='__main__':
    unittest.main(verbosity=2)
