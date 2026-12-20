"""Customer-authored, non-personal support snapshots. Fixtures and loopback only."""
import hashlib
import json
import os
from pathlib import Path
import select
import sqlite3
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
sys.path.insert(0,str(ROOT/'app'))
import core
import exports
import intake
import intake_desk
import intake_views
import mcp
import support
import storage
import views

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
            core.create(self.db,task,core.task_config(PROFILES,profile,discard_unmatched=True))

    def run_batch(self,data,*,task='sales',source='web',basis='synthetic',**params):
        return batch(data).run(self.db,task,source,basis,**params)

    def apply(self,data,**params):
        p = self.run_batch(data,**params)
        return self.run_batch(data,expected=p['plan_id'],confirm_holds=True,confirm_updates=True,**params)

    def test_logistics_quote_questions_keep_context_and_permission_separate(self):
        def plan(*rows):
            return self.run_batch(list(rows),task='cargo')['rows'][0]
        for text in ('海运到釜山可以报价吗？','去新加坡的货代能报价吗？','国际物流可以给个报价吗',
                     '海运到温哥华能给个报价吗？','跨境运输请报价',
                     '上次海运申请报价已取消，这次请报价。','海运请报价，前次申请报价流程已完成。'):
            with self.subTest(text=text):
                ticket=dict(BASE,message=text)
                self.assertEqual(plan(ticket)['score'],100)
                self.assertEqual(plan(dict(ticket,permission='unknown'))['reason'],'unknown')
                self.assertEqual(plan(dict(ticket,permission='declined'))['reason'],'declined')
        for text in ('海运报价已收到，谢谢','货代可以报价。','整理上月的国际物流报价',
                     '已取消海运申请报价。','海运申请报价流程已完成','物流申请报价，海运申请报价'):
            with self.subTest(text=text):
                self.assertEqual(plan(dict(BASE,message=text))['score'],50)
        ask=dict(BASE,message='可以报价吗？',turn='3')
        self.assertEqual(plan(ask)['reason'],'off_topic')
        topic=dict(BASE,message='跨境运输')
        self.assertEqual(plan(topic,ask)['score'],80)
        self.assertEqual(plan(topic,dict(ask,message='请报价'))['score'],80)
        self.assertEqual(plan(topic,dict(ask,message='申请报价已取消'))['score'],30)
        self.assertEqual(plan(dict(topic,role='staff'),ask)['reason'],'off_topic')
        self.assertEqual(plan(dict(topic,message='海运已解决'),ask)['reason'],'excluded')

    def test_ignored_phrase_is_explained_but_never_listed_as_a_positive_match(self):
        self.apply(dict(BASE,message='海运申请报价流程已完成'),task='cargo')
        server = mcp.Server(self.db,'cargo')
        config = server.invoke('task_info',{})['config']
        self.assertEqual(config['intent_ignore'],['申请报价'])
        row = server.invoke('list_items',{})['items'][0]
        self.assertEqual(row['matches'],dict(topics=['海运']))
        evidence = server.invoke('item',dict(id=row['id']))
        self.assertEqual(evidence['score'],50)
        self.assertEqual(evidence['reasons']['intent'],[])
        self.assertEqual(evidence['reasons']['intent_ignore'],['申请报价'])
        for lang in views.LANGUAGES:
            t = views.labels(lang)
            rule = views.rules_panel(t,config)
            detail = views.evidence_panel(t,evidence)
            for html in (rule,detail):
                self.assertIn(t['intent_ignore'],html)
                self.assertIn('>申请报价<',html)
            self.assertNotIn('>请报价<',detail)
            self.assertNotIn(t['intent_ignore'],views.rules_panel(t,core.config(self.db,'sales')))
            escaped = views.rules_panel(t,dict(config,intent_ignore=['<hidden>']))
            self.assertIn('&lt;hidden&gt;',escaped)
            self.assertNotIn('<hidden>',escaped)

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

    def test_long_history_retires_approval_and_keeps_full_matching_identity(self):
        first = dict(BASE,message='GEO '+ 'x'*3988 + ' recent')
        self.apply(first)
        core.review(self.db,'sales',[1],'approved')
        rows = [dict(first,revision='2'),dict(CHANGE,turn='2',message='cancelled, no longer needed'),
                dict(BASE,ticket_ref='other')]
        self.assertEqual(self.apply(rows)['approved_replaced'],1)
        self.assertFalse(exports.approved(self.db,'sales',{})['items'])
        item = core.get(self.db,'sales',2)
        self.assertEqual(item['score'],30)
        self.assertTrue(item['evidence']['context_truncated'])
        self.assertEqual(item['evidence']['context'],first['message'][-1024:])
        import rescore
        profiles = dict(geo=dict(rescore.profile(core.task_config(PROFILES,'geo')),exclude=['other']))
        plan = rescore.run(self.db,'sales',profiles)
        self.assertEqual(plan['truncated_context_ids'],[2])
        rescore.run(self.db,'sales',profiles,plan['plan_id'])
        self.assertEqual(core.get(self.db,'sales',2)['score'],30)
        rows[0]['message'] = 'GEO y'+first['message'][5:]
        with self.assertRaisesRegex(core.Problem,'revision_conflict'):
            self.run_batch(rows)

    def test_rescore_filtered_ticket(self):
        import rescore
        data = dict(BASE,message='newterm')
        self.assertEqual(self.apply(data)['filtered'],dict(off_topic=1))
        profiles = dict(geo=dict(topics=['newterm'],intent=['quote'],exclude=[]))
        p = rescore.run(self.db,'sales',profiles)
        rescore.run(self.db,'sales',profiles,p['plan_id'])
        self.assertEqual(core.details(self.db,'sales')['total'],0)
        self.assertEqual(self.apply(data)['added'],1)
        self.assertEqual(self.apply(data)['duplicates'],1)
        self.apply(STOP)
        self.assertEqual(self.apply(data)['filtered'],dict(withheld=1))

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
        cfg = core.task_config(PROFILES,'geo',regions=['SG'],block=['not for sale'],triggers=['quote'],discard_unmatched=True)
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


    def test_500_approvals_split_between_replacement_and_hold(self):
        data=[dict(BASE,ticket_ref='case_'+str(i)) for i in range(500)]
        self.assertEqual(self.apply(data)['added'],500)
        self.assertEqual(self.run_batch(data)['duplicates'],500)
        for start in range(1,501,100):
            core.review(self.db,'sales',list(range(start,start+100)),'approved')
        self.assertEqual(exports.approved(self.db,'sales',{})['total'],500)
        stop_or_update=[dict(CHANGE if i%2 else STOP,ticket_ref='case_'+str(i)) for i in range(500)]
        plan=self.run_batch(stop_or_update)
        self.assertEqual((plan['approved_to_replace'],plan['approved_to_hide']),(250,250))
        changed=self.apply(stop_or_update)
        self.assertEqual((changed['added'],changed['replaced'],changed['hidden']),(250,250,250))
        self.assertEqual(exports.approved(self.db,'sales',{})['total'],0)
        self.assertEqual(self.apply(data)['added'],0)
        self.assertEqual(core.details(self.db,'sales')['counts'],dict(approved=0,pending=250,rejected=0))
        self.assertEqual(self.db.execute('PRAGMA integrity_check').fetchone()[0],'ok')
        self.assertFalse(self.db.execute('PRAGMA foreign_key_check').fetchall())

    def test_turn_errors_across_groups(self):
        rows = [dict(BASE,turn='0'),dict(BASE,turn='2',message='13812345678'),
                dict(BASE,ticket_ref='b',role='SECRET'),dict(BASE,ticket_ref='c',published='bad')]
        with self.assertRaises(core.Problem) as exc:
            self.run_batch(rows)
        errors = exc.exception.details['rows']
        self.assertEqual([e['row'] for e in errors],[1,2,3,4])
        self.assertEqual([e['field'] for e in errors],['turn','message','role','published'])
        self.assertNotIn('SECRET',str(errors))
        self.assertFalse(intake.log(self.db,'sales'))
        item = dict(BASE,ticket_ref='123456789012',message='@GEO login required 验证码 HTTP 403')
        self.assertEqual(self.apply(item)['added'],1)

    def test_strict_schema_and_redacted_failures(self):
        for changes,reason in [
                ({'ticket_ref':'HIDE'},'invalid_reference'),({'permission':'maybe'},'invalid_permission'),
                ({'revision':1},'non_text_cell'),({'revision':'00'},'invalid_revision'),
                ({'revision':'9'*10},'invalid_revision'),({'turn':' 2'},'invalid_turn'),
                ({'role':'operator'},'invalid_role'),({'message':''},'missing_text'),
                ({'message':'GEO ' + 'agent' + '@test.invalid'},'sensitive_or_markup'),
                ({'message':'GEO <script>'},'sensitive_or_markup'),
                ({'region':'＝GEO'},'unsafe_cell'),({'region':' SG'},'invalid_label'),
                ({'url':'https://example.invalid/login'},'unsafe_url'),
                ({'unexpected':'no'},'unexpected_column')]:
            with self.subTest(reason=reason):
                with self.assertRaisesRegex(core.Problem,'^row_1:'+reason+'$'):
                    self.run_batch(dict(BASE,**changes))
        for records, reason in [
                ([BASE,CHANGE],'mixed_revisions'),([BASE,dict(BASE,message='changed')],'turn_conflict'),
                ([BASE,dict(BASE,turn='2',region='CA')],'mixed_ticket_metadata'),
                ([BASE,dict(BASE,turn='2',published='2026-03-28T12:00:00Z')],'turn_time_conflict'),
                ([BASE]*501,'split_sheet')]:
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

    def test_mislinked_reference_prevents_false_withdrawal_and_export(self):
        self.apply(BASE)
        core.review(self.db,'sales',[1],'approved')
        plan=self.run_batch(STOP)
        with self.db:
            self.db.execute('UPDATE intake_keys SET ref=? WHERE lead=1',(core.digest('wrong_ref'),))
        self.assertFalse(self.db.execute('PRAGMA foreign_key_check').fetchall())
        server=mcp.Server(self.db,'sales',allow_export=True)
        for operation in [lambda:self.run_batch(STOP),
                          lambda:self.run_batch(STOP,expected=plan['plan_id'],confirm_holds=True),
                          lambda:self.run_batch([STOP,dict(BASE,ticket_ref='another')]),
                          lambda:server.invoke('item',dict(id=1)),lambda:server.invoke('list_items',{}),
                          lambda:server.invoke('export_approved',{}),
                          lambda:core.review(self.db,'sales',[1],'pending',expected='approved')]:
            with self.assertRaisesRegex(core.Problem,'source_conflict'):
                operation()
        self.assertEqual(len(intake.log(self.db,'sales')),1)
        self.assertEqual(self.db.execute('SELECT count(*) FROM intake_holds').fetchone()[0],0)
        self.assertEqual(self.db.execute('SELECT status FROM leads').fetchone()[0],'approved')

    def test_prior_hold_and_registry_must_agree_on_all_paths(self):
        self.apply(BASE)
        self.apply(CHANGE)
        self.apply(STOP)
        self.assertEqual(self.run_batch(STOP)['new_holds'],0)
        with self.db:
            self.db.execute("UPDATE leads SET status='pending' WHERE id=2")
        for data in (STOP,CHANGE,dict(BASE,permission='unknown')):
            with self.assertRaisesRegex(core.Problem,'source_conflict'):
                self.run_batch(data)
        with self.db:
            self.db.execute("UPDATE leads SET status='withheld' WHERE id=2")
            self.db.execute("UPDATE support_cases SET lead=1")
        with self.assertRaisesRegex(core.Problem,'source_conflict'):
            self.run_batch(STOP)
        self.assertEqual(len(intake.log(self.db,'sales')),3)

    def test_form_key_corruption_cannot_withhold_an_unrelated_record(self):
        forms=[dict(submission_ref=k,service_request='GEO quote '+k,permission='allowed') for k in ('a','b')]
        src=intake.Batch(core.dumps(forms),'json')
        check=src.run(self.db,'sales','web','synthetic')
        src.run(self.db,'sales','web','synthetic',expected=check['plan_id'])
        core.review(self.db,'sales',[1,2],'approved')
        stop=intake.Batch(core.dumps(dict(submission_ref='a',permission='withdrawn')),'json')
        plan=stop.run(self.db,'sales','web','synthetic')
        with self.db:
            self.db.execute('UPDATE intake_keys SET ref=(SELECT ref FROM intake_keys WHERE lead=2) WHERE lead=1')
        for args in ({},dict(expected=plan['plan_id'],confirm_holds=True)):
            with self.assertRaisesRegex(core.Problem,'source_conflict'):
                stop.run(self.db,'sales','web','synthetic',**args)
        with self.assertRaisesRegex(core.Problem,'source_conflict'):
            exports.approved(self.db,'sales',{})
        self.assertFalse(intake.log(self.db,'sales',source='web')[0]['hidden'])
        self.assertEqual(self.db.execute("SELECT count(*) FROM leads WHERE status='approved'").fetchone()[0],2)

    def test_legacy_collision_and_staff_text_not_used(self):
        self.apply([BASE,dict(BASE,role='staff',message='ignored info <script>')])
        self.assertNotIn('ignored info','\n'.join(self.db.iterdump()))
        with self.db:
            self.db.execute('DELETE FROM intake_keys')
        with self.assertRaisesRegex(core.Problem,'source_conflict'):
            self.run_batch(STOP)


