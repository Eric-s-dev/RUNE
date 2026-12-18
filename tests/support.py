"""Customer-authored, non-personal support snapshots. Fixtures and loopback only."""
import hashlib
import json
from pathlib import Path
import select
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
import core
import exports
import intake
import intake_desk
import intake_views
import mcp
import support

CLI = [sys.executable,'-I','-S','-B',str(ROOT/'run.py')]
PROFILES = core.decode((ROOT/'profiles.json').read_text(encoding='utf-8'))
BASE = dict(ticket_ref='item_a',role='customer',permission='allowed',revision='1',turn='1',
            message='GEO quote',region='SG',language='en',published='2026-04-01T10:00:00Z')
CHANGE = dict(BASE,revision='2',message='Looking for GEO pricing')
STOP = dict(ticket_ref='item_a',permission='withdrawn')


def batch(items):
    if isinstance(items,str):
        return support.Batch(support.sample(items),'csv')
    return support.Batch(core.dumps(items),'json')


class Tickets(unittest.TestCase):
    def setUp(self):
        self.db = core.database(':memory:')
        self.addCleanup(self.db.close)
        for task,profile in [('sales','geo'),('other','geo'),('cargo','logistics')]:
            core.create(self.db,task,core.task_config(PROFILES,profile))

    def run_batch(self,data,*,task='sales',source='web',basis='synthetic',**params):
        return batch(data).run(self.db,task,source,basis,**params)

    def apply(self,data,**params):
        p = self.run_batch(data,**params)
        return self.run_batch(data,expected=p['plan_id'],confirm_holds=True,confirm_updates=True,**params)

    def test_both_industries_and_evidence(self):
        for task,ref,turns,expected_topic in [('sales','g1',[1,3],'ai search'),
                                               ('cargo','l1',[1,2],'跨境运输')]:
            p = self.run_batch('cases',task=task)
            self.assertEqual((p['input_rows'],p['received'],p['ignored_replies'],p['repeated_turns']),
                             (15,10,3,1))
            self.assertEqual((p['would_add'],p['duplicates'],sum(p['filtered'].values())),(3,0,7))
            self.assertEqual(p['filtered'],dict(off_topic=4,no_customer=1,unknown=1,declined=1))
            self.assertEqual(p['rows'][6]['reason'],'off_topic')
            self.assertNotIn('quote',core.dumps(p))
            self.assertNotIn('GEO',core.dumps(p))
            self.assertNotIn('g1',core.dumps(p))
            self.assertEqual(self.apply('cases',task=task)['added'],3)
            self.assertEqual(self.apply('cases',task=task)['duplicates'],3)
            rows = core.search(self.db,task,order='arrival')['items']
            self.assertEqual([r['score'] for r in rows],[80,100,50])
            self.assertEqual(rows[0]['source_id'],ref)
            detail = core.get(self.db,task,rows[0]['id'])
            self.assertEqual(detail['support'],dict(revision=1,customer_turns=turns))
            self.assertIn(expected_topic,detail['reasons']['context'])
            self.assertEqual(detail['reasons']['points'],dict(topics=0,context=30,intent=50))
            self.assertEqual(detail['evidence']['platform'],'rune_case_web')
            self.assertEqual(detail['origin'],'intake:support:web')
        for token in ('Which type','Automatic GEO','GEO pricing and freight'):
            self.assertNotIn(token,'\n'.join(self.db.iterdump()))

    def test_approved_update_retires_old_version_and_requires_new_review(self):
        self.apply(BASE)
        core.review(self.db,'sales',[1],'approved')
        server = mcp.Server(self.db,'sales',allow_export=True)
        self.assertEqual(server.invoke('export_approved',{})['total'],1)
        plan = self.run_batch(CHANGE)
        self.assertEqual((plan['would_replace'],plan['approved_to_replace'],plan['would_add']),(1,1,1))
        self.assertEqual(plan['rows'][0]['replace'],dict(revision=1,approved=True))
        with self.assertRaisesRegex(core.Problem,'confirm_updates_required'):
            self.run_batch(CHANGE,expected=plan['plan_id'],confirm_holds=True)
        self.assertEqual(exports.approved(self.db,'sales',{})['total'],1)
        ack = self.run_batch(CHANGE,expected=plan['plan_id'],confirm_updates=True)
        self.assertEqual((ack['replaced'],ack['approved_replaced'],ack['added']),(1,1,1))
        self.assertEqual(server.invoke('export_approved',{})['total'],0)
        self.assertEqual(server.invoke('task_info',{})['counts'],dict(pending=1,approved=0,rejected=0))
        with self.assertRaisesRegex(core.Problem,'not_found'):
            server.invoke('item',{'id':1})
        self.assertEqual(server.invoke('item',{'id':2})['support']['revision'],2)
        self.assertEqual(self.run_batch(BASE)['filtered'],dict(stale_revision=1))
        self.assertEqual(self.apply(dict(BASE,revision='3'))['added'],1)
        self.assertEqual(core.get(self.db,'sales',3)['status'],'pending')
        with self.assertRaisesRegex(core.Problem,'missing_or_stale'):
            core.review(self.db,'sales',[1],'pending',expected='approved')
        self.assertEqual(self.apply(STOP)['hidden'],1)
        self.assertFalse(core.search(self.db,'sales')['total'])
        self.assertEqual(self.apply(dict(CHANGE,revision='9'))['filtered'],dict(withheld=1))

    def test_same_customer_content_advances_version_without_changing_review(self):
        self.apply(BASE)
        core.review(self.db,'sales',[1],'approved')
        repeated = dict(BASE,revision='5')
        staff = dict(BASE,role='staff',turn='2',message='entirely synthetic staff note')
        ack = self.apply([staff,repeated])
        self.assertEqual((ack['duplicates'],ack['replaced'],ack['added']),(1,0,0))
        self.assertEqual(core.get(self.db,'sales',1)['support']['revision'],5)
        self.assertEqual(self.run_batch(CHANGE)['filtered'],dict(stale_revision=1))
        with self.assertRaisesRegex(core.Problem,'revision_conflict'):
            self.apply(dict(CHANGE,revision='5'))
        self.assertEqual(exports.approved(self.db,'sales',{})['total'],1)
        self.assertNotIn(staff['message'],'\n'.join(self.db.iterdump()))

    def test_correction_off_topic_and_return(self):
        self.apply(BASE)
        core.review(self.db,'sales',[1],'approved')
        removed = dict(CHANGE,message='What time is the event?')
        plan = self.run_batch(removed)
        self.assertEqual((plan['would_add'],plan['approved_to_replace']),(0,1))
        self.assertEqual(plan['filtered'],dict(off_topic=1))
        self.assertEqual(self.apply(removed)['replaced'],1)
        self.assertEqual(self.run_batch(removed)['filtered'],dict(off_topic=1))
        self.assertNotIn(removed['message'],'\n'.join(self.db.iterdump()))
        self.assertEqual(exports.approved(self.db,'sales',{})['total'],0)
        self.assertEqual(self.apply(BASE)['filtered'],dict(stale_revision=1))
        self.assertEqual(self.apply(dict(BASE,revision='3'))['added'],1)
        self.assertEqual(core.get(self.db,'sales',2)['status'],'pending')

    def test_unknown_and_holds_precede_any_turn(self):
        marker = 'Synthetic text never kept'
        rows = [dict(BASE,message=marker), dict(BASE,role='system',message=marker)]
        for state in ('unknown','','declined','withdrawn'):
            notice = dict(STOP,permission=state)
            for group in (rows+[notice],[notice]+rows):
                item = batch(group)
                self.assertNotIn(marker,str(item.groups))
                snippets=[]
                plan = item.run(self.db,'sales','web','synthetic',preview_rows=snippets)
                self.assertEqual(plan['new_holds'],int(state in intake.HOLD))
                self.assertFalse(plan['would_add'])
                self.assertNotIn(marker,core.dumps(snippets))
        self.apply(BASE)
        self.apply([CHANGE,dict(STOP,permission='unknown')])
        self.assertEqual(core.get(self.db,'sales',1)['support']['revision'],1)
        self.assertEqual(self.apply([STOP,BASE,dict(STOP,permission='declined')])['hidden'],1)
        with_held = batch(dict(BASE,message=marker))
        with_held.run(self.db,'sales','web','synthetic')
        self.assertNotIn(marker,str(with_held.groups))
        self.assertNotIn(marker,'\n'.join(self.db.iterdump()))

    def test_turn_order_filtering_and_custom_region(self):
        cfg = core.task_config(PROFILES,'geo',regions=['SG'],block=['not for sale'],triggers=['quote'])
        core.create(self.db,'local',cfg)
        last = dict(BASE,turn='2',message='quote')
        for text,reason in [('GEO not for sale','blocked'),('GEO course hiring','excluded'),
                            ('other department','off_topic')]:
            plan = self.run_batch([last,dict(BASE,message=text)],task='local')
            self.assertEqual(plan['filtered'],{reason:1})
        self.assertEqual(self.run_batch([last,BASE],task='local')['rows'][0]['score'],80)
        self.assertEqual(self.run_batch(dict(BASE,region='CA'),task='local')['filtered'],dict(region=1))
        self.assertEqual(self.run_batch([dict(last,message='thanks'),BASE],task='local')['filtered'],
                         dict(trigger=1))
        self.assertEqual(self.run_batch([dict(BASE,role='staff'),last])['filtered'],dict(off_topic=1))

    def test_isolation_from_forms_other_sources_and_tasks(self):
        form = intake.Batch('submission_ref,permission,service_request\nitem_a,allowed,GEO quote','csv')
        args = self.db,'sales','web','synthetic'
        form.run(*args,expected=form.run(*args)['plan_id'])
        self.apply(BASE)
        self.apply(BASE,source='other')
        self.apply(BASE,task='other')
        self.assertEqual(self.apply(STOP)['hidden'],1)
        self.assertEqual({r['id'] for r in core.search(self.db,'sales')['items']},{1,3})
        self.assertEqual(core.get(self.db,'other',4)['status'],'pending')
        self.assertEqual(len(intake.log(self.db,'sales',source='web',kind='support')),2)
        self.assertEqual(len(intake.log(self.db,'sales',source='web')),1)
        with self.assertRaisesRegex(core.Problem,'reserved_intake_source'):
            core.ingest(self.db,'sales',[dict(platform='rune_case_web',source_id='item_a',text='GEO quote')],
                        'json','synthetic')

    def test_rollback_and_stale_review_even_after_aba(self):
        with patch('support._store',side_effect=sqlite3.OperationalError):
            with self.assertRaises(sqlite3.OperationalError):
                self.apply(BASE)
        self.assertFalse(intake._initialized(self.db))
        self.apply([BASE,dict(BASE,ticket_ref='b')])
        mixed = [CHANGE,dict(STOP,ticket_ref='b')]
        plan = self.run_batch(mixed)
        for field in ('confirm_holds','confirm_updates'):
            with self.assertRaisesRegex(core.Problem,'confirm_'):
                self.run_batch(mixed,expected=plan['plan_id'],**{field:True})
        with patch('support._store',side_effect=sqlite3.OperationalError):
            with self.assertRaises(sqlite3.OperationalError):
                self.apply(mixed)
        self.assertEqual(core.details(self.db,'sales')['total'],2)
        self.assertEqual(len(intake.log(self.db,'sales')),1)
        core.review(self.db,'sales',[1],'approved')
        core.review(self.db,'sales',[1],'pending',expected='approved')
        with self.assertRaisesRegex(core.Problem,'plan_changed'):
            self.run_batch(mixed,expected=plan['plan_id'],confirm_holds=True,confirm_updates=True)
        ack = self.apply(mixed)
        self.assertEqual((ack['hidden'],ack['replaced'],ack['added']),(1,1,1))


    def test_strict_schema_and_redacted_failures(self):
        for changes,reason in [
                ({'ticket_ref':'HIDE'},'invalid_reference'),({'permission':'maybe'},'invalid_permission'),
                ({'revision':1},'non_text_cell'),({'revision':'00'},'invalid_revision'),
                ({'revision':'9'*10},'invalid_revision'),({'turn':' 2'},'invalid_turn'),
                ({'role':'operator'},'invalid_role'),({'message':''},'missing_text'),
                ({'message':'GEO ' + 'agent' + '@test.invalid'},'sensitive_or_markup'),
                ({'message':'GEO <script>'},'sensitive_or_markup'),
                ({'message':'GEO 验证码'},'challenge'),({'message':'GEO login required'},'login_required'),
                ({'message':'GEO HTTP 429'},'rate_limited'),({'message':'GEO HTTP 403'},'access_denied'),
                ({'message':'  ＝GEO'},'unsafe_cell'),({'region':' SG'},'invalid_label'),
                ({'url':'https://example.invalid/login'},'unsafe_url'),
                ({'unexpected':'no'},'unexpected_column')]:
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(core.Problem,'^row_1:'+reason+'$'):
                    self.run_batch(dict(BASE,**changes))
        for records, reason in [
                ([BASE,CHANGE],'mixed_revisions'),([BASE,dict(BASE,message='changed')],'turn_conflict'),
                ([BASE,dict(BASE,turn='2',region='CA')],'mixed_ticket_metadata'),
                ([BASE,dict(BASE,turn='2',published='2026-03-28T12:00:00Z')],'turn_time_conflict'),
                ([dict(BASE,message='x'*1025),dict(BASE,turn='2')],'context_too_long'),
                ([BASE]*501,'expected_1_to_500')]:
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(core.Problem,reason):
                    self.run_batch(records)
        self.assertEqual(core.details(self.db,'sales')['total'],0)
        self.assertFalse(intake._initialized(self.db))

    def test_mapping_and_single_input_bounds(self):
        mapping=dict(ticket_ref='编号',turn='顺序',role='角色',revision='版本',message='内容',permission='许可')
        raw='\ufeff编号\t顺序\t角色\t版本\t内容\t许可\r\nid\t1\tcustomer\t1\tGEO quote\tallowed\r\n'
        tsv=support.Batch(raw,'tsv',mapping)
        plan=tsv.run(self.db,'sales','web','synthetic')
        self.assertEqual(plan['would_add'],1)
        self.assertEqual(tsv.run(self.db,'sales','web','synthetic',expected=plan['plan_id'])['added'],1)
        for changes in ({'revision':'内容'},{'turn':'许可'},{'bio':'新列'}):
            with self.assertRaisesRegex(core.Problem,'invalid_mapping'):
                support.Batch(raw,'tsv',dict(mapping,**changes))
        for invalid,reason in [('', 'invalid_header'),('ticket_ref,permission\n','expected_1_to_500'),
                               ('ticket_ref,permission\nl1,allowed,x','invalid_csv'),
                               ('x'*(intake.LIMIT+1),'size_limit')]:
            with self.assertRaisesRegex(core.Problem,reason):
                support.Batch(invalid,'csv')
        with self.assertRaisesRegex(core.Problem,'invalid_sample'):
            support.sample('inquiries')
        with self.assertRaisesRegex(core.Problem,'invalid_sample'):
            intake.sample('cases')

    def test_plan_binds_raw_scope_and_permissions(self):
        other = dict(BASE,turn='3',message='Price?')
        p = self.run_batch([BASE,other])
        for data,kwargs in [([other,BASE],{}),([BASE,other],{'source':'other'}),
                            ([BASE,other],{'task':'other'}),([BASE,other],{'basis':'other'}),
                            ([BASE,STOP],{}),([BASE,dict(other,role='staff')],{})]:
            with self.assertRaisesRegex(core.Problem,'plan_changed'):
                self.run_batch(data,expected=p['plan_id'],confirm_updates=True,confirm_holds=True,**kwargs)
        with self.assertRaisesRegex(core.Problem,'preview_required'):
            self.run_batch(BASE,confirm_updates=True)
        self.assertFalse(intake._initialized(self.db))

    def test_damaged_registry_cannot_reactivate_an_older_version(self):
        self.apply(BASE)
        with self.db:
            self.db.execute('DELETE FROM support_cases')
        with self.assertRaisesRegex(core.Problem,'source_conflict'):
            self.run_batch(CHANGE)
        with self.db:
            self.db.execute('DROP TABLE support_cases')
        with self.assertRaisesRegex(core.Problem,'incomplete_intake_schema'):
            self.run_batch(BASE)

    def test_legacy_collision_and_staff_text_not_used(self):
        self.apply([BASE,dict(BASE,role='staff',message='ignored info <script>')])
        self.assertNotIn('ignored info','\n'.join(self.db.iterdump()))
        with self.db:
            self.db.execute('DELETE FROM intake_keys')
        with self.assertRaisesRegex(core.Problem,'source_conflict'):
            self.run_batch(STOP)