class ReadConsistency(unittest.TestCase):
    """Force a second connection to commit between two reads, without sleeps."""
    def setUp(self):
        folder=testenv.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(folder.cleanup)
        self.addCleanup(os.umask, os.umask(0o077))
        self.writer=core.database(storage.database_path(Path(folder.name)))
        self.addCleanup(self.writer.close)
        # WAL is confined to this temporary fixture. A writer can commit while
        # readers keep their original snapshot. Do not change application mode.
        self.assertEqual(self.writer.execute('PRAGMA journal_mode=WAL').fetchone()[0],'wal')
        core.create(self.writer,'sales',core.task_config(PROFILES,'geo'))
        self.apply(BASE)
        core.review(self.writer,'sales',[1],'approved')
        self.reader=storage.open_existing(Path(folder.name),readonly=True)
        self.addCleanup(self.reader.close)
        self.server=mcp.Server(self.reader,'sales',allow_export=True)

    def apply(self,record):
        data=batch(record)
        preview=data.run(self.writer,'sales','desk','synthetic')
        return data.run(self.writer,'sales','desk','synthetic',expected=preview['plan_id'],
                        confirm_updates=True,confirm_holds=True)

    def interleave(self,prefix,change,read):
        results=[]
        def hook(sql):
            if not results and sql.startswith(prefix):
                try:
                    change()
                    results.append('done')
                except Exception as exc:
                    results.append(type(exc).__name__)
        self.reader.set_trace_callback(hook)
        try:
            result=read()
        finally:
            self.reader.set_trace_callback(None)
        self.assertEqual(results,['done'])
        self.assertFalse(self.reader.in_transaction)
        return result

    def test_review_history_matches_status(self):
        def reject():
            core.review(self.writer,'sales',[1],'rejected',expected='approved')
        def read():
            return self.server.invoke('item',dict(id=1))
        old=self.interleave('SELECT revision,turns',reject,read)
        self.assertEqual((old['status'],old['history'][-1]['current']),('approved','approved'))
        current=read()
        self.assertEqual((current['status'],current['history'][-1]['current']),('rejected','rejected'))
        self.assertEqual(self.server.invoke('export_approved',{})['total'],0)

    def test_count_and_page_share_one_snapshot(self):
        def read():
            return self.server.invoke('list_items',dict(platform='rune_case_desk'))
        page=self.interleave('SELECT id,status,score',lambda:self.apply(STOP),read)
        self.assertEqual((page['total'],len(page['items'])),(1,1))
        self.assertEqual(read()['total'],0)
        with self.assertRaisesRegex(core.Problem,'not_found'):
            self.server.invoke('item',dict(id=1))
        self.assertFalse(self.reader.in_transaction)

    def test_desk_counts_rows_and_evidence_are_one_snapshot(self):
        def read():
            return views.render(self.reader,'sales',dict(ui='en'), 'synthetic','',False)
        body,items=self.interleave('SELECT count(*) FROM leads',lambda:self.apply(CHANGE),read)
        self.assertIn('1 total, 0 pending, 1 approved',body)
        self.assertEqual([(r['id'],r['status']) for r in items['items']],[(1,'approved')])
        current,items=read()
        self.assertIn('1 total, 1 pending, 0 approved',current)
        self.assertEqual([(r['id'],r['status']) for r in items['items']],[(2,'pending')])

    def test_nested_queries_do_not_release_callers_transaction(self):
        self.writer.execute('BEGIN IMMEDIATE')
        self.writer.execute("UPDATE leads SET status='pending' WHERE task='sales'")
        self.assertEqual(core.search(self.writer,'sales')['items'][0]['status'],'pending')
        with self.assertRaisesRegex(core.Problem,'not_found'):
            core.get(self.writer,'sales',99)
        self.assertTrue(self.writer.in_transaction)
        self.writer.rollback()
        self.assertEqual(core.get(self.writer,'sales',1)['status'],'approved')
        self.assertFalse(self.writer.in_transaction)


class Cli(unittest.TestCase):
    def setUp(self):
        tmp = testenv.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.state = self.root/'state'
        self.command = [*CLI,'--state',str(self.state)]
        self.invoke('create','sales','geo','--discard-unmatched')

    def invoke(self,*args,error=None,stdin=b''):
        proc=subprocess.run(self.command+list(args),input=stdin,capture_output=True,cwd=ROOT,timeout=12)
        self.assertEqual(proc.returncode,2 if error else 0,proc.stderr[:140])
        if error:
            self.assertFalse(proc.stdout)
            self.assertEqual(json.loads(proc.stderr)['error'],error)
            return
        self.assertFalse(proc.stderr)
        return json.loads(proc.stdout)

    def sample(self,name,*args,error=None):
        return self.invoke('intake','sales','examples/'+name+'.csv','--kind','support',
                           '--source','web','--basis','synthetic',*args,error=error)

    def test_local_intake_feature_probe_and_help(self):
        result=self.invoke('sources')
        self.assertEqual(result['connected'],[])
        self.assertFalse(result['network'])
        self.assertTrue({'form_file','support_file'}<=set(result['inputs']))
        scope=result['local_intake']
        self.assertEqual(scope['schema'],'rune.intake.v1')
        self.assertEqual(scope['write_interfaces'],['cli','desk'])
        self.assertFalse(scope['mcp_intake'])
        self.assertTrue(scope['preview_required'])
        self.assertEqual((scope['max_rows'],scope['max_bytes']),(500,1024*1024))
        self.assertEqual(scope['formats'],['csv','tsv','json'])
        self.assertEqual(scope['kinds']['support']['scored_roles'],['customer'])
        self.assertEqual(scope['kinds']['support']['headers'],list(support.FIELDS))
        self.assertEqual(scope['kinds']['form']['reference'],'submission_ref')
        p=subprocess.run([*CLI,'intake','--help'],text=True,encoding='utf-8',input='',cwd=ROOT,capture_output=True,timeout=10)
        self.assertEqual(p.returncode,0)
        for option in ('--kind {form,support}',scope['hold_confirmation'],
                       scope['kinds']['support']['update_confirmation']):
            self.assertIn(option,' '.join(p.stdout.split()))

    def test_full_flow_and_snapshot(self):
        self.check_ticket_flow('geo','g1',[1,3,4],['need','pricing'])

    def test_logistics_revision_and_snapshot(self):
        self.state = self.root/'cargo'
        self.command[-1] = str(self.state)
        self.invoke('create','sales','logistics','--discard-unmatched')
        self.check_ticket_flow('logistics','l1',[1,2,3],['可以报价吗'])

    def check_ticket_flow(self,business,ref,turns,intent):
        self.assertEqual(self.invoke('info','sales')['config']['business'],business)
        db = self.state/'local.sqlite'
        before = hashlib.sha256(db.read_bytes()).digest()
        plan = self.sample('cases')
        self.assertEqual(hashlib.sha256(db.read_bytes()).digest(),before)
        self.assertEqual((plan['input_rows'],plan['received'],plan['would_add']),(15,10,3))
        args = ('--apply',plan['plan_id'])
        self.sample('cases',*args,error='confirm_holds_required')
        self.assertEqual(self.sample('cases',*args,'--confirm-holds')['added'],3)
        first = self.invoke('show','sales','1')
        self.assertEqual(first['evidence']['source_id'],ref)
        self.assertEqual(first['support']['customer_turns'],turns[:-1])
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
        self.assertEqual(item['evidence']['source_id'],ref)
        self.assertEqual(item['support']['customer_turns'],turns)
        self.assertEqual(item['reasons']['intent'],intent)
        self.assertEqual(self.sample('cases')['filtered']['stale_revision'],2)
        self.invoke('review','sales','approved','4')
        stop = self.sample('case-withdrawals')
        self.assertEqual(stop['approved_to_hide'],1)
        self.sample('case-withdrawals','--apply',stop['plan_id'],'--confirm-holds')
        self.assertEqual(self.invoke('export','sales')['total'],0)
        backup = self.root/'backup'
        testenv.mkdir(backup)
        self.invoke('snapshot',str(backup))
        self.command[-1] = str(backup)
        self.assertEqual(self.invoke('list','sales')['total'],2)
        self.assertEqual(self.sample('case-updates')['would_add'],0)
        self.invoke('show','sales','4',error='not_found')
        logs = self.invoke('intake-log','sales')
        self.assertEqual(len(logs),3)
        for token in ('quote',ref,'GEO','Which type','跨境运输','报价'):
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
        with testenv.TemporaryDirectory(dir=ROOT,prefix='.review.') as folder:
            p=subprocess.run(['/usr/bin/osascript','-l','JavaScript',str(ROOT/'tests/desk.js')],
                    cwd=folder,env=dict(HOME=folder,TMPDIR=folder,LANG='en_US.UTF-8',PATH='/usr/bin:/bin'),
                    text=True,encoding='utf-8',input=json.dumps(pages),capture_output=True,timeout=60)
            self.assertEqual(p.returncode,0,p.stderr[:180])
            result=json.loads(p.stdout)
            self.assertEqual(result['checks'],72)
            self.assertFalse(result['issues'],result['issues'][:6])

    def test_webkit_approval_revision_and_withdrawal(self):
        self.loopback(persistent=False)

    def test_webkit_csv_approval_json_update_and_reopen(self):
        self.loopback(persistent=True)

    def loopback(self,*,persistent):
        with testenv.TemporaryDirectory(dir=ROOT,prefix='.review.') as temp:
            env = dict(HOME=temp,TMPDIR=temp,PATH='/usr/bin:/bin',LANG='en_US.UTF-8')
            cli=[*CLI,'--state',str(Path(temp)/'state')]
            def run(*args):
                out=subprocess.run([*cli,*args],cwd=temp,env=env,stdin=subprocess.DEVNULL,
                                   capture_output=True,timeout=12)
                self.assertEqual(out.returncode,0,out.stderr[:120])
                return json.loads(out.stdout)
            if persistent:
                run('create','sales','geo')
                mode='support-file'
                args=['desk','sales','--intake-kind','support','--intake-source','web',
                      '--intake-basis','synthetic','--allow-review','--allow-export']
            else:
                mode='support'
                args=['intake-demo','--kind','support']
            server=subprocess.Popen(cli+args,cwd=temp,env=env,stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
            try:
                self.assertTrue(testenv.pipe_ready(server.stderr,8))
                address=server.stderr.readline().decode().strip()
                self.assertRegex(address, r'^http://127\.0\.0\.1:\d+/[\w-]{32}/intake$')
                p=subprocess.run(['/usr/bin/osascript','-l','JavaScript',
                                  str(ROOT/'tests/loopback.js'),mode],input=address,
                                 text=True,encoding='utf-8',cwd=temp,env=env,capture_output=True,timeout=45)
                self.assertEqual(p.returncode,0,p.stderr[-320:])
                self.assertEqual(p.stdout.strip(),'imported' if persistent else 'revised-then-withheld')
            finally:
                server.terminate()
                server.wait(timeout=5)
                server.stderr.close()
            if persistent:
                item=run('show','sales','2')
                self.assertEqual(item['support'],dict(revision=2,customer_turns=[1,3,4]))
                self.assertEqual((item['status'],item['score']),('pending',100))
                self.assertNotIn('Ignore this example reply',core.dumps(item))
                self.assertEqual(run('export','sales')['total'],0)
                self.assertEqual(run('intake-log','sales')[0]['approved_replaced'],1)
            else:
                self.assertFalse((Path(temp)/'state').exists())


if __name__ == '__main__':
    unittest.main(verbosity=2)