class Cli(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.state = self.root/'state'
        self.command = [*CLI,'--state',str(self.state)]
        self.invoke('create','sales','geo')

    def invoke(self,*args,error=None,stdin=b''):
        proc=subprocess.run(self.command+list(args),input=stdin,capture_output=True,cwd=ROOT,timeout=12)
        self.assertEqual(proc.returncode,2 if error else 0,proc.stderr[:140])
        if error:
            self.assertFalse(proc.stdout)
            self.assertEqual(json.loads(proc.stderr),dict(error=error))
            return
        self.assertFalse(proc.stderr)
        return json.loads(proc.stdout)

    def sample(self,name,*args,error=None):
        return self.invoke('intake','sales','examples/'+name+'.csv','--kind','support',
                           '--source','web','--basis','synthetic',*args,error=error)

    def test_full_flow_and_snapshot(self):
        db = self.state/'local.sqlite'
        before = hashlib.sha256(db.read_bytes()).digest()
        plan = self.sample('cases')
        self.assertEqual(hashlib.sha256(db.read_bytes()).digest(),before)
        self.assertEqual((plan['input_rows'],plan['received'],plan['would_add']),(15,10,3))
        args = ('--apply',plan['plan_id'])
        self.sample('cases',*args,error='confirm_holds_required')
        self.assertEqual(self.sample('cases',*args,'--confirm-holds')['added'],3)
        self.sample('cases',*args,'--confirm-holds',error='plan_changed')
        p = self.sample('case-updates')
        self.invoke('review','sales','approved','1')
        self.sample('case-updates','--apply',p['plan_id'],'--confirm-updates',error='plan_changed')
        p = self.sample('case-updates')
        self.assertEqual(p['approved_to_replace'],1)
        args = ('--apply',p['plan_id'])
        self.sample('case-updates',*args,error='confirm_updates_required')
        self.assertEqual(self.invoke('export','sales')['total'],1)
        ack = self.sample('case-updates',*args,'--confirm-updates')
        self.assertEqual((ack['approved_replaced'],ack['added']),(1,1))
        self.invoke('show','sales','1',error='not_found')
        self.assertEqual(self.invoke('export','sales')['total'],0)
        item = self.invoke('show','sales','4')
        self.assertEqual((item['support']['revision'],item['score'],item['status']),(2,100,'pending'))
        self.assertEqual(self.sample('cases')['filtered']['stale_revision'],2)
        self.invoke('review','sales','approved','4')
        stop = self.sample('case-withdrawals')
        self.assertEqual(stop['approved_to_hide'],1)
        self.sample('case-withdrawals','--apply',stop['plan_id'],'--confirm-holds')
        self.assertEqual(self.invoke('export','sales')['total'],0)
        backup = self.root/'backup'
        backup.mkdir(mode=0o700)
        self.invoke('snapshot',str(backup))
        self.command[-1] = str(backup)
        self.assertEqual(self.invoke('list','sales')['total'],2)
        self.assertEqual(self.sample('case-updates')['would_add'],0)
        self.invoke('show','sales','4',error='not_found')
        logs = self.invoke('intake-log','sales')
        self.assertEqual(len(logs),3)
        for token in ('quote','g1','GEO','Which type'):
            self.assertNotIn(token,core.dumps(logs))

    def test_stdin_and_schema_cannot_be_switched(self):
        args = ('intake','sales','-','--source','web','--basis','synthetic','--format','json')
        blob = core.dumps(BASE).encode()
        self.invoke(*args,stdin=blob,error='row_1:invalid_header')
        self.invoke(*args,'--confirm-updates',stdin=blob,error='support_only')
        plan = self.invoke(*args,'--kind','support',stdin=blob)
        self.invoke(*args,'--kind','support','--apply',plan['plan_id'],stdin=core.dumps(CHANGE).encode(),
                    error='plan_changed')
        result=self.invoke(*args,'--kind','support','--apply',plan['plan_id'],stdin=blob)
        self.assertEqual(result['added'],1)


    def test_desk_scope_requires_source_and_basis(self):
        for opts in ([],['--intake-basis','synthetic'],['--intake-source','web']):
            self.invoke('desk','sales','--intake-kind','support',*opts,error='intake_scope_required')


@unittest.skipUnless(sys.platform=='darwin' and Path('/usr/bin/osascript').is_file(),
                     'System WebKit for macOS only')
class Native(unittest.TestCase):
    def test_layout_and_both_consent_gates(self):
        pages=[]
        for ui in ('zh','en','ko'):
            db=core.database(':memory:')
            self.addCleanup(db.close)
            core.create(db,'sales',core.task_config(PROFILES,'geo'))
            session=intake_desk.Session(db,'sales','web','synthetic',synthetic=True,kind='support')
            upload=intake_desk.Session(db,'sales','web','synthetic',kind='support')
            wide=intake_desk.Session(db,'sales','x'*30,'y'*240,kind='support')

            def add(kind,s=session,**options):
                body=intake_views.render(s,ui,'synthetic',**options)
                policy=('<meta http-equiv="Content-Security-Policy" '
                        'content="default-src \'none\'; style-src \'unsafe-inline\'; form-action \'none\'">')
                self.assertNotRegex(body, r'(?:href|action|src)="(?:https?:|//)')
                pages.append(dict(kind='support-'+kind,language=ui,html=body.replace('<head>','<head>'+policy)))
            add('start')
            add('file',wide)
            session.preview({'sample':'cases'})
            add('review')
            ack=session.finish('apply',{'ticket':session.pending['ticket'],'confirm_holds':'yes'})
            add('receipt',result=ack)
            core.review(db,'sales',[1],'approved')
            session.preview({'sample':'case-updates'})
            add('update')
            session.finish('cancel',dict(ticket=session.pending['ticket']))
            session.preview({'sample':'case-withdrawals'})
            add('hold')
            add('error',error='plan_changed')
            mixed=[dict(CHANGE,ticket_ref='g1'),dict(STOP,ticket_ref='g2')]
            upload.preview(dict(allowed='yes',fmt='json',mapping='',pasted=core.dumps(mixed),upload=b''))
            add('mixed',upload)
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='.review.') as folder:
            p=subprocess.run(['/usr/bin/osascript','-l','JavaScript',str(ROOT/'tests/desk.js')],
                    cwd=folder,env=dict(HOME=folder,TMPDIR=folder,LANG='en_US.UTF-8',PATH='/usr/bin:/bin'),
                    text=True,input=json.dumps(pages),capture_output=True,timeout=60)
            self.assertEqual(p.returncode,0,p.stderr[:180])
            result=json.loads(p.stdout)
            self.assertEqual(result['checks'],72)
            self.assertFalse(result['issues'],result['issues'][:6])

    def test_webkit_approval_revision_and_withdrawal(self):
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='.review.') as temp:
            env = dict(HOME=temp,TMPDIR=temp,PATH='/usr/bin:/bin',LANG='en_US.UTF-8')
            command=[*CLI,'--state',str(Path(temp)/'state'),'intake-demo','--kind','support']
            server=subprocess.Popen(command,cwd=temp,env=env,stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            try:
                self.assertTrue(select.select([server.stderr],[],[],8)[0])
                address=server.stderr.readline().decode().strip()
                self.assertRegex(address, r'^http://127\.0\.0\.1:\d+/[\w-]{32}/intake$')
                p=subprocess.run(['/usr/bin/osascript','-l','JavaScript',
                                  str(ROOT/'tests/loopback.js'),'support'],input=address,
                                 text=True,cwd=temp,env=env,capture_output=True,timeout=45)
                self.assertEqual(p.returncode,0,p.stderr[-320:])
                self.assertEqual(p.stdout.strip(),'revised-then-withheld')
                self.assertFalse((Path(temp)/'state').exists())
            finally:
                server.terminate()
                server.wait(timeout=5)
                server.stderr.close()


if __name__ == '__main__':
    unittest.main(verbosity=2)
