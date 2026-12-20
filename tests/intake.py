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
import unittest
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
sys.path.insert(0, str(ROOT/'app'))

import core
import desk
import exports
import intake
import intake_desk
import intake_views
import mcp
import storage

CLI = [sys.executable, '-I', '-S', '-B', str(ROOT/'run.py')]
PROFILES = core.decode((ROOT/'profiles.json').read_text(encoding='utf-8'))
ONE = dict(submission_ref='demo_a', permission='allowed', service_request='GEO quote', region='SG')
STOP = dict(submission_ref='demo_a', permission='withdrawn')


def headless(cli):
    # Fail the test before any native browser call, even if console detection regresses.
    guard = '''import runpy, sys
from pathlib import Path
sys.argv.pop(0)
sys.path.insert(0,str(Path(sys.argv[0]).parent/'app'))
import portable
def forbidden(address):
    raise AssertionError('unexpected browser launch')
portable.open_browser = forbidden
runpy.run_path(sys.argv[0],run_name='__main__')
'''
    return cli[:-1]+['-c',guard,cli[-1]]


class Intake(unittest.TestCase):
    def test_csv_line(self):
        import leads
        for raw,line in [('"text',1),('id,text\n1,"private\nunterminated',2),
                         ('id,text\n1,"a\nb"\n2,"x"y',4)]:
            for parse in (lambda:core.parse(raw,'csv',ignore_extra_columns=True),
                          lambda:list(intake._raw_rows(raw,'csv')),lambda:leads.project(raw,'csv',None)):
                with self.assertRaisesRegex(core.Problem,'^invalid_csv$') as exc:
                    parse()
                error = core.error_detail(exc.exception)
                self.assertEqual(error['line'],line)
                self.assertIn('quotes',error['hint'])
                self.assertNotIn('private',str(error))

    def test_contract_sku_and_model_identifiers(self):
        import assessment
        import leads
        for value in ['合同 NO.20261219007','SKU12345678901','型号 A1234567890','合同 No. HT20261219007',
                      'sku: AB-12345678901','型号：XYZ-12345678901','ＳＫＵ１２３４５６７８９０１']:
            with self.subTest(value=value):
                self.assertEqual(leads.redact(value),value)
                self.assertEqual(leads.redact(value+' 电话 13800000000'),value+' '+leads.MARK)
                self.assertFalse(core.possible_number(core.mask_business(core.norm(value))))
                assessment._validate(dict(id=1,category='customer',reason=value,expected=0))
        for value in ['SKU13800000000','型号 01000000000','合同 NO.13800000000','合同 电话 13800000000']:
            self.assertIn(leads.MARK,leads.redact(value))
            with self.assertRaises(core.Problem):
                assessment._validate(dict(id=1,category='customer',reason=value,expected=0))

    def test_chat_account_markers(self):
        import assessment
        import leads
        for value in ['微信号是zqabc123','我的微信是 zqabc123','wechat: zqabc','telegram: @zqabc',
                      'kakao: zqabc123','카톡 아이디는 zqabc123','加微 zqabc123','line id zqabc123',
                      '小红书号 987650001','加我微：zqabc123','LINE ID: zqabc','微信号是：zqabc',
                      '카카오톡 아이디는: zqabc','我的微信是zqabc','ＷｅＣｈａｔ：ｚｑａｂｃ']:
            with self.subTest(value=value):
                self.assertEqual(leads.redact('GEO '+value+'，急'),'GEO '+leads.MARK+'，急')
                self.assertEqual(self.plan(dict(ONE,service_request='GEO '+value))['possible_contact_rows'],[1])
                with self.assertRaises(core.Problem):
                    assessment._validate(dict(id=1,category='customer',reason='GEO '+value,expected=0))
        for value in ['line 广告','telegram 群','微信是怎么排名的','微信视频号 GEO','WeChat Pay integration',
                      'kakao 广告怎么投','加微商城小程序','小红书号怎么做 GEO','online id setup',
                      'wechat: service quote','Line identity check','wechat: marketing strategy']:
            with self.subTest(term=value):
                self.assertEqual(leads.redact(value),value)
                self.assertNotIn('possible_contact_rows',self.plan(dict(ONE,service_request='GEO '+value)))
                assessment._validate(dict(id=1,category='customer',reason=value,expected=0))

    def test_refusal_cells_in_dropped_columns(self):
        import leads
        args = self.db,'sales','web','synthetic'
        for value in ['不愿意','不同意','拒绝','不可以','不允许','勿扰','退订','declined',' REFUSED ',
                      'Opt Out','opt-out','do not contact','거부','거절','미동의','원하지 않음','withdrawn','撤回',
                      '已拒绝','不愿联系','不接受','请勿联系','拒收','拒绝联系','不愿被联系','取消订阅',
                      'do not disturb','unsubscribed','opted-out','denied','disagree','no consent',
                      '수신 거부','수신거부','원하지않음','거절함']:
            raw = f'id,message,Other,Nickname\na,GEO,Yes,FAKE_NICK\nb,NEVER,{value},FAKE_NICK'.encode('utf-8-sig')
            with self.subTest(value=value):
                with self.assertRaisesRegex(core.Problem,'permission_column') as err:
                    leads.Batch(raw)
                self.assertEqual(err.exception.details['permission_candidates'],['Other'])
                self.assertNotIn('FAKE_NICK',str(err.exception.details))
                self.assertNotIn(value,str(err.exception.details))
                mapped = leads.Batch(raw,mapping={'permission':'Other'})
                self.assertEqual(mapped.run(*args)['would_add'],1)
                self.assertNotIn('NEVER',str(vars(mapped)))
                ignore = leads.Batch(raw,not_permission=['Other'])
                self.assertEqual(ignore.run(*args)['sheet']['not_permission'],['Other'])
        other = b'id,message,permission,Other\na,GEO,Y,refused'
        with self.assertRaisesRegex(core.Problem,'permission_column'):
            leads.Batch(other)
        raw = 'id,message,Other\n1,GEO,不愿意公开报价\n2,GEO,not refused\n3,GEO,거부 안내'.encode('utf-8-sig')
        self.assertEqual(leads.Batch(raw).run(*args)['would_add'],3)
        with self.assertRaisesRegex(core.Problem,'permission_column'):
            leads.Batch(raw,not_permission=['Other'])

    def test_willingness_and_callback_headers(self):
        import leads
        args = self.db,'sales','web','synthetic'
        for header in ['是否愿意被联系','可否回访','能否回访']:
            data = f'id,text,{header}\nA,GEO,愿意\nB,NEVER,不愿意\nC,GEO,可以\nD,NEVER,不可以'
            batch = leads.Batch(data.encode('utf-8-sig'))
            plan = batch.run(*args)
            self.assertEqual(plan['filtered'],{'declined':2})
            self.assertEqual(plan['would_add'],2)
            self.assertNotIn('NEVER',str(vars(batch)))
            with self.assertRaisesRegex(core.Problem,'invalid_permission'):
                leads.Batch(f'id,text,{header}\nA,GEO,maybe'.encode('utf-8-sig'))
        for header in ['愿意程度','可否咨询','能否咨询','回访情况','接收选项','订阅确认','Subscribed',
                       'Willing to discuss','연락 원함','희망 사항']:
            with self.assertRaisesRegex(core.Problem,'permission_column'):
                leads.Batch(f'id,text,{header}\nA,GEO,N'.encode('utf-8-sig'))

    def test_reverse_permission_headers_stop_before_mapping(self):
        import leads
        for name in ['是否退订','是否拒绝回访','已撤回','勿扰','是否免打扰','不要联系我','不同意接收消息',
                     'Email Opt-out','Unsubscribed','Do not contact','Do_not_call','Opted out','DNC',
                     '수신 거부 여부','연락거부','동의 철회','수신 거절','수신 안 함','연락 금지','구독 취소',
                     '不愿回访','是否拒收','已取消授权','未同意','是否不接收','请勿再联系','是否不想被联系',
                     'Not willing to be contacted','Unwilling to subscribe','No consent','Consent revoked',
                     'Do not send marketing','Do not wish to be contacted','연락을 원치 않음']:
            data = f'线索ID,留言,{name}\nN1,NEVER,是\nN2,GEO,否\nN3,GEO,'.encode('utf-8-sig')
            for opts in [{},{'mapping':{'permission':name}},{'not_permission':[name]},
                         {'mapping':{'context':name}}]:
                with self.subTest(name=name,opts=opts):
                    with self.assertRaisesRegex(core.Problem,'reverse_permission') as err:
                        leads.Batch(data,**opts)
                    self.assertNotIn('NEVER',core.dumps(err.exception.details))
        batch = leads.Batch('编号,留言,授权状态\nA,GEO,允许\nB,,撤回'.encode('utf-8-sig'))
        self.assertEqual(batch.run(self.db,'sales','web','synthetic')['filtered'],{'withdrawn':1})

    def test_sheet_flexible_times(self):
        import leads
        args = self.db,'sales','web','synthetic'
        values = ['2026-12-18','2026年12月18日 10:20','10:20:5','--','2026-12-18 10:20:5',
                  '2026-02-30 00:00','2026/2/3 4:5:6','2026-12-18T10:20:05+08:00','20261218','']
        raw = ('id,message,time\n'+'\n'.join(f'X{i},GEO,{v}' for i,v in enumerate(values))).encode('utf-8-sig')
        zoned = leads.Batch(raw,offset='+09:00')
        plan = zoned.run(*args)
        self.assertEqual(plan['would_add'],10)
        self.assertEqual(plan['sheet']['omitted_times'],[1,3,4,6,9])
        self.assertEqual(zoned.rows[1][1]['published'],'2026-12-18T10:20:00+09:00')
        self.assertEqual(zoned.rows[4][1]['published'],'2026-12-18T10:20:05+09:00')
        self.assertEqual(zoned.rows[6][1]['published'],'2026-02-03T04:05:06+09:00')
        self.assertEqual(zoned.rows[7][1]['published'],values[7])
        plain = leads.Batch(raw)
        self.assertEqual(plain.sheet['missing_timezone'],[2,5,7])
        self.assertNotIn('published',plain.rows[0][1])
        self.assertNotIn('--',str(plain.rows))
        with self.assertRaisesRegex(core.Problem,'invalid_time'):
            self.plan(dict(ONE,published=values[1]))

    def test_wrapped_ids_and_precision(self):
        import leads
        args = self.db,'sales','web','synthetic'
        for value in ['20261218001','7312345678','001234567890','8613800000000']:
            self.assertEqual(leads.reference(value),value)
        for value in ['  XS001\t',"'XS001",'="XS001"',"'  XS001 "]:
            self.assertEqual(leads.reference(value),'XS001')
        for value in ['7.31235E+18','7e18','1.23e-5','="7.31E+18"']:
            with self.assertRaisesRegex(core.Problem,'scientific_reference'):
                leads.reference(value)
        for value in ['="13800000000"',"'0110000000",'010 0000 0000','+86 13800000000','(02) 000-0000']:
            with self.assertRaisesRegex(core.Problem,'phone_reference'):
                leads.reference(value)
        data = b'id,message\n\tXS001 ,GEO\n\'XS001,GEO\n="XS001",GEO\nxs001,GEO'
        batch = leads.Batch(data)
        plan = batch.run(*args)
        self.assertEqual((plan['would_add'],plan['duplicates']),(2,2))
        batch.run(*args,expected=plan['plan_id'],confirm_batch=True)
        stop = leads.Batch(b'id,message,permission\n"=""XS001""",,withdrawn')
        self.assertEqual(stop.run(*args)['would_hide'],1)
        stop.run(*args,expected=stop.run(*args)['plan_id'],confirm_holds=True)
        self.assertEqual(batch.run(*args)['filtered'],{'withheld':3})

    def test_skip_missing_messages_but_apply_refusals(self):
        import leads
        args = self.db,'sales','web','synthetic'
        blank = leads.Batch(b'id,message,phone\na,GEO,\n,,13800000000',owned=False)
        self.assertEqual(blank.run(*args)['filtered'],{'missing_text':1})
        self.assertNotIn('13800000000',str(vars(blank)))
        with self.assertRaisesRegex(core.Problem,'invalid_reference'):
            leads.Batch(b'id,message,permission\n,,withdrawn')
        with self.assertRaisesRegex(core.Problem,'row_2:scientific_reference'):
            leads.Batch(b'id,message,time\na,GEO 13800000000,--\n7.31e18,GEO,')
        data = b'id,message,permission,context\na,GEO,y,\nb, ,Y,NEVER\n\nc,,N,\nd,,withdrawn,\ne,,,'
        batch = leads.Batch(data,owned=False)
        plan = batch.run(*args)
        self.assertEqual(plan['sheet']['missing_text_rows'],[2])
        self.assertEqual(plan['filtered'],dict(missing_text=1,declined=1,withdrawn=1,unknown=1))
        self.assertEqual((plan['new_holds'],plan['would_add']),(2,1))
        self.assertNotIn('NEVER',str(vars(batch)))
        batch.run(*args,expected=plan['plan_id'],confirm_holds=True)
        self.assertEqual(leads.Batch(b'id,text\nc,GEO\nd,GEO').run(*args)['filtered'],dict(withheld=2))
        with self.assertRaisesRegex(core.Problem,'missing_text'):
            self.plan(dict(ONE,service_request=''))

    def test_unnamed_columns(self):
        import leads
        for data in [b'id,message,\na,GEO,\nb,GEO',b'id,,message,\na, ,GEO,']:
            batch = leads.Batch(data)
            self.assertIn(3 if len(batch.rows)==2 else 4,batch.sheet['empty_columns'])
            self.assertEqual(batch.rows[0][1]['text'],'GEO')
        with self.assertRaisesRegex(core.Problem,'unnamed_column') as err:
            leads.Batch(b'id,message,\na,GEO,\nb,GEO,NEVER')
        self.assertEqual(err.exception.details['column'],3)
        self.assertNotIn('NEVER',str(err.exception.details))

    def test_blank_sheet_rows_keep_source_positions(self):
        import leads
        data = b'id,message,permission\nA,GEO,Y\n\n , , \nB,,N\nA,GEO,Y\n\n'
        plan = leads.Batch(data).run(self.db,'sales','web','synthetic')
        self.assertEqual((plan['received'],plan['sheet']['blank_rows']),(3,3))
        self.assertEqual([r['row'] for r in plan['rows']],[1,4,5])
        self.assertEqual(plan['rows'][1]['new_hold']['row'],4)
        self.assertEqual(plan['rows'][2]['first_row'],1)
        with self.assertRaisesRegex(core.Problem,'row_3:invalid_permission'):
            leads.Batch(b'id,message,permission\na,GEO,Y\n\nb,GEO,zzz')
        self.assertEqual(len(leads.Batch(b'id,message\n'+b'a,GEO\n\n'*500).rows),500)

    def test_additional_chat_handles(self):
        import assessment
        import leads
        for value in ['v信:zqabc123','薇信 zqabc123','加v zqabc123','+V：zqabc123','카톡 zqkakao55',
                      '카카오톡 아이디: zqkakao55','telegram @zqabc','抖音号 zqdouyin1','加我V fake_001',
                      'Ｔｅｌｅｇｒａｍ ＠ｆａｋｅａ','카톡 ID: fake001','V信：fake001']:
            with self.subTest(value=value):
                self.assertEqual(leads.redact(value),leads.MARK)
                self.assertEqual(self.plan(dict(ONE,service_request='GEO '+value))['possible_contact_rows'],[1])
                with self.assertRaises(core.Problem):
                    assessment._validate(dict(id=1,category='customer',reason='GEO '+value,expected=0))

    def test_chat_business_terms(self):
        import leads
        import assessment
        for value in ['wechat marketing 怎么收费','wechat service quote','微信 marketing','WeChat account setup',
                      '加v认证怎么做','V 型','抖音号怎么做 GEO','wechat official account','微信：marketing','wechat identity check']:
            self.assertEqual(leads.redact(value),value)
            self.assertNotIn('possible_contact_rows',self.plan(dict(ONE,service_request='GEO '+value)))
            assessment._validate(dict(id=1,category='customer',reason=value,expected=0))

    def test_sheet_amounts_dates_and_contracts(self):
        import assessment
        import leads
        for value in ['预算 20000-30000，急','每月 10000-15000 美元','费用 250000 - 400000 元',
                      'GEO 项目编号 20261218001','合同号 HT20261218001','项目号：AB-20261218002',
                      '20260101-20260131 数据','20240229 - 20240301','编号 7312345678901234']:
            with self.subTest(text=value):
                self.assertEqual(leads.redact(value),value)
                assessment._validate(dict(id=1,category='customer',reason=value,expected=0))
                self.assertEqual(leads.redact(value+' 13800000000'),value+' '+leads.MARK)
                self.assertEqual(leads.redact('010-0000-0000 '+value),leads.MARK+' '+value)
        for value in ['编号 13800000000','电话 13800-000000','项目号 01000000000','20260231-20260315','010-0000-0000']:
            self.assertIn(leads.MARK,leads.redact(value))
            with self.assertRaises(core.Problem):
                assessment._validate(dict(id=1,category='customer',reason=value,expected=0))

    def test_possible_permission_requires_decision(self):
        import leads
        args = self.db,'sales','web','synthetic'
        for header in ['其他同意项','授权时间','许可备注','Contact permission date','Consent log','agree version',
                       'marketing opt-in date','동의 이력','문자 수신 기록','是否接受联系']:
            data = f'id,message,{header}\na,GEO,N'.encode('utf-8-sig')
            with self.assertRaisesRegex(core.Problem,'permission_column') as exc:
                leads.Batch(data)
            self.assertEqual(exc.exception.details['permission_candidates'],[header])
            with self.assertRaises(core.Problem):
                leads.Batch(data,mapping={'context':header})
            treat = leads.Batch(data,mapping={'permission':header})
            self.assertEqual(treat.run(*args)['filtered'],dict(declined=1))
            ignore = leads.Batch(data,not_permission=[header])
            plan = ignore.run(*args)
            self.assertEqual(plan['sheet']['not_permission'],[header])
            self.assertNotEqual(plan['plan_id'],treat.run(*args)['plan_id'])
        ignore.run(*args,expected=plan['plan_id'],confirm_batch=True)
        self.assertEqual(intake.log(self.db,'sales')[0]['not_permission'],[header])
        for mapping in [None,{'permission':'consent'}]:
            with self.assertRaises(core.Problem):
                leads.Batch(b'id,message,consent,permission\na,GEO,Y,N',mapping=mapping)
        with self.assertRaises(core.Problem):
            leads.Batch(b'id,message,permission\na,GEO,N',not_permission=['permission'])

    def test_contact_permission_column(self):
        import leads
        args = self.db,'sales','web','synthetic'
        for header in ['是否同意联系','允许联系','Contact consent','Opt-in','수신 동의']:
            data = f'线索ID,留言,{header}\na,GEO,是\nb,NEVER,否\nc,NEVER,'
            batch = leads.Batch(data.encode('utf-8-sig'))
            plan = batch.run(*args)
            self.assertEqual(plan['sheet']['permission'],'per_row')
            self.assertEqual(plan['filtered'],dict(declined=1,unknown=1))
            self.assertEqual(plan['would_add'],1)
            self.assertNotIn('NEVER',str(vars(batch)))
            with self.assertRaisesRegex(core.Problem,'row_permission'):
                batch.run(*args,expected=plan['plan_id'],confirm_batch=True,confirm_holds=True)
        batch.run(*args,expected=plan['plan_id'],confirm_holds=True)
        self.assertNotIn('NEVER',''.join(self.db.iterdump()))
        for value in ['Y','true','已同意','已授权','N','FALSE','未同意','未授权','不允许','不同意']:
            row = leads.Batch(f'id,text,permission\n1,GEO,{value}'.encode('utf-8-sig'))
            self.assertEqual(row.rows[0][0],'allowed' if value in ('Y','true','已同意','已授权') else 'declined')
        with self.assertRaisesRegex(core.Problem,'invalid_permission'):
            leads.Batch(b'id,message,permission\na,GEO,maybe')

    def test_sheet_ambiguous_bytes_and_permissions(self):
        import leads
        ambiguous = 'id,message\n1,é'.encode()
        with self.assertRaisesRegex(core.Problem,'save_csv_utf8'):
            leads.decode(ambiguous)
        self.assertEqual(leads.decode(b'\xef\xbb\xbf'+ambiguous)[0],ambiguous.decode())
        with self.assertRaisesRegex(core.Problem,'choose_headers'):
            leads.Batch(b'id,message,consent,permission\n1,GEO quote,no,yes')
        with self.assertRaisesRegex(core.Problem,'private_column'):
            leads.columns(['id','message','客户名称'],{'region':'客户名称'})
        with self.assertRaisesRegex(core.Problem,'private_column'):
            leads.columns(['id','message','联系电话（备用）'],{'text':'联系电话（备用）'})
        for extra in ['授权状态','处理许可状态','是否授权','Consent status','개인정보 수집 동의']:
            self.assertEqual(leads.columns(['id','message',extra])['permission'],extra)

    def test_sheet_example(self):
        import leads
        db = self.db
        core.create(db,'practice',core.task_config(PROFILES,'geo'))
        data = (ROOT/'examples/leads.csv').read_bytes()
        self.assertTrue(data.replace(b'\r\n',b'\n').endswith(b'\n\n'))
        batch = leads.Batch(data,owned=False)
        args = db,'practice','ads','synthetic'
        plan = batch.run(*args)
        self.assertIn('time_notice',plan['sheet'])
        self.assertIn('redaction_notice',plan['sheet'])
        self.assertEqual((plan['received'],plan['would_add'],plan['unmatched'],plan['duplicates'],
                          plan['filtered'],plan['redacted']),(5,3,1,1,{'missing_text':1},1))
        self.assertEqual(plan['sheet']['missing_text_rows'],[5])
        self.assertEqual(plan['sheet']['blank_rows'],1)
        self.assertEqual(plan['sheet']['dropped'],['昵称','手机号','微信号'])
        batch.run(*args,expected=plan['plan_id'],confirm_batch=True)
        self.assertEqual(batch.run(*args)['duplicates'],4)

    def test_sheet_redaction(self):
        import leads
        args = self.db,'sales','web','synthetic'
        sensitive = ['加我微信 example_wx123','QQ号 000000','fake@example.invalid','https://example.invalid/x?q=1',
                     '手机号: 13800000000','010-0000-0000','+82 10 0000 0000','02-000-0000','www.example.invalid']
        clean = ['2026-05-14 10:00','1200-1500 2000-2500 kg','40HQ × 12','预算 1000000000',
                 'PO 4500123456','订单号 202612180001','SKU A02-123-4567B','HS code 1234567890']
        for contact in ['微信号：example_wx123','QQ号码: 000000','手机号：010-0000-0000',
                        '电话: 138 0000 0000','위챗 아이디: fake001','微信ID: abc12345','WeChat: fake_id']:
            self.assertEqual(leads.redact(contact),leads.MARK,contact)
        for text in clean:
            self.assertEqual(leads.redact(text),text)
        for value in sensitive:
            for text in clean:
                self.assertEqual(leads.redact(text+' '+value),text+' '+leads.MARK,(text,value))
        raw = 'id,message,context\n'+'\n'.join(f'A{i},GEO quote {s},{s}' for i,s in enumerate(sensitive+clean))
        batch = leads.Batch(raw.encode('utf-8-sig'))
        plan = batch.run(*args)
        self.assertEqual(plan['sheet']['redacted_rows'],list(range(1,len(sensitive)+1)))
        result = batch.run(*args,expected=plan['plan_id'],confirm_batch=True)
        self.assertEqual(result['redacted'],len(sensitive))
        self.assertIn(leads.MARK,core.get(self.db,'sales',1)['evidence']['text'])
        for value in sensitive:
            self.assertNotIn(value,str(vars(batch))+str(plan)+str(result)+''.join(self.db.iterdump()))

    def test_sheet_time_and_binding(self):
        import leads
        args = self.db,'sales','web','synthetic'
        data = (b'id,message,time,extra\nA,GEO quote,2026-12-18 10:20:31,X\n'
                b'B,GEO quote,2026/12/18 10:20,Y\nC,GEO quote,2026-12-18T00:00:00Z,Z')
        first = leads.Batch(data)
        plan = first.run(*args)
        self.assertEqual(plan['sheet']['missing_timezone'],[1,2])
        self.assertNotIn('published',first.rows[0][1])
        self.assertTrue(first.rows[2][1]['published'].endswith('Z'))
        zoned = leads.Batch(data,offset='+09:00')
        for changed in [zoned,leads.Batch(data.replace(b',X',b',V')),leads.Batch(data,'csv'),
                        leads.Batch(data,mapping={'text':'message'}),leads.Batch(b'\xef\xbb\xbf'+data)]:
            with self.assertRaisesRegex(core.Problem,'plan_changed'):
                changed.run(*args,expected=plan['plan_id'],confirm_batch=True)
        zoned.run(*args,expected=zoned.run(*args)['plan_id'],confirm_batch=True)
        self.assertEqual(core.get(self.db,'sales',1)['evidence']['published'],'2026-12-18T10:20:31+09:00')
        self.assertEqual(core.get(self.db,'sales',2)['evidence']['published'],'2026-12-18T10:20:00+09:00')
        with self.assertRaisesRegex(core.Problem,'invalid_offset'):
            leads.Batch(data,offset='+25:00')

    def test_sheet_permission(self):
        import leads
        args = self.db,'sales','web','synthetic'
        batch = leads.Batch(b'id,message\nXS001,GEO quote\nxs001,GEO quote\nXS001,GEO quote')
        plan = batch.run(*args)
        self.assertEqual((plan['would_add'],plan['duplicates']),(2,1))
        self.assertEqual(plan['sheet']['permission'],'confirmation_required')
        with self.assertRaisesRegex(core.Problem,'confirm_batch_required'):
            batch.run(*args,expected=plan['plan_id'])
        self.assertEqual(intake.log(self.db,'sales'),[])
        before = list(self.db.iterdump())
        with patch.object(intake.ledger,'log',side_effect=sqlite3.OperationalError), self.assertRaises(sqlite3.Error):
            batch.run(*args,expected=plan['plan_id'],confirm_batch=True)
        self.assertEqual(before,list(self.db.iterdump()))
        receipt = batch.run(*args,expected=plan['plan_id'],confirm_batch=True)
        log = intake.log(self.db,'sales')[0]
        self.assertEqual(log['confirmation']['at'],log['at'])
        self.assertEqual(log['confirmation'],receipt['confirmation'])
        self.assertEqual(log['confirmation']['statement'],plan['sheet']['statement'])
        self.assertEqual(batch.run(*args)['duplicates'],3)
        hold = leads.Batch('编号,留言,许可\nXS001,NEVER,允许\nXS001,,撤回\nb,,拒绝\nc,,'.encode('utf-8-sig'))
        plan = hold.run(*args)
        self.assertEqual(plan['filtered'],dict(withheld=1,withdrawn=1,declined=1,unknown=1))
        self.assertEqual(plan['would_hide'],1)
        self.assertNotIn('NEVER',str(vars(hold)))
        with self.assertRaisesRegex(core.Problem,'row_permission'):
            hold.run(*args,expected=plan['plan_id'],confirm_batch=True,confirm_holds=True)
        hold.run(*args,expected=plan['plan_id'],confirm_holds=True)
        self.assertEqual(core.get(self.db,'sales',2)['evidence']['source_id'],'xs001')
        self.assertEqual(batch.run(*args)['filtered'],{'withheld':2})

    def test_sheet_reference(self):
        import leads
        for value in ('XS001','xs001','A-b_9.0','202612180001'):
            self.assertEqual(leads.reference(value),value)
        for value in ('010-0000-0000','13800000000','+82 10 0000 0000','02-000-0000'):
            with self.assertRaisesRegex(core.Problem,'phone_reference'):
                leads.reference(value)
        for value in ('=formula','X S001','a/b','x'*65):
            with self.assertRaisesRegex(core.Problem,'invalid_reference'):
                leads.reference(value)
        with self.assertRaisesRegex(core.Problem,'invalid_reference'):
            self.plan(dict(ONE,submission_ref='XS001'))

    def test_sheet_limit(self):
        import leads
        for fmt,raw in [('csv','text\n'+'“GEO”\n'*637),('json',core.dumps([{}]*637))]:
            with self.assertRaisesRegex(core.Problem,'split_sheet') as error:
                core.parse(raw,fmt)
            self.assertEqual(error.exception.details,dict(received=637,limit=500))
        for n in [5000,5001,5637]:
            raw = 'id,message\n'+'a,"line1\nline2"\n'*n
            if n==5000:
                self.assertEqual(len(leads.project(raw,None,None)[1]),5000)
            else:
                with self.assertRaisesRegex(core.Problem,'split_sheet') as err:
                    leads.project(raw,None,None)
                self.assertEqual(err.exception.details,dict(received=n,limit=5000))

    def test_sheet_projection(self):
        import leads
        for name in ['用户名','微信昵称','紧急联络人','通讯住址','证书编号','小红书号','抖音号','真实姓名',
                     'ID Number','Government ID','Personal ID','KakaoTalk','Mailing Address','실명',
                     '客户手机号','微信号','QQ','昵称','邮箱','联系地址','护照','证件号','姓名','身份证',
                     'Mobile Phone','E-mail','First name','WeChat ID','Contact','User ID','Street address',
                     '휴대폰 번호','신청자 성명','주소','이메일','닉네임','전화번호','고객명','身份证号码']:
            with self.subTest(name=name), self.assertRaisesRegex(core.Problem,'private_column'):
                leads.columns(['id','text',name],{'context':name})
        with self.assertRaisesRegex(core.Problem,'permission_column'):
            leads.columns(['id','text','许可','other'],{'permission':'other'})
        for sep in [',','\t']:
            raw = 'id,text,昵称,other\nXS001,quote,NEVER1,NEVER2'.replace(',',sep)
            meta,rows = leads.project(raw,None,None)
            self.assertEqual(meta['dropped'],['昵称','other'])
            self.assertEqual(rows,[{'source_id':'XS001','text':'quote'}])
            self.assertNotIn('NEVER',str(meta))

    def test_sheet_headers(self):
        import leads
        for header in ['线索ID,留言内容,来源笔记,地区,语言,创建时间,处理许可',
                       'Lead ID,Message,Context,Region,Language,Created At,Consent',
                       '리드 번호,문의 내용,출처,지역,언어,생성 시간,동의 여부']:
            names = header.split(',')
            self.assertEqual(leads.columns(names),dict(zip(
                ['source_id','text','context','region','language','published','permission'],names)))
        for names in [['id','message','text'],['other','留言'],['id','text','text']]:
            with self.assertRaises(core.Problem) as err:
                leads.columns(names)
            self.assertEqual(err.exception.details['headers'],names)
        self.assertEqual(leads.columns(['id','message','text'],{'text':'message'})['text'],'message')

    def test_sheet_encoding(self):
        import leads
        sample = '线索ID\t留言内容\nXS001\t询价'
        for codec, label in [('utf-8','UTF-8'),('utf-8-sig','UTF-8 BOM'),('gb18030','GB18030'),
                             ('utf-16','UTF-16 LE')]:
            self.assertEqual(leads.decode(sample.encode(codec)),(sample,label))
        self.assertEqual(leads.decode(b'\xfe\xff'+sample.encode('utf-16-be')),(sample,'UTF-16 BE'))
        for bad in [b'\xff',b'PK\x03\x04',b'\xd0\xcf\x11\xe0',b'<html><table>',b'\xef\xbb\xbf\xff',
                    b'id,text\n1,\x00',sample.encode('utf-16-le'),b'\xff\xfe\x01']:
            with self.assertRaisesRegex(core.Problem,'save_csv_utf8'):
                leads.decode(bad)

    def setUp(self):
        self.db = core.database(':memory:')
        self.addCleanup(self.db.close)
        for name, business in [('sales','geo'), ('other','geo'), ('cargo','logistics')]:
            core.create(self.db, name, core.task_config(PROFILES,business,discard_unmatched=True))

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

    def test_full_batch_pagination_approval_and_mass_withdrawal(self):
        # Verify the documented input ceiling and a partial last page. Only
        # invented short references persist, never the contents of a real form.
        db = self.db
        session = intake_desk.Session(db,'sales','web','synthetic')
        entries = [dict(submission_ref='k'+str(i),permission='allowed',
                        service_request='GEO quote '+'가'*520,region='CA' if i<207 else 'SG',
                        language='ko',published='2026-11-01T00:00:00Z') for i in range(500)]

        def preview(items):
            raw = core.dumps(items).encode('utf-8')
            self.assertLessEqual(len(raw),intake.LIMIT)
            session.preview(dict(allowed='yes',fmt='json',mapping='',upload=raw,pasted=''))
            page = intake_views.render(session,'en','synthetic')
            self.assertEqual(page.count('<li data-outcome'),500)
            return session.pending['plan']

        def apply(hold=False):
            fields = dict(ticket=session.pending['ticket'])
            if hold:
                fields['confirm_holds'] = 'yes'
            return session.finish('apply',fields)

        self.assertEqual(preview(entries)['would_add'],500)
        self.assertEqual(apply()['added'],500)
        self.assertEqual(preview(entries)['duplicates'],500)
        self.assertEqual(apply()['added'],0)
        pages = [core.search(db,'sales',region='CA',limit=50,offset=start)['items']
                 for start in range(0,207,50)]
        self.assertEqual([len(items) for items in pages],[50,50,50,50,7])
        self.assertEqual(len({row['id'] for items in pages for row in items}),207)
        for start in range(0,500,100):
            core.review(db,'sales',list(range(start+1,start+101)),'approved')
        self.assertEqual(exports.approved(db,'sales',{})['total'],500)
        with self.assertRaisesRegex(core.Problem,'export_too_large'):
            exports.approved(db,'sales',{},agent=True)
        plan = preview([dict(submission_ref=r['submission_ref'],permission='withdrawn') for r in entries])
        self.assertEqual((plan['new_holds'],plan['would_hide'],plan['approved_to_hide']),(500,500,500))
        self.assertEqual(apply(hold=True)['approved_hidden'],500)
        self.assertFalse(exports.approved(db,'sales',{})['total'])
        self.assertFalse(core.search(db,'sales')['total'])
        self.assertEqual(preview(entries)['filtered'],dict(withheld=500))

    def test_old_generic_platform_name_cannot_impersonate_tracked_form(self):
        # v0.1 accepted this platform on a generic CSV import. Reproduce that
        # stored shape without importing, checking out or executing older code.
        legacy = dict(platform='rune_form_web',source_id='demo_a',text='Other GEO quote')
        cfg = core.config(self.db,'sales')
        assessed = core._assess(cfg,[legacy],'intake:web','synthetic')
        with self.db:
            core._insert(self.db,'sales',assessed,'csv','synthetic')
        core.review(self.db,'sales',[1],'approved')
        for initialized in (False,True):
            self.assertIs(intake._initialized(self.db),initialized)
            for sample in (STOP,ONE,dict(ONE,submission_ref='other')):
                with self.assertRaisesRegex(core.Problem,'source_conflict'):
                    self.plan(sample)
            self.assertEqual(self.apply(ONE,source='web2')['added'],int(not initialized))
        self.assertEqual(exports.approved(self.db,'sales',{})['total'],1)
        self.assertFalse(intake.log(self.db,'sales',source='web'))
        self.assertEqual(self.plan(ONE,task='other')['would_add'],1)
        self.assertEqual(self.plan([STOP],source='web2')['would_hide'],1)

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

    def test_per_reference_impact_for_mixed_and_repeated_refusals(self):
        other = dict(ONE,submission_ref='demo_b')
        self.apply([ONE,dict(ONE,service_request='GEO audit'),other])
        core.review(self.db,'sales',[1,3],'approved')
        plan = self.plan([dict(STOP,permission='declined'),dict(STOP,submission_ref='demo_b'),
                          STOP,STOP,dict(STOP,submission_ref='abc'),ONE])
        impacts = [r['new_hold'] for r in plan['rows'] if 'new_hold' in r]
        self.assertEqual(impacts,[dict(row=2,would_hide=1,approved_to_hide=1),
                                  dict(row=3,would_hide=2,approved_to_hide=1),
                                  dict(row=5,would_hide=0,approved_to_hide=0)])
        self.assertEqual(len(impacts),plan['new_holds'])
        self.assertNotIn('demo_a',core.dumps(plan))
        self.apply([STOP])
        self.assertNotIn('new_hold',self.plan(STOP)['rows'][0])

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

    def test_permission_text_and_privacy_tripwires(self):
        for label in ('HS','HTS','HS Code','海关编码','税则号','품목코드'):
            item = dict(ONE,submission_ref='202612180001',url='https://example.invalid/%E4%B8%AD/1234567890123456789',
                        service_request='- GEO 扫码登录 验证码 '+label+': 8471300000',context='=x')
            self.assertEqual(self.plan(item)['would_add'],1)
        for text in ('13812345678','HS 13812345678','HS 1234567890-1','price 8471300000',
                     'phones 1234567890','HS 1234567890 call 13812345678'):
            with self.assertRaisesRegex(core.Problem,'sensitive_or_markup'):
                self.plan(dict(ONE,service_request=text))
        for suffix in ('%00','%2f','%5C','%2e%2e','%40name','@name','%ff','%252F','%09'):
            with self.assertRaisesRegex(core.Problem,'unsafe_url'):
                self.plan(dict(ONE,url='https://example.invalid/'+suffix))

    def test_mixed_errors_are_atomic(self):
        rows = [ONE,dict(ONE,permission='SECRET'),dict(ONE,published='yesterday'),
                dict(ONE,service_request='13812345678')]
        with self.assertRaises(core.Problem) as exc:
            self.plan(rows)
        errors = exc.exception.details['rows']
        self.assertEqual([e['row'] for e in errors],[2,3,4])
        self.assertTrue(all(e['expected'] and e['field'] and e['reason'] for e in errors))
        self.assertNotIn('SECRET',str(errors))
        self.assertFalse(intake.log(self.db,'sales'))

    def test_bad_inputs_do_not_leak_or_write(self):
        for changes in [dict(contact='synthetic-hidden'),dict(permission='yes'),
                        dict(submission_ref='A B'),dict(submission_ref='=12345678900'),
                        dict(service_request='<script>GEO</script>'),dict(service_request='GEO a@example.invalid'),
                        dict(region='＝cmd'),dict(context='13812345678'),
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
    def test_sheet_boolean_columns(self):
        args = ['intake','sales','-','--lead-sheet','--source','ads','--basis','synthetic']
        raw = ('id,message,是否新客,Trial,Read,Other,Empty,Consent,Single\n'
               'A,GEO,是, YES ,TRUE,No,,Yes,是\nB,GEO,否,no,false,FAKE_OTHER,,N,').encode('utf-8-sig')
        plan = self.invoke(*args,stdin=raw)
        self.assertEqual(plan['sheet']['boolean_columns'],['是否新客','Trial','Read','Single'])
        self.assertIn('permission',plan['sheet']['boolean_notice'])
        self.assertEqual(plan['would_add'],1)
        self.assertNotIn('FAKE_OTHER',str(plan))

    def test_reverse_permission_cli(self):
        args = ['intake','sales','-','--lead-sheet','--source','ads','--basis','synthetic']
        data = b'id,message,Do not contact\nOne,GEO,yes\nTwo,GEO,no'
        pick = self.root/'map.json'
        pick.write_text('{"permission":"Do not contact"}',encoding='utf-8')
        for option in [[],['--mapping',str(pick)],['--not-permission','Do not contact'],
                       ['--apply','a'*64,'--confirm-batch']]:
            self.invoke(*args,*option,stdin=data,error='reverse_permission')
        self.assertFalse(self.invoke('intake-log','sales'))

    def test_sheet_permission_override_cli(self):
        args = ['intake','sales','-','--lead-sheet','--source','ads','--basis','synthetic']
        data = b'id,message,Consent date,Marketing opt-in version\na,GEO,N,Y'
        error = subprocess.run(self.command+args,input=data,capture_output=True,timeout=12)
        self.assertIn('--not-permission',json.loads(error.stderr)['hint'])
        pick = self.root/'fields.json'
        def plan(use,other):
            pick.write_text(core.dumps({'permission':use}),encoding='utf-8')
            flags = [*args,'--mapping',str(pick),'--not-permission',other]
            return flags,self.invoke(*flags,stdin=data)
        first,second = 'Consent date','Marketing opt-in version'
        _,old = plan(second,first)
        flags,new = plan(first,second)
        self.assertEqual(old['would_add'],1)
        self.assertEqual(new['filtered'],{'declined':1})
        self.invoke(*flags,'--apply',old['plan_id'],'--confirm-holds',stdin=data,error='plan_changed')
        self.invoke(*flags,'--apply',new['plan_id'],'--confirm-holds',stdin=data)
        self.assertEqual(self.invoke('intake-log','sales')[0]['not_permission'],[second])
        conflict = subprocess.run(self.command+args,input=b'id,message,consent,permission\na,GEO,Y,N',
                                  capture_output=True,timeout=12)
        self.assertIn('--not-permission',json.loads(conflict.stderr)['hint'])

    def test_lead_cli(self):
        args = ['intake','sales','-','--lead-sheet','--keywords','--source','ads','--basis','synthetic','--utc-offset=+09:00']
        raw = (ROOT/'examples/leads.csv').read_text(encoding='utf-8').encode('gb18030')
        outputs = []
        def run(*flags,data=raw):
            result = self.invoke(*args,*flags,stdin=data)
            outputs.append(result)
            return result
        plan = run()
        self.assertEqual(plan['sheet']['encoding'],'GB18030')
        self.invoke(*args,'--apply',plan['plan_id'],stdin=raw,error='confirm_batch_required')
        self.assertEqual(run('--apply',plan['plan_id'],'--confirm-batch')['added'],2)
        self.assertEqual(run()['duplicates'],3)
        self.invoke('review','sales','approved','1','2')
        outputs.append(self.invoke('export','sales'))
        self.assertEqual(outputs[-1]['total'],2)
        stop = b'id,message,consent\nXS001,,withdrawn'
        plan = run(data=stop)
        self.assertEqual(run('--apply',plan['plan_id'],'--confirm-holds',data=stop)['approved_hidden'],1)
        result = self.invoke('export','sales')
        self.assertEqual([r['source_id'] for r in result['items']],['xs001'])
        backup = self.root/'backup'
        testenv.mkdir(backup)
        self.invoke('snapshot',str(backup))
        outputs.extend([result,self.invoke('audit','sales'),self.invoke('intake-log','sales')])
        for data,code in [(raw.replace(b'XS001',b'13800000000'),'row_1:phone_reference'),
                          (b'PK\x03\x04','save_csv_utf8'),(b'<table>','save_csv_utf8'),
                          (b'id,message,text\n1,a,b','choose_headers')]:
            proc = subprocess.run(self.command+args,input=data,capture_output=True,timeout=10)
            outputs.append(json.loads(proc.stderr))
            self.assertEqual(outputs[-1]['error'],code)
        contents = core.dumps(outputs).encode()+b''.join(p.read_bytes() for p in self.root.rglob('*') if p.is_file())
        for token in [b'FAKE_NICK',b'13800000000',b'fake_wx000',b'example_wx123']:
            self.assertNotIn(token,contents)

    def setUp(self):
        temp = testenv.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.state = self.root/'state'
        self.command = [*CLI,'--state',str(self.state)]
        self.file = 'examples/inquiries.csv'
        self.base = ['intake', 'sales', self.file, '--source','web','--basis','synthetic']
        self.invoke('create','sales','geo','--discard-unmatched')

    def invoke(self,*args,stdin=b'',error=None):
        p=subprocess.run(self.command+list(args),input=stdin,capture_output=True,cwd=ROOT,timeout=12)
        self.assertEqual(p.returncode,2 if error else 0,p.stderr[:130])
        if error:
            self.assertFalse(p.stdout)
            self.assertEqual(json.loads(p.stderr)['error'],error)
            return
        self.assertFalse(p.stderr)
        return json.loads(p.stdout)

    def test_desk_scope_must_be_explicit_and_paired(self):
        for option in [('--intake-source','web'),('--intake-basis','synthetic')]:
            self.invoke('desk','sales',*option,error='intake_scope_required')
        self.invoke('desk','sales','--intake-source','a'*31,'--intake-basis','synthetic',
                    error='invalid_source')
        self.assertFalse(self.invoke('intake-log','sales'))

    def open_readers(self):
        # Two RUNE processes stay open as CLI writes change the same synthetic
        # store. No real client, model or network. Exercise both stdio paths.
        import select
        sessions = []
        environment = testenv.child_env(self.root)
        def stop(child):
            if child.poll() is None:
                child.kill()
                child.wait(timeout=6)
            for stream in (child.stdin,child.stdout,child.stderr):
                stream.close()

        def send(child,packet):
            child.stdin.write((core.dumps(packet)+'\n').encode())
            child.stdin.flush()

        serial = 0
        def ask(session, method, **params):
            nonlocal serial
            child, modern = session
            serial += 1
            if modern:
                params['_meta'] = {mcp.PREFIX+'protocolVersion':mcp.MODERN,
                                   mcp.PREFIX+'clientCapabilities':{}}
            send(child,dict(jsonrpc='2.0',id=serial,method=method,params=params))
            data = b''
            while not data.endswith(b'\n'):
                self.assertLess(len(data),131072)
                self.assertTrue(testenv.pipe_ready(child.stdout,8))
                block = os.read(child.stdout.fileno(),16384)
                self.assertTrue(block)
                data += block
            packet = json.loads(data)
            self.assertEqual((packet.get('jsonrpc'),packet.get('id')),('2.0',serial))
            self.assertNotIn('error',packet)
            result = packet['result']
            self.assertEqual(result.get('resultType'),'complete' if modern else None)
            if method!='tools/call':
                return result
            payload = json.loads(result['content'][0]['text'])
            self.assertEqual(result['isError'],'error' in payload)
            return payload

        def tool(session, name, **args):
            return ask(session,'tools/call',name=name,arguments=args)

        for modern in (False,True):
            child = subprocess.Popen(self.command+['mcp','sales','--allow-export'],cwd=self.root,
                                     stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                                     env=environment)
            self.addCleanup(stop,child)
            session = child,modern
            sessions.append(session)
            if modern:
                self.assertIn(mcp.MODERN,ask(session,'server/discover')['supportedVersions'])
            else:
                ask(session,'initialize',protocolVersion=mcp.LEGACY[0],capabilities={},
                    clientInfo=dict(name='local',version='1'))
                send(child,dict(jsonrpc='2.0',method='notifications/initialized'))
            tools = {item['name'] for item in ask(session,'tools/list')['tools']}
            self.assertEqual(tools,{'sources','list_items','item','task_info','export_approved'})
            self.assertEqual(tool(session,'task_info')['total'],0)

        return sessions,tool

    def test_two_read_only_sessions_observe_ticket_changes(self):
        sessions,tool=self.open_readers()
        capabilities=self.invoke('sources')['local_intake']
        for session in sessions:
            self.assertEqual(tool(session,'sources')['local_intake'],capabilities)
            self.assertFalse(capabilities['mcp_intake'])
        def confirm(name):
            args=self.base+['--kind','support']
            args[2]='examples/'+name+'.csv'
            plan=self.invoke(*args)
            self.invoke(*args,'--apply',plan['plan_id'],'--confirm-holds','--confirm-updates')
        confirm('cases')
        self.invoke('review','sales','approved','1')
        for session in sessions:
            self.assertEqual(tool(session,'item',id=1)['support'],dict(revision=1,customer_turns=[1,3]))
            self.assertEqual(tool(session,'export_approved')['total'],1)
        confirm('case-updates')
        for session in sessions:
            self.assertEqual(tool(session,'item',id=1),dict(error='not_found'))
            self.assertEqual(tool(session,'item',id=4)['support']['revision'],2)
            self.assertEqual(tool(session,'export_approved')['total'],0)
        self.invoke('review','sales','approved','4')
        confirm('case-withdrawals')
        for session in sessions:
            self.assertEqual(tool(session,'item',id=4),dict(error='not_found'))
            self.assertEqual(tool(session,'export_approved')['total'],0)
            self.assertEqual(tool(session,'task_info')['total'],2)
            child=session[0]
            child.stdin.close()
            self.assertEqual(child.wait(timeout=5),0)
            self.assertEqual(child.stderr.read()+child.stdout.read(),b'')

    def test_two_live_read_only_sessions_observe_a_later_withdrawal(self):
        sessions,tool=self.open_readers()

        def confirm(file):
            args = self.base.copy()
            args[2] = file
            plan = self.invoke(*args)
            self.invoke(*args,'--apply',plan['plan_id'],'--confirm-holds')
        confirm('examples/inquiries.csv')
        self.invoke('review','sales','approved','2')
        first = self.invoke('export','sales')
        for session in sessions:
            self.assertEqual(tool(session,'task_info')['total'],4)
            self.assertEqual(tool(session,'list_items',region='CA')['total'],1)
            self.assertEqual(tool(session,'item',id=2)['score'],80)
            self.assertEqual(tool(session,'export_approved'),first)
        confirm('examples/withdrawals.csv')
        digest = hashlib.sha256((self.state/'local.sqlite').read_bytes()).digest()
        for session in sessions:
            self.assertEqual(tool(session,'task_info')['total'],3)
            self.assertEqual(tool(session,'list_items',region='CA')['total'],0)
            self.assertEqual(tool(session,'item',id=2),{'error':'not_found'})
            self.assertEqual(tool(session,'export_approved')['total'],0)
            child = session[0]
            child.stdin.close()
            self.assertEqual(child.wait(timeout=5),0)
            self.assertEqual(child.stderr.read()+child.stdout.read(),b'')
        self.assertEqual(hashlib.sha256((self.state/'local.sqlite').read_bytes()).digest(),digest)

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
        testenv.mkdir(backup)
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


class Native(unittest.TestCase):
    @unittest.skipUnless(sys.platform=='darwin' and Path('/usr/bin/osascript').is_file(),
                         'System WebKit for macOS only')
    def test_layout_and_consent_in_three_languages(self):
        pages=[]
        for ui in ('zh','en','ko'):
            db=core.database(':memory:')
            self.addCleanup(db.close)
            core.create(db,'sales',core.task_config(PROFILES,'geo'))
            session=intake_desk.Session(db,'sales','web','synthetic',synthetic=True)
            upload=intake_desk.Session(db,'sales','x'*30,'y'*240)

            def add(kind,s=session,**options):
                body=intake_views.render(s,ui,'synthetic',**options)
                policy=('<meta http-equiv="Content-Security-Policy" '
                        'content="default-src \'none\'; style-src \'unsafe-inline\'; form-action \'none\'">')
                self.assertNotRegex(body, r'(?:href|action|src)="(?:https?:|//)')
                pages.append(dict(kind='intake-'+kind,language=ui,html=body.replace('<head>','<head>'+policy)))
            import industry_desk
            draft = dict(business='expo',topics='展会搭建,服务',use_common='yes',samples='展会搭建预算')
            _,report = industry_desk.parse(PROFILES,draft)
            page = industry_desk.render('sales',ui,'synthetic',draft,report)
            pages.append(dict(kind='profile',language=ui,html=page))
            add('start')
            upload.can_return = True
            add('file',upload)
            add('copy',upload,copy=True)
            import views
            import leads
            batch = leads.Batch('id,备注,广告计划\nA,询价,长计划'.encode('utf-8-sig'),db=db)
            args = db,'sales','ads','synthetic'
            batch.run(*args,expected=batch.run(*args)['plan_id'],confirm_batch=True)
            queue,_ = views.render(db,'sales',dict(ui=ui),'synthetic','',True,allow_export=True,intake_enabled='form')
            pages.append(dict(kind='ad-queue',language=ui,html=queue))
            for kind,q in [('advance',dict(id='1')),('comparison',dict(panel='summary'))]:
                html,_ = views.render(db,'sales',dict(q,ui=ui),'synthetic','',True)
                pages.append(dict(kind=kind,language=ui,html=html))
            plan = dict(task='sales',leads=1,reviews=0,assessments=0,followups=0,imports=1,batches=0,holds=1,erased=0,plan_id='demo')
            pages.append(dict(kind='removal',language=ui,html=views.delete_preview(ui,'demo',plan)))
            rows = core.search(db,'sales')['items']
            rows.extend(dict(id=i,status='pending',source_id='X'*30,excerpt='long message '*14)
                        for i in range(2,21))
            confirm = views.page_confirmation(ui,'demo',rows,'approved',{},'demo')
            pages.append(dict(kind='decision',language=ui,html=confirm))
            with self.assertRaises(core.Problem) as err:
                upload.preview(dict(fmt='leads',offset='+09:00',mapping='',pasted='',
                                    upload=('序号,需求,手机号,'+'长'*70+'许可\na,GEO,13800000000,N').encode('utf-8-sig')))
            add('picker',upload,error=err.exception)
            upload.preview(dict(fmt='leads',offset='',mapping='',pasted='',
                                upload=(ROOT/'examples/leads.csv').read_bytes()))
            add('review',upload)
            session.preview({'sample':'inquiries'})
            add('review')
            ack=session.finish('apply',{'ticket':session.pending['ticket'],'confirm_holds':'yes'})
            add('receipt',result=ack)
            session.preview({'sample':'withdrawals'})
            add('hold')
            add('error',error='plan_changed')
        with testenv.TemporaryDirectory(dir=ROOT,prefix='.review.') as d:
            p=subprocess.run(['/usr/bin/osascript','-l','JavaScript',str(ROOT/'tests/desk.js')],
                    cwd=d,env=dict(HOME=d,TMPDIR=d,LANG='en_US.UTF-8',PATH='/usr/bin:/bin'),
                    text=True,encoding='utf-8',input=json.dumps(pages),capture_output=True,timeout=45)
            self.assertEqual(p.returncode,0,p.stderr[:180])
            result=json.loads(p.stdout)
            self.assertEqual(result['checks'],138)
            self.assertFalse(result['issues'],result['issues'][:4])

    @unittest.skipUnless(sys.platform=='darwin' and Path('/usr/bin/osascript').is_file(),
                         'System WebKit for macOS only')
    def test_intake_in_webkit(self):
        import select
        for mode in ('intake','intake-file','many'):
            with self.subTest(mode=mode), testenv.TemporaryDirectory(dir=ROOT,prefix='.review.') as temp:
                env = dict(HOME=temp,TMPDIR=temp,PATH='/usr/bin:/bin',LANG='en_US.UTF-8')
                command=[*CLI,'--state',str(Path(temp)/'state')]
                if mode=='many':
                    args=['leads','sales','--business','geo','--basis','synthetic']
                elif mode=='intake-file':
                    subprocess.run(command+['create','sales','geo'],cwd=temp,env=env,
                                   stdin=subprocess.DEVNULL,capture_output=True,check=True,timeout=12)
                    args=['desk','sales','--intake-basis','synthetic','--intake-source','web']
                else:
                    args=['intake-demo']
                server=subprocess.Popen(headless(CLI)+command[len(CLI):]+args,cwd=temp,env=env,stdin=subprocess.DEVNULL,
                                        stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
                try:
                    self.assertTrue(testenv.pipe_ready(server.stderr,8))
                    address = server.stderr.readline().decode().strip()
                    self.assertRegex(address, r'^http://127\.0\.0\.1:\d+/[\w-]{32}/intake$')
                    p = subprocess.run(['/usr/bin/osascript','-l','JavaScript',
                                        str(ROOT/'tests/loopback.js'),mode], input=address,
                                       text=True,encoding='utf-8',cwd=temp,env=env,capture_output=True,timeout=45)
                    self.assertEqual(p.returncode,0,p.stderr[-180:])
                    self.assertEqual(p.stdout.strip(), 'withheld' if mode=='intake' else 'imported')
                    if mode=='intake':
                        self.assertFalse((Path(temp)/'state').exists())
                    else:
                        result = subprocess.check_output(command+['list','sales'],env=env,cwd=temp,timeout=8)
                        self.assertEqual({r['source_id'] for r in json.loads(result)['items']},{'wf1','wf2'})
                finally:
                    server.terminate()
                    server.wait(timeout=5)
                    server.stderr.close()


class Web(unittest.TestCase):
    def test_boolean_upload_warning(self):
        for fmt,raw in [('csv',b'submission_ref,permission\na,allowed\n'+b'b,allowed\n'*600),
                        ('json',core.dumps([ONE]*601).encode())]:
            error = self.request('/intake-preview',self.form(fmt=fmt,upload=raw),status=400)
            self.assertIn('601 rows',error)
            self.assertIn('500',error)
        raw = 'id,message,是否新客,Other\nA,GEO,是,FAKE_OTHER'.encode('utf-8-sig')
        form = self.form(fmt='leads',upload=raw,ui='zh')
        form = form.replace(b'name="allowed"\r\n\r\nyes',b'name="offset"\r\n\r\n')
        page = self.request('/intake-preview',form)
        self.assertIn('请确认与是否同意无关',page)
        self.assertIn('Ignored yes/no',self.request('/intake?ui=en'))
        self.assertIn('예/아니요',self.request('/intake?ui=ko'))
        self.assertNotIn('FAKE_OTHER',page+str(self.session.pending))
        self.assertIn('name="confirm_batch"',page)

    def test_refusal_picker_protects_private_columns(self):
        raw = 'id,message,Other,Nickname\nA,GEO,REFUSED,拒绝'.encode('utf-8-sig')
        def upload(status=400,**choices):
            form = self.form(fmt='leads',upload=raw,ui='zh',**choices)
            form = form.replace(b'name="allowed"\r\n\r\nyes',b'name="offset"\r\n\r\n')
            return self.request('/intake-preview',form,status=status)
        page = upload()
        self.assertIn('use:Other',page)
        self.assertIn('ignore:Nickname',page)
        self.assertNotIn('use:Nickname',page)
        self.assertNotIn('REFUSED',page)
        upload(decision0='ignore:Other',decision1='use:Nickname')
        upload(200,decision0='use:Other',decision1='ignore:Nickname')
        self.assertEqual(self.session.pending['plan']['filtered'],{'declined':1})

    def test_reverse_permission_upload(self):
        raw = '线索ID,留言,是否退订\nN1,NEVER,是\nN2,GEO,否'.encode('utf-8-sig')
        for fields in [{},dict(decision0='use:是否退订'),dict(decision0='ignore:是否退订'),
                       dict(mapping='{"permission":"是否退订"}')]:
            form = self.form(fmt='leads',upload=raw,ui='zh',**fields)
            form = form.replace(b'name="allowed"\r\n\r\nyes',b'name="offset"\r\n\r\n')
            page = self.request('/intake-preview',form,status=400)
            self.assertIn('是否退订',page)
            self.assertIn('表示不同意',page)
            for term in ['NEVER','name="decision0"','name="ticket"']:
                self.assertNotIn(term,page)
            self.assertIsNone(self.session.pending)

    def test_sheet_picker(self):
        data = '序号,需求,手机号,昵称,授权日期\nA,GEO,13800000000,FAKE_NICK,N'.encode('utf-8-sig')
        def upload(status=200,raw=data,**choices):
            form = self.form(fmt='leads',upload=raw,ui='zh',**choices)
            form = form.replace(b'name="allowed"\r\n\r\nyes',b'name="offset"\r\n\r\n')
            return self.request('/intake-preview',form,status=status)
        cp949 = upload(400,raw='번호,문의내용\n1,GEO'.encode('cp949'))
        self.assertLess(cp949.index('CSV UTF-8'),cp949.index('<select name="mapid"'))
        page = upload(400)
        self.assertIn('CSV UTF-8',page)
        self.assertIn('重新选择文件',page)
        for term in ['choose_headers','source_id','手机号','昵称','13800000000','FAKE_NICK']:
            self.assertNotIn(term,page)
        for control in ['mapid','maptext','decision0']:
            self.assertIn('<select name="'+control+'"',page)
        known = upload(400,raw='id,message,是否同意联系,授权日期\n1,GEO,N,Y'.encode('utf-8-sig'))
        self.assertNotIn('ignore:是否同意联系',known)
        self.assertIn('ignore:授权日期',known)
        choices = dict(mapid='序号',maptext='需求')
        page = upload(**choices,decision0='use:授权日期')
        self.assertIn('许可 ← 授权日期',page)
        self.assertNotIn('name="confirm_batch"',page)
        self.assertEqual(self.session.pending['plan']['filtered'],{'declined':1})
        page = upload(**choices,decision0='ignore:授权日期')
        self.assertIn('已确认非许可列',page)
        self.assertIn('name="confirm_batch"',page)
        self.request('/intake-apply',dict(ticket=self.session.pending['ticket'],confirm_batch='yes'))
        self.assertEqual(intake.log(self.db,'sales')[0]['not_permission'],['授权日期'])
        self.assertNotIn('FAKE_NICK',''.join(self.db.iterdump()))
        upload(400,mapid='手机号',maptext='需求',decision0='ignore:授权日期')
        upload(400,**choices,decision0='ignore:别的列')
        upload(400,**choices,decision0='ignore:授权日期',unexpected='x')
        self.assertIsNone(self.session.pending)

    def test_industry_prompt(self):
        import runpy
        cli = runpy.run_path(str(ROOT/'run.py'))
        for value,expected in [('其他行业','other'),('物流','logistics'),('물류','logistics'),('Logistics','logistics'),
                               ('AI 搜索','geo'),('AI 검색','geo'),('GEO','geo')]:
            with patch('sys.stdin',io.StringIO('餐饮\n'+value+'\n')), patch('sys.stderr',io.StringIO()) as out:
                self.assertEqual(cli['ask_industry'](),expected)
                self.assertEqual(out.getvalue().count('geo, logistics'),2)
                self.assertIn('没有内置',out.getvalue())
                self.assertIn('输入“其他行业”',out.getvalue())

    def test_other_leads(self):
        from types import SimpleNamespace
        import select
        with testenv.TemporaryDirectory() as home:
            cmd = CLI+['--state',str(Path(home)/'new')]
            server = subprocess.Popen(headless(CLI)+cmd[len(CLI):]+['leads','sales','--business','other','--basis','synthetic'],
                                      stdin=subprocess.DEVNULL,stderr=subprocess.PIPE)
            try:
                self.assertTrue(testenv.pipe_ready(server.stderr,8))
                address = urlsplit(server.stderr.readline().decode().strip())
                self.assertEqual(address.hostname,'127.0.0.1')
                self.s = SimpleNamespace(host=address.netloc,server_port=address.port,handle_request=lambda:None,
                                         prefix=address.path[:-7])
                for ui in ['zh','ko','en']:
                    page = self.request('/intake?ui='+ui)
                    self.assertIn('name="topics"',page)
                    self.assertIn('name="business" value="sales"',page)
                    self.assertLess(page.index('name="topics"'),page.index('name="samples"'))
                    self.assertLess(page.index('name="samples"'),page.index('<details'))
                    self.assertIn('name="language"',page)
                    for name in ('intent','buyer','exclude','promotion','intent_ignore','promotion_prefix'):
                        self.assertIn('name="'+name+'"',page.split('<details')[1].split('</details>')[0])
                self.s.token = re.search(r'name="csrf" value="([^"]+)"',page)[1]
                draft = dict(business='expo',topics='展会搭建，booth construction, 부스 시공',
                             samples='展会搭建预算\nwe provide booth construction\n부스 시공',use_common='yes')
                self.request('/profile-preview',dict(draft,csrf='bad'),status=403)
                switched = self.request('/profile-language',dict(draft,language='ko',buyer='맞춤 단어'))
                for value in ['lang="ko"',draft['topics'],draft['samples'],'맞춤 단어','value="expo"','<details open']:
                    self.assertIn(value,switched)
                self.request('/review',dict(ids='1',status='approved',expected='pending'),status=403)
                for field,bad,hint in [('topics','a@b.invalid','contact'),('business','中文','a-z'),
                                       ('samples','</textarea><script>','contact'),('exclude','展会','展会搭建')]:
                    resp = self.request('/profile-preview',dict(draft,**{field:bad}),status=400)
                    alert = resp.split('role="alert">')[1].split('</p>')[0]
                    self.assertIn(field,alert)
                    self.assertIn(hint,alert)
                    self.assertNotIn('<script>',resp)
                    self.assertIn('value="expo"' if field!='business' else 'value="中文"',resp)
                    self.assertIn('we provide booth construction' if field!='samples' else '&lt;script&gt;',resp)
                    self.assertNotIn('name="plan_id"',resp)
                draft['intent'] = ';'.join('term'+str(i) for i in range(100))
                too_many = self.request('/profile-preview',dict(draft,intent=draft['intent']+';last'),status=400)
                alert = too_many.split('role="alert">')[1].split('</p>')[0]
                for val in ('intent','75','100','custom'):
                    self.assertIn(val,alert)
                split = self.request('/profile-preview',dict(draft,topics='园林绿化、草坪养护；绿植租摆;苗木销售',
                                                            samples='绿植租摆费用'))
                for term in ['园林绿化','草坪养护','绿植租摆','苗木销售']:
                    self.assertIn('>'+term+'</span>',split)
                self.assertIn('Pending · Score 100',split)
                excerpts = self.request('/profile-preview',dict(draft,samples='展会搭建 & "yes"'+('哈'*300)))
                row = excerpts.split('<p>#1')[1].split('</p>')[0]
                self.assertIn('展会搭建 &amp; &quot;yes&quot;',row)
                self.assertIn('…',row)
                self.assertNotIn('哈'*240,row)
                preview = self.request('/profile-preview',draft)
                self.assertIn('100',preview)
                self.assertIn('we provide',preview)
                plan = re.search(r'name="plan_id" value="([^"]+)"',preview)[1]
                draft['topics'] += '；展台设计'
                refreshed = self.request('/profile-create',dict(draft,plan_id=plan))
                self.assertIn('No task was created',refreshed)
                self.assertIn(draft['topics'],refreshed)
                self.assertIn('we provide booth construction',refreshed)
                fresh = re.search(r'name="plan_id" value="([^"]+)"',refreshed)[1]
                self.assertNotEqual(plan,fresh)
                plan = fresh
                self.assertFalse((Path(home)/'new').exists())
                page = self.request('/profile-create',dict(draft,plan_id=plan))
                self.assertIn('class="sheet" open',page)
                self.assertEqual(json.loads(subprocess.check_output(cmd+['info','sales']))['total'],0)
                data = b'lead_id,text,permission\nZ04,booth construction quote,allowed'
                form = self.form(fmt='leads',upload=data).replace(
                    b'name="allowed"\r\n\r\nyes',b'name="offset"\r\n\r\n')
                preview = self.request('/intake-preview',form)
                ticket = re.search(r'name="ticket" value="([^"]+)"',preview)[1]
                self.request('/intake-apply',dict(ticket=ticket))
                frames = [dict(method='initialize',id=1,params=dict(protocolVersion='2025-11-25',capabilities={},
                              clientInfo=dict(name='check',version='1'))),dict(method='notifications/initialized'),
                          dict(method='tools/call',id=2,params=dict(name='assess',arguments=dict(items=[
                              dict(id=1,expected=0,category='customer',reason='Synthetic quote request')])))]
                wire = ''.join(core.dumps(dict(jsonrpc='2.0',**x))+'\n' for x in frames)
                subprocess.check_output(cmd+['mcp','sales','--allow-assess'],input=wire.encode(),timeout=8)
                self.assertIn('Synthetic quote request',self.request('/?assessment=customer'))
                self.request('/review',dict(ids=1,status='approved',expected='pending'))
                self.assertEqual(json.loads(subprocess.check_output(cmd+['info','sales']))['counts']['approved'],1)
            finally:
                server.terminate()
                server.wait(timeout=5)
                server.stderr.close()

    def test_workbench_launcher(self):
        import select, shutil
        if not testenv.WINDOWS:
            import pty
        from types import SimpleNamespace
        with testenv.TemporaryDirectory() as tmp:
            home = Path(tmp)
            install = home/'install'
            shutil.copytree(ROOT/'app',install/'app')
            for name in ('run.py','profiles.json','Workbench.command'):
                shutil.copyfile(ROOT/name,install/name)
            env = dict(HOME=tmp,PATH='/usr/bin:/bin')
            command = ['/bin/sh',str(install/'Workbench.command'),'--manual']
            if testenv.WINDOWS:
                env = testenv.child_env(home)
                # The .cmd contract runs separately. Observe the browser request over
                # a private pipe in this test copy instead of opening a desktop.
                command = [sys.executable,'-ISB',str(install/'run.py'),'workbench']
                with (install/'app/portable.py').open('a',encoding='utf-8') as f:
                    f.write("\ndef open_browser(address):\n    print(address,file=sys.stderr,flush=True)\n    return True\n")
            import sheets
            import datetime
            cli = [sys.executable,'-ISB',str(install/'run.py'),'--user-state']
            captures = []
            def invoke(*args,data=b''):
                proc = subprocess.run(cli+list(args),input=data,capture_output=True,env=env,timeout=12)
                captures.extend((proc.stdout,proc.stderr))
                self.assertEqual(proc.returncode,0,proc.stderr[:100])
                return proc.stdout
            for inputs in (b'sales\ngeo\nshop\nsynthetic\n',b''):
                if not testenv.WINDOWS:
                    env['TZ'] = 'Etc/GMT+12' if inputs else 'Etc/GMT-12'
                master,slave = os.pipe() if testenv.WINDOWS else pty.openpty()
                p = subprocess.Popen(command,env=env,stdin=subprocess.PIPE,stderr=slave,stdout=subprocess.PIPE)
                os.close(slave)
                try:
                    p.stdin.write(inputs)
                    p.stdin.close()
                    output = b''
                    while b'/intake' not in output:
                        if testenv.WINDOWS:
                            with os.fdopen(master,'rb',closefd=False) as stream:
                                self.assertTrue(testenv.pipe_ready(stream,10))
                        else:
                            self.assertTrue(select.select([master],[],[],6)[0],output)
                        chunk = os.read(master,4096)
                        self.assertTrue(chunk,output)
                        output += chunk
                    address = urlsplit(re.search(rb'http://[^ ]+/intake',output)[0].decode())
                    self.s = SimpleNamespace(host=address.netloc,server_port=address.port,handle_request=lambda:None,
                                             prefix=address.path[:-7])
                    page = self.request('/intake')
                    self.s.token = re.search(r'name="csrf" value="([^"]+)"',page)[1]
                    if inputs:
                        self.assertIn('shop',page)
                        tomorrow = (datetime.datetime.utcnow()+datetime.timedelta(hours=12)).date().isoformat()
                        if testenv.WINDOWS:
                            tomorrow = datetime.date.today().isoformat()
                        for index,source in enumerate(('shop','east'),1):
                            if index==2:
                                self.request('/intake-source',dict(source=source,basis='synthetic-east'))
                            raw = sheets.write([['id','name','phone','wechat','uid','text'],
                                                ['ref'+str(index),'PERSON_X9','1380000222'+str(index),
                                                 'privatewx'+str(index),'PRIVATE_UID'+str(index),'hi']])
                            preview = self.request('/intake-preview',self.sheet_upload(raw,account=source))
                            ticket = re.search(r'name="ticket" value="([^"]+)"',preview)[1]
                            self.request('/intake-apply',dict(ticket=ticket,confirm_batch='yes'))
                            self.request('/review',dict(ids=str(index),status='approved',expected='pending'))
                            dest = home/(source+'.xlsx')
                            self.request('/intake-writeback',self.sheet_upload(raw,account=source,output=str(dest)))
                            rows = list(csv.reader(io.StringIO(sheets.read(dest.read_bytes())[0])))
                            rows[1][-10] = '签了' if index==1 else '已打电话'
                            rows[1][-2] = tomorrow
                            edited = sheets.write(rows)
                            if index==1:
                                args = ['return-calls','sales','-','--source',source]
                                plan = json.loads(invoke(*args,data=edited))
                                invoke(*args,'--apply',plan['plan_id'],data=edited)
                            else:
                                page = self.request('/intake-return',self.sheet_upload(edited,account=source))
                                ticket = re.search(r'name="ticket" value="([^"]+)"',page)[1]
                                self.request('/intake-apply',dict(ticket=ticket))
                            captures.extend([preview.encode(),page.encode()])
                        self.assertEqual(json.loads(invoke('list','sales','--due'))['total'],int(testenv.WINDOWS))
                        report = json.loads(invoke('summary','sales','--group-by','source'))
                        self.assertEqual({x['source']:x['win_rate'] for x in report['items']},{'shop':1,'east':0})
                    else:
                        self.assertIn('synthetic-east',page)
                        self.assertIn('ref2',self.request('/?due=yes'))
                        frames = [dict(method='initialize',id=1,params=dict(protocolVersion='2025-11-25',
                                  capabilities={},clientInfo=dict(name='local',version='1'))),
                                  dict(method='notifications/initialized'),dict(method='tools/list',id=2)]
                        for name,args in [('list_items',dict(due='yes')),('follow',dict(items=[
                                dict(id=2,status='contacted',expected=1,next_contact='')]))]:
                            frames.append(dict(method='tools/call',id=len(frames),params=dict(name=name,arguments=args)))
                        wire = ''.join(json.dumps(dict(f,jsonrpc='2.0'))+'\n' for f in frames).encode()
                        result = [json.loads(r)['result'] for r in invoke('mcp','sales','--allow-follow',data=wire).splitlines()]
                        self.assertNotIn('return-calls',str(result[1]))
                        self.assertEqual(json.loads(result[2]['content'][0]['text'])['total'],1)
                        self.assertFalse(result[3]['isError'])
                        self.assertEqual(json.loads(invoke('list','sales','--due'))['total'],0)
                        backup = home/'backup'
                        testenv.mkdir(backup)
                        invoke('snapshot',str(backup))
                        for folder in (backup,testenv.user_state(home)):
                            captures.extend(f.read_bytes() for f in folder.iterdir() if f.is_file())
                        for marker in (b'PERSON_X9',b'1380000222',b'privatewx',b'PRIVATE_UID'):
                            self.assertFalse(any(marker in v for v in captures))
                    # A live lock must not prevent a backup from reading even
                    # the first block of the empty file on Windows.
                    self.assertEqual((testenv.user_state(home)/'.desk.lock').read_bytes(),b'')
                    again = subprocess.run(command,input=b'',env=env,capture_output=True,timeout=6)
                    self.assertIn(b'already open',again.stderr)
                    self.assertNotIn(address.path.encode(),again.stderr+again.stdout)
                finally:
                    p.terminate()
                    p.wait(timeout=6)
                    self.assertNotIn(b'http://',p.stdout.read())
                    p.stdout.close()
                    os.close(master)
            db = testenv.user_state(home)/'local.sqlite'
            self.assertEqual(testenv.mode(db),0o600)
            from contextlib import closing
            with closing(sqlite3.connect(db)) as saved:
                self.assertEqual(saved.execute('SELECT task,source FROM desk_settings').fetchone(),('sales','east'))

    def test_leads_command(self):
        from html import unescape
        from types import SimpleNamespace
        import select
        with testenv.TemporaryDirectory() as home:
            env = testenv.child_env(home)
            # The verifier can put this HOME under ROOT. Keep the running
            # installation separate from its own user storage.
            import shutil
            install = Path(home)/'install'
            shutil.copytree(ROOT/'app',install/'app')
            for filename in ('run.py','profiles.json'):
                shutil.copyfile(ROOT/filename,install/filename)
            cli = CLI[:-1]+[str(install/'run.py')]
            command = headless(cli)+['leads','sales']
            missing = subprocess.run(command,env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=8)
            self.assertEqual(json.loads(missing.stderr)['missing'],['--business','--basis'])
            self.assertIn('leads sales --business geo --basis',json.loads(missing.stderr)['hint'].replace("'", ''))
            self.assertFalse((Path(home)/'.local').exists())
            server = subprocess.Popen(command+['--business','geo','--basis','synthetic'],env=env,
                                      stdin=subprocess.DEVNULL,stderr=subprocess.PIPE)
            try:
                self.assertTrue(testenv.pipe_ready(server.stderr,8))
                address = urlsplit(server.stderr.readline().decode().strip())
                self.assertEqual(address.hostname,'127.0.0.1')
                self.assertTrue(address.path.endswith('/intake'))
                self.s = SimpleNamespace(host=address.netloc,server_port=address.port,handle_request=lambda:None,
                                         prefix=address.path[:-7])
                page = self.request('/intake')
                self.assertIn('class="sheet" open',page)
                self.s.token = re.search(r'name="csrf" value="([^"]+)"',page)[1]
                data = b'lead_id,text,permission\nZ04,GEO quote,allowed\nZ05,GEO cost,allowed'
                form = self.form(fmt='leads',upload=data).replace(
                    b'name="allowed"\r\n\r\nyes',b'name="offset"\r\n\r\n')
                preview = self.request('/intake-preview',form)
                ticket = re.search(r'name="ticket" value="([^"]+)"',preview)[1]
                self.request('/intake-apply',dict(ticket=ticket))
                self.request('/review',dict(ids=1,status='approved',expected='pending'))
                page = self.request('/?query=Z04')
                queue = unescape(re.search(r'name="queue" value="([^"]+)"',page)[1])
                self.request('/follow',dict(queue=queue,ids='1:0',status='won'))
                self.request('/new',{})
                result = json.loads(self.request('/batch',dict(batch=1,format='json')))
                self.assertEqual(result['items'][0]['follow'],'won')
                info = subprocess.check_output(cli+['--user-state','info','sales'],env=env,timeout=8)
                self.assertEqual(json.loads(info)['total'],2)
                missing = subprocess.run(command,env=env,stdin=subprocess.DEVNULL,capture_output=True,timeout=8)
                self.assertEqual(json.loads(missing.stderr)['missing'],['--basis'])
            finally:
                server.terminate()
                server.wait(timeout=5)
                server.stderr.close()

    def test_daily_desk(self):
        from html import unescape
        for day,(start,end,ids,refs) in enumerate([(0,5,(3,4),['A002','A003']),
                                                   (5,7,(1,6),['A000','A005'])],1):
            data = 'lead_id,text,permission\n'+''.join(
                f'A00{i},GEO quote,allowed\n' for i in range(start,end))
            form = self.form(fmt='leads',upload=data.encode()).replace(
                b'name="allowed"\r\n\r\nyes',b'name="offset"\r\n\r\n')
            self.request('/intake-preview',form)
            self.request('/intake-apply',dict(ticket=self.session.pending['ticket']))
            for ident in ids:
                self.request('/review',dict(ids=ident,status='approved',expected='pending'))
            self.assertIn('./new',self.request('/?panel=batches'))
            self.assertIn('./batch',self.request('/new',{}))
            report = json.loads(self.request('/batch',dict(batch=day,format='json')))
            self.assertEqual([i['source_id'] for i in report['items']],refs)
            self.assertIn('没有新通过的线索',self.request('/new',dict(ui='zh')))
            page = self.request('/?query='+refs[0].lower()+'&id='+str(ids[0]))
            self.assertIn(refs[0],page)
            queue = unescape(re.search(r'name="queue" value="([^"]+)"',page)[1])
            self.request('/follow',dict(queue=queue,ids=str(ids[0])+':0',status='contacted',note=''))
            self.assertIn('contacted',self.request('/batch',dict(batch=day,format='csv')))
        self.request('/review',dict(ids=3,status='pending',expected='approved'))
        self.assertEqual(json.loads(self.request('/batch',dict(batch=1,format='json')))['skipped'],1)

    def sheet_upload(self,data,offset='',**opts):
        body = self.form(fmt='leads',upload=data,ui='zh',**opts)
        return body.replace(b'name="allowed"\r\n\r\nyes',b'name="offset"\r\n\r\n'+offset.encode()).replace(
            b'ignored.csv',b'ignored.xlsx')

    def test_uncertain_calls(self):
        from html import unescape
        import sheets
        def form(page,action):
            body = page.split('action="./'+action+'"',1)[1].split('</form>',1)[0]
            return {k:unescape(v) for k,v in re.findall('type="hidden" name="([^"]+)" value="([^"]*)"',body)}
        def send(action,value,**opts):
            raw = sheets.write([['id','phone','备注'],['A','13844440001',value]])
            return self.request('/intake-'+action,self.sheet_upload(raw,**opts))
        def apply():
            return self.request('/intake-apply',dict(ticket=self.session.pending['ticket'],ui='zh',
                                                      confirm_batch='yes',confirm_updates='yes'))
        send('preview','ok')
        apply()
        self.request('/review',dict(ids='1',status='approved',expected='pending'))
        out = self.path.with_name('refusals.xlsx')
        note = '고객이 수신거부 요청'
        page = send('writeback',note,output=str(out))
        self.assertFalse(out.exists())
        for value in ('没有写电话','第 2 行','possible_refusal=yes'):
            self.assertIn(value,page)
        self.assertIn('1 条可能是拒绝',self.request('/intake?panel=writeback&ui=zh'))
        self.request('/note-decision',dict(form(self.request('/?id=1'),'note-decision'),decision='allow'))
        send('writeback',note,output=str(out))
        self.assertTrue(out.exists())
        out.unlink()
        note = 'customer opted out of contact'
        send('writeback',note,output=str(out))
        self.assertFalse(out.exists())
        for page in (send('preview',note),apply()):
            self.assertIn('1 条可能是拒绝',page)
        self.request('/review',dict(ids='1',status='pending',expected='approved'))
        for action in ('review-page','review'):
            fields = form(self.request('/?ui=zh'),action)
            if action=='review':
                fields.update(ids='1',expected='pending')
            page = self.request('/'+action,dict(fields,status='approved',ui='zh'))
            self.assertIn('1 条可能是拒绝',page)
            page = self.request('/review-confirm',form(page,'review-confirm'))
            self.assertTrue(core.get(self.db,'sales',1)['possible_refusal'])
            self.request('/review-undo',form(page,'review-undo'))
        detail = self.request('/?id=1')
        page = self.request('/review-next',dict(form(detail,'review-next'),status='approved'))
        self.assertNotIn('possible_refusal',core.get(self.db,'sales',1))
        send('writeback',note,output=str(out))
        self.assertTrue(out.exists())
        self.request('/review-undo',form(page,'review-undo'))
        self.assertTrue(core.get(self.db,'sales',1)['possible_refusal'])

    def test_page_review(self):
        from html import unescape
        def form(page,action):
            body = page.split('action="./'+action+'"',1)[1].split('</form>',1)[0]
            return {k:unescape(v) for k,v in re.findall('type="hidden" name="([^"]+)" value="([^"]*)"',body)}
        core.ingest(self.db,'sales',[dict(platform='demo',source_id=str(i),text='GEO') for i in range(5)],'json','test')
        path = '/?status=pending&limit=2&order=arrival&query=GEO'
        page = self.request(path)
        preview = self.request('/review-page',dict(form(page,'review-page'),status='approved'))
        self.assertIn('#1',preview)
        self.assertIn('#2',preview)
        self.assertNotIn('autofocus',preview)
        self.assertEqual(preview.count('<button>确认'),2)
        self.assertIn('GEO',preview.split('<li>')[1].split('</li>')[0])
        import views
        row = dict(id=1,source_id='x',status='pending',no_message=True,staff_note='<test>'+'x'*200)
        note = views.page_confirmation('zh','', [row],'approved',{},'')
        for part in ['客服备注','&lt;test&gt;','…']:
            self.assertIn(part,note)
        self.assertNotIn('x'*120,note)
        self.assertNotIn('<li>#3',preview)
        data = form(preview,'review-confirm')
        core.review(self.db,'sales',[2],'rejected')
        self.request('/review-confirm',data,status=409)
        self.assertEqual(core.get(self.db,'sales',1)['status'],'pending')
        page = self.request(path)
        preview = self.request('/review-page',dict(form(page,'review-page'),status='approved'))
        page = self.request('/review-confirm',form(preview,'review-confirm'))
        self.assertIn('value="GEO"',page)
        self.assertIn('value="4"',page)
        self.assertEqual(core.details(self.db,'sales')['counts']['approved'],2)
        page = self.request('/review-undo',form(page,'review-undo'))
        self.assertEqual(core.details(self.db,'sales')['counts']['approved'],0)
        self.assertIn('value="1"',page)
        detail = self.request(path+'&id=3')
        after = self.request('/review-next',dict(form(detail,'review-next'),status='rejected'))
        self.assertIn('#4',after.split('<aside')[1])
        self.assertIn('value="GEO"',after)

    def test_remove(self):
        import ledger
        ledger.bind(self.db,None,'desk')
        batch = intake.Batch(core.dumps([STOP]),'json')
        args = self.db,'sales','web','synthetic'
        batch.run(*args,expected=batch.run(*args)['plan_id'],confirm_holds=True)
        self.request('/delete-task',{},status=403)
        self.s.allow_delete = True
        page = self.request('/delete-task',dict(ui='zh'))
        self.assertIn('失去',page)
        token = re.search('name="plan_id" value="([^"]+)"',page)[1]
        data = dict(plan_id=token,confirm='yes')
        self.request('/delete-task',data,status=400)
        self.request('/delete-task',dict(data,holds='yes'))
        core.create(self.db,'sales',core.task_config(PROFILES,'geo'))
        self.request('/',status=409)
        self.request('/review',dict(ids=1,status='approved',expected='pending'),status=409)

    def test_summary(self):
        import leads
        batch = leads.Batch('id,text,广告计划\na,hi,ABC\nb,hi,'.encode('utf-8-sig'),db=self.db)
        args = self.db,'sales','web','synthetic'
        batch.run(*args,expected=batch.run(*args)['plan_id'],confirm_batch=True)
        page = self.request('/?panel=summary')
        for word in ('未记录','ABC','样本不足','通过率','成交率','还没审','最近 7 天','最近 30 天','全部','type="date"','UTC','<button>查看</button>'):
            self.assertIn(word,page)
        self.assertNotIn('ABC',self.request('/?panel=summary&end=2000-01-01T00:00:00Z').split('<aside')[1])
        from datetime import date
        today = date.today().isoformat()
        for interval in ('7','30','all'):
            self.assertIn('ABC',self.request('/?panel=summary&span='+interval).split('<aside')[1])
        self.assertIn('ABC',self.request(f'/?panel=summary&start={today}&end={today}').split('<aside')[1])
        self.assertNotIn('ABC',self.request('/?panel=summary&end=2000-02-29').split('<aside')[1])
        for invalid in ('group_by=other','start=2026-02-30','end=9999-12-31','span=300','start=2026-02-01&end=2026-01-30'):
            self.request('/?panel=summary&'+invalid,status=400)

    def test_ad_entry(self):
        from unittest.mock import patch
        import sheets
        page = self.request('/intake')
        self.assertIn('class="sheet" open',page)
        self.assertLess(page.index('.xlsx,.csv'),page.index('<details class="strict">'))
        error = self.request('/intake-preview',self.form(ui='zh',upload=sheets.write([['id'],['a']])).replace(
            b'ignored.csv',b'ignored.xlsx'),status=400)
        self.assertIn('广告线索表',error)
        queue = self.request('/')
        self.assertIn('生成带电话的表',queue)
        self.assertIn('panel=writeback',queue)
        from html import unescape
        downloads = self.path.parent/('移走 & 下载' if testenv.WINDOWS else 'Downloads')
        downloads.mkdir()
        location = (patch('winfiles.downloads',return_value=downloads) if testenv.WINDOWS
                    else patch.dict('os.environ',HOME=str(self.path.parent)))
        with location:
            def path():
                form = self.request('/intake?ui=zh&panel=writeback')
                self.assertIn('action="./intake-writeback"',form)
                self.assertIn('只写还没联系的',form)
                value = unescape(re.search(r'name="output" value="([^"]+)"',form)[1])
                if testenv.WINDOWS:
                    self.assertTrue(Path(value).is_absolute())
                else:
                    self.assertTrue(value.startswith('~/Downloads/'))
                return Path(value).expanduser()
            first = path()
            self.assertEqual(first.parent,downloads)
            self.assertTrue(first.name.startswith('RUNE-sales-'))
            first.touch()
            self.assertNotEqual(path(),first)
            self.assertFalse(path().exists())
            output = downloads/'absent'/'new.xlsx'
            error = self.request('/intake-writeback',self.sheet_upload(b'id,text\na,b',output=str(output)),status=400)
            self.assertIn('目录不存在',error)
            self.assertNotIn('请填写',error)
        self.s.allow_export = False
        self.assertNotIn('panel=writeback',self.request('/'))
        self.request('/intake?panel=writeback',status=403)

    def test_offset_default(self):
        import datetime
        import leads
        import sheets
        data = sheets.write([['创建时间','小红书号'],['2026-12-01 12:35','TESTONLY']])
        page = self.request('/intake')
        self.assertIn('按导出平台的时区填',page)
        offset = re.search(r'name="offset" value="([^"]+)"',page)[1]
        self.assertEqual(offset.replace(':',''),datetime.datetime.now().astimezone().strftime('%z'))
        raw = leads.Batch(data,db=self.db)
        self.assertNotIn('published',raw.rows[0][1])
        for value in (offset,'-04:00',''):
            page = self.request('/intake-preview',self.sheet_upload(data,value))
            row = self.session.pending['batch'].rows[0][1]
            self.assertEqual(row['source_id'],raw.rows[0][1]['source_id'])
            self.assertEqual('published' in row,bool(value))
            self.assertIn('UTC'+value if value else '缺少 UTC 偏移',page)
            self.assertIn('name="offset" value="'+value+'"',page)

    def test_concise_preview(self):
        import sheets
        data = sheets.write([['创建时间','手机号'],['2026-12-01 12:35','13800000000'],['','13800000001']])
        page = self.request('/intake-preview',self.sheet_upload(data,'+08:00'))
        for noise in ['忽略空白行','联系方式已替换','XLSX</b> · XLSX','<small>重复</small>']:
            self.assertNotIn(noise,page)
        self.assertLess(page.index('缺少创建时间'),page.index('列的对应关系'))
        self.assertLess(page.index('确认并写入'),page.index('列的对应关系'))
        self.assertIn('2<br><bdi title="ad-',page)
        ref = self.session.pending['batch'].rows[0][1]['source_id']
        result = self.request('/intake-apply',dict(ticket=self.session.pending['ticket'],ui='zh',confirm_batch='yes'))
        queue = self.request('/?query='+ref)
        self.assertIn('title="'+ref+'"',queue)
        self.assertIn('12:35</small>',queue)
        self.assertIn('value="'+ref+'"',self.request('/?id=1'))
        for body in (page,result):
            self.assertIn('#3 · 缺少创建时间',body)
            self.assertIn('跳过 1 行',body)

    def test_return_calls(self):
        import csv, io, sheets
        self.session.lead_sheet = True
        raw = sheets.write([['id','phone','text'],['a','13810001001','hi']])
        self.request('/intake-preview',self.sheet_upload(raw))
        self.request('/intake-apply',dict(ticket=self.session.pending['ticket'],confirm_batch='yes'))
        self.request('/review',dict(ids='1',status='approved',expected='pending'))
        dest = self.path.with_name('calls.xlsx')
        self.request('/intake-writeback',self.sheet_upload(raw,output=str(dest)))
        rows = list(csv.reader(io.StringIO(sheets.read(dest.read_bytes())[0])))
        rows[1][-10] = '成交'
        rows[1][-2] = '2026-12-31'
        data = sheets.write(rows)
        self.assertIn('导回跟进',self.request('/intake-preview',self.sheet_upload(data),status=400))
        def preview():
            page = self.request('/intake-return',self.sheet_upload(data))
            self.assertIn('1 条变化',page)
            self.assertNotIn('13810001001',page+str(vars(self.session.pending['batch'])))
            return self.session.pending['ticket']
        rows[1][-10] = '过几天再看'
        rows[1][-2] = '明天'
        page = self.request('/intake-return',self.sheet_upload(sheets.write(rows)))
        self.assertIn('过几天再看',page)
        self.assertIn('第 2 行',page)
        self.assertIn('name="group1"',page)
        self.request('/intake-apply',dict(ticket=self.session.pending['ticket'],group1='interested'))
        self.assertEqual(core.get(self.db,'sales',1)['follow']['status'],'interested')
        first = preview()
        import follow
        follow.save(self.db,'sales',[dict(id=1,expected=1,status='waiting')])
        self.request('/intake-apply',dict(ticket=first),status=409)
        second = preview()
        self.request('/intake-apply',dict(ticket=second,ids='2'))
        self.assertEqual(core.get(self.db,'sales',1)['follow']['status'],'won')

    def test_switch_sources(self):
        import sheets
        self.session.lead_sheet = True
        page = self.request('/intake')
        self.assertIn('multiple',page)
        self.assertIn('data-files',page)
        raw = sheets.write([['id','text'],['a','hi']])
        for name in ('first','second'):
            self.request('/intake-source',dict(source=name,basis='basis-'+name))
            preview = self.request('/intake-preview',self.sheet_upload(raw,account=name))
            if name=='second':
                self.assertIn('first',preview)
            self.request('/intake-apply',dict(ticket=self.session.pending['ticket'],confirm_batch='yes'))
        self.request('/intake-source',dict(source='third',basis='synthetic'))
        target = self.path.with_name('wrong.xlsx')
        warning = self.request('/intake-writeback',self.sheet_upload(raw,output=str(target)),status=400)
        self.assertIn('多数编号',warning)
        self.assertFalse(target.exists())
        page = self.request('/intake-source',dict(source='first',basis=''))
        self.assertIn('basis-first',page)
        self.request('/intake-preview',self.sheet_upload(raw,account='second'),status=409)
        self.assertIn('first',self.request('/intake?panel=writeback'))

    def test_preview_spacing(self):
        ref = '123456789012345678901234'
        import sheets
        raw = sheets.write([['id','text'],[ref,'GEO']])
        page = self.request('/intake-preview',self.sheet_upload(raw))
        self.assertIn('1234567…1234',page)
        self.assertIn('.proportions i{background',page)
        self.assertIn('.confirm-panel .permission.update',page)
        self.assertIn('.c-id label{white-space:nowrap',page)
        self.assertIn('.returned form+form{margin-top:',page)

    def test_daily_change(self):
        from html import unescape
        import sheets
        rows = [['id','手机号','备注','线索标签','留言','许可'],['A','13820260001','本人','','询价','是'],
                ['B','13820260002','记录','','hello','是'],['C','13820260003','','','报价','是']]
        def send(path,**opts):
            return self.request('/intake-'+path,self.sheet_upload(sheets.write(rows),**opts))
        send('preview')
        self.request('/intake-apply',dict(ticket=self.session.pending['ticket']))
        for i in range(1,4):
            self.request('/review',dict(ids=str(i),status='approved',expected='pending'))
        first = self.path.with_name('day1.xlsx')
        send('writeback',output=str(first))
        self.assertTrue(first.exists())
        page = self.request('/?id=1')
        queue = unescape(re.search('name="queue" value="([^"]+)"',page)[1])
        self.request('/follow',dict(ids='1:0',status='contacted',queue=queue,note='later'))
        rows[1][2]='老板 要报价'
        rows[2][3]='客户要求不要再联系'
        rows[3][1]='13820260004'
        rows.append(['D','13820260001','新','','问价','是'])
        page=send('preview')
        self.assertIn('name="confirm_updates" value="yes" checked',page)
        self.assertIn('本人 → 老板 要报价',page)
        self.assertIn('同一客户',page)
        self.assertIn('不要再联系',page)
        self.assertNotIn('1382026',page+str(vars(self.session.pending['batch'])))
        self.request('/intake-apply',dict(ticket=self.session.pending['ticket'],confirm_updates='yes'))
        self.request('/review',dict(ids='4',status='approved',expected='pending'))
        self.assertIn('审核后有更新',self.request('/?updated=yes&ui=zh'))
        second = self.path.with_name('day2.xlsx')
        result=send('writeback',output=str(second),allrows='waiting')
        self.assertNotIn('1382026',result)
        self.assertNotIn('联系方式与导入时不同',result)
        self.assertIn('同一客户已跟进',result)
        self.assertEqual(sheets.read(second.read_bytes())[0].count('1382026'),1)
        self.assertIn('13820260004',sheets.read(second.read_bytes())[0])

        # Direct corrections apply to this field only, even on another day's file.
        self.request('/review',dict(ids='2',status='approved',expected='rejected'))
        third = self.path.with_name('corrected.xlsx')
        send('writeback',output=str(third))
        self.assertIn('13820260002',sheets.read(third.read_bytes())[0])
        self.assertNotIn('data-reason="staff_refusal"',send('preview'))
        self.request('/intake-apply',dict(ticket=self.session.pending['ticket']))
        rows[2][2] = '客户对回访有投诉倾向'
        warning = '留言或备注可能是拒绝，先看原文'
        self.assertIn(warning,send('preview'))
        self.request('/intake-apply',dict(ticket=self.session.pending['ticket'],confirm_updates='yes'))
        self.assertIn('class="caution"',self.request('/?possible_refusal=yes'))
        def decision(action):
            page = self.request('/?id=2')
            form = page.split('action="./note-decision"',1)[1].split('</form>',1)[0]
            self.assertIn(warning,form)
            fields = dict(re.findall('name="(version|ids)" value="([^"]+)"',form))
            fields['decision'] = action
            self.request('/note-decision',fields)
            self.request('/note-decision',fields,status=409)
            self.assertNotIn('action="./note-decision"',self.request('/?id=2'))
        decision('allow')
        self.assertNotIn('class="caution"',send('preview'))
        rows[2][2] += '，请核实'
        self.assertIn(warning,send('preview'))
        self.request('/intake-apply',dict(ticket=self.session.pending['ticket'],confirm_updates='yes'))
        decision('stop')
        self.assertEqual(core.get(self.s.db,'sales',2)['status'],'rejected')

    def test_workbook_return(self):
        import sheets
        output = self.path.with_name('calls.xlsx')
        data = sheets.write([['创建时间','手机号','备注','广告计划'],['2026-12-01 12:35','13800000000','怎么收费','A']])
        def workbook(**opts):
            form = self.form(fmt='leads',upload=data,**opts)
            return form.replace(b'name="allowed"\r\n\r\nyes',b'name="offset"\r\n\r\n').replace(b'ignored.csv',b'ignored.xlsx')
        page = self.request('/intake-preview',workbook())
        for text in ['mapremark','From your own ad form','Staff note','XLSX','Campaign']:
            self.assertIn(text,page)
        self.assertNotIn('13800000000',page+str(vars(self.session.pending['batch'])))
        self.request('/intake-apply',dict(ticket=self.session.pending['ticket'],confirm_batch='yes'))
        def assess(ident):
            frames = [dict(method='initialize',id=1,params=dict(protocolVersion='2025-11-25',
                      capabilities={},clientInfo=dict(name='local',version='1'))),
                      dict(method='notifications/initialized'),
                      dict(method='tools/call',id=2,params=dict(name='assess',arguments=dict(
                           items=[dict(id=ident,category='uncertain',reason='check',expected=0)])))]
            wire = ''.join(json.dumps(dict(f,jsonrpc='2.0'))+'\n' for f in frames).encode()
            p = subprocess.run(CLI+['--state',str(self.path.parent),'mcp','sales','--allow-assess'],
                               input=wire,capture_output=True,timeout=12)
            self.assertEqual(p.returncode,0)
            self.assertFalse(json.loads(p.stdout.splitlines()[-1])['result']['isError'])
        assess(1)
        self.request('/review',dict(ids='1',status='approved',expected='pending'))
        self.s.allow_export = False
        self.request('/intake-writeback',workbook(output=str(output)),status=403)
        self.s.allow_export = True
        page = self.request('/intake-writeback',workbook(output=str(output)))
        self.assertIn('1 row',page)
        self.assertIn(str(output),page)
        self.assertNotIn('13800000000',page)
        self.assertIn('13800000000',sheets.read(output.read_bytes())[0])
        self.assertIn('Uncertain',sheets.read(output.read_bytes())[0])
        import follow
        follow.save(self.db,'sales',[dict(id=1,expected=0,status='contacted')])
        dest = self.path.with_name('filtered.xlsx')
        page = self.request('/intake-writeback',workbook(output=str(dest),allrows='waiting',ui='ko'))
        self.assertIn('연락 전 상태가 아님',page)
        self.assertFalse(dest.exists())
        self.assertEqual(testenv.mode(output),0o600)
        self.request('/intake-writeback',workbook(output=str(output)),status=400)
        data = sheets.write([['创建时间','手机号','备注','广告计划'],['2026-12-01 12:35','13800000000','怎么收费','A'],
                             ['2026-12-02 12:35','13800000001','','A']])
        missing = self.request('/intake-writeback',workbook(output=str(dest),ui='zh'))
        self.assertIn('这份表有 1 行还没导入，先导入并审核',missing)
        self.assertIn('./intake?ui=zh',missing)
        self.request('/intake-preview',workbook())
        self.assertEqual(self.session.pending['plan']['duplicates'],1)
        self.request('/intake-apply',dict(ticket=self.session.pending['ticket'],confirm_batch='yes'))
        assess(2)
        self.request('/review',dict(ids='2',status='approved',expected='pending'))
        output = self.path.with_name('second.xlsx')
        page = self.request('/intake-writeback',workbook(output=str(output)))
        self.assertIn('2 row',page)
        self.assertIn('13800000001',sheets.read(output.read_bytes())[0])

    def test_lead_upload(self):
        raw = (ROOT/'examples/leads.csv').read_text(encoding='utf-8').encode('utf-16')
        def form(data):
            return self.form(fmt='leads',upload=data).replace(b'name="allowed"\r\n\r\nyes',b'name="offset"\r\n\r\n')
        def preview(data):
            page = self.request('/intake-preview',form(data))
            return page,dict(ticket=self.session.pending['ticket'])
        self.assertIn('name="offset"',self.request('/intake?ui=ko'))
        page,ticket = preview(raw)
        for term in ['UTF-16','昵称','Column matches','Lead ID ← 线索ID','XS001','confirm_batch','[contact removed]','UTC']:
            self.assertIn(term,page)
        self.assertNotIn('source_id',page)
        self.assertIn('编号 ← 线索ID',self.request('/intake?ui=zh'))
        self.assertIn('번호 ← 线索ID',self.request('/intake?ui=ko'))
        for term in ['FAKE_NICK','fake_wx000','13800000000','example_wx123']:
            self.assertNotIn(term,page+str(self.session.pending)+str(vars(self.session.pending['batch'])))
        self.assertIn('confirm_batch_required',self.request('/intake-apply',ticket,status=400))
        page,ticket = preview(raw)
        self.assertIn('data-added="4"',self.request('/intake-apply',dict(ticket,confirm_batch='yes')))
        page,ticket = preview(raw)
        self.assertEqual(self.session.pending['plan']['duplicates'],5)
        self.request('/intake-apply',dict(ticket,confirm_batch='yes'))
        self.request('/review',dict(ids='1',status='approved',expected='pending'))
        self.request('/review',dict(ids='2',status='approved',expected='pending'))
        page,ticket = preview(b'id,message,permission\nXS001,,withdrawn')
        self.assertNotIn('name="confirm_batch"',page)
        self.request('/intake-apply',dict(ticket,confirm_holds='yes'))
        self.assertEqual([x['source_id'] for x in json.loads(self.request('/export?status=approved'))['items']],['xs001'])
        for data,term in [(b'id,text,message\n1,a,b','message'),(b'PK\x03\x04','CSV UTF-8'),
                          (b'id,text\n'+b'1,a\n'*5003,'5003'),(b'id,text\n13800000000,a','phone')]:
            page = self.request('/intake-preview',form(data),status=400)
            self.assertIn(term,page)
            self.assertNotIn('13800000000',page)
        page,_ = preview(b'id,message,time\n1,GEO,bad')
        self.assertIn('incomplete times',page)
        for data,expected in [(b'id,message\n=bad,GEO','letters'),(b'id,message\n7E+18,GEO','scientific')]:
            page = self.request('/intake-preview',form(data),status=400)
            self.assertIn(expected,page)
        for token in [b'FAKE_NICK',b'13800000000',b'fake_wx000',b'example_wx123']:
            self.assertNotIn(token,self.path.read_bytes())

    """Real HTTP messages to a loopback listener, with an isolated synthetic store."""
    mime = 'multipart/form-data; boundary="Rune.Test-01"'

    def setUp(self):
        temp = testenv.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(temp.cleanup)
        self.path = Path(temp.name)/'local.sqlite'
        self.db = core.database(self.path)
        self.path.chmod(0o600)
        self.addCleanup(self.db.close)
        core.create(self.db,'sales',core.task_config(PROFILES,'geo'))
        self.session = intake_desk.Session(self.db,'sales','web','synthetic')
        self.s = desk.server(self.db,'sales','',True,allow_export=True,intake=self.session)
        self.addCleanup(self.s.server_close)
        self.s.timeout = 3

    def request(self, path, data=None, *, status=200, headers=None):
        conn = http.client.HTTPConnection('127.0.0.1',self.s.server_port,timeout=4)
        try:
            default = {'Origin':'http://'+self.s.host}
            if isinstance(data,dict):
                data = urlencode(dict({'ui':'en','csrf':self.s.token},**data))
                default['Content-Type'] = 'application/x-www-form-urlencoded'
            elif data is not None:
                default['Content-Type'] = self.mime
            default.update(headers or {})
            conn.request('GET' if data is None else 'POST',self.s.prefix+path,data,default)
            self.s.handle_request()
            response = conn.getresponse()
            body = response.read().decode()
            self.assertEqual(response.status,status,(path,body[-170:]))
            self.assertEqual(response.getheader('Cache-Control'),'no-store')
            self.assertIn("form-action 'self'",response.getheader('Content-Security-Policy'))
            return body
        finally:
            conn.close()

    def form(self, **overrides):
        values = dict(csrf=self.s.token,ui='en',allowed='yes',fmt='json',
                      mapping='',upload=core.dumps(ONE).encode(),pasted='')
        values.update(overrides)
        body = b''
        for key,value in values.items():
            heading = '--Rune.Test-01\r\nContent-Disposition: form-data; name="'+key+'"'
            if key == 'upload':
                heading += '; filename="../../ignored.csv"\r\nContent-Type: text/csv'
            raw = value if isinstance(value,bytes) else value.encode()
            body += heading.encode()+b'\r\n\r\n'+raw+b'\r\n'
        return body+b'--Rune.Test-01--\r\n'

    def preview(self, **changes):
        body = self.request('/intake-preview',self.form(**changes))
        self.assertIn('data-step="2"',body)
        match = re.findall(r'name="ticket" value="([\w-]{43})"',body)
        self.assertEqual(len(match),2)
        self.assertEqual(match[0],match[1])
        return {'ticket':match[0]}

    def ticket_scope(self):
        self.session = intake_desk.Session(self.db,'sales','web','synthetic',kind='support')
        self.s.intake = self.session
        return dict(ticket_ref='case_1',permission='allowed',role='customer',turn='1',revision='1',
                    message='GEO quote')

    def test_support_gates_in_one_batch_and_stale_download(self):
        a=self.ticket_scope()
        b=dict(a,ticket_ref='case_2')
        first = self.preview(upload=core.dumps([a,b]))
        self.request('/intake-apply',first)
        self.request('/review',dict(ids='1',status='approved',expected='pending'))
        before = exports.approved(self.db,'sales',{})['items_sha256']
        download = dict(format='json',filters='{}',expected=before)
        self.assertEqual(json.loads(self.request('/approved',download))['total'],1)
        revised=dict(a,revision='2',message='GEO cost <b>ask</b>')
        hidden=dict(b,permission='declined',message='PRIVATE_HOLD')
        reply=dict(a,role='staff',message='PRIVATE_STAFF')
        data=core.dumps([revised,hidden,reply])
        for confirmation,expected in [('confirm_holds','confirm_updates_required'),
                                      ('confirm_updates','confirm_holds_required')]:
            ticket=self.preview(upload=data)
            body=self.request('/intake?ui=en')
            self.assertIn('Already approved 1',body)
            self.assertIn('v1 → v2 · Approved',body)
            self.assertIn('GEO cost &lt;b&gt;ask&lt;/b&gt;',body)
            self.assertNotIn('PRIVATE_',body)
            result=self.request('/intake-apply',dict(ticket,**{confirmation:'yes'}),status=400)
            self.assertIn(expected,result)
            self.assertEqual(core.details(self.db,'sales')['total'],2)
            self.assertEqual(json.loads(self.request('/approved',download))['total'],1)
            self.request('/intake-apply',ticket,status=409)

        ticket=self.preview(upload=b'',pasted=data)
        params=dict(ticket,confirm_updates='yes',confirm_holds='yes')
        self.request('/intake-apply',params,headers={'Origin':'null'},status=403)
        self.request('/intake-apply',dict(params,csrf='bogus'),status=403)
        receipt=self.request('/intake-apply',params)
        self.assertIn('data-replaced="1"',receipt)
        self.assertIn('data-hidden="1"',receipt)
        self.assertNotIn('PRIVATE_','\n'.join(self.db.iterdump()))
        self.assertEqual(core.details(self.db,'sales')['total'],1)
        self.request('/approved',download,status=409)
        self.request('/?id=1',status=400)
        self.request('/?id=2',status=400)
        page=json.loads(self.request('/export'))
        self.assertEqual([(r['id'],r['status']) for r in page['items']],[(3,'pending')])
        approved=exports.approved(self.db,'sales',{})
        current=dict(download,expected=approved['items_sha256'])
        self.assertEqual(approved['total'],0)
        self.request('/approved',current,status=409)  # Empty approvals cannot be downloaded.
        self.assertIn('Ticket revision',self.request('/?id=3&ui=en'))
        self.request('/intake-apply',params,status=409)
        self.assertEqual(len(intake.log(self.db,'sales')),2)
        self.assertFalse(intake.log(self.db,'sales',source='web'))
        self.assertEqual(len(intake.log(self.db,'sales',source='web',kind='support')),2)

    def test_support_cannot_elevate_review_or_switch_source(self):
        self.assertIn('invalid_form',self.request('/intake-apply',
                      dict(self.preview(),confirm_updates='yes'),status=400))
        a=self.ticket_scope()
        self.s.writable=False
        self.request('/intake-preview',self.form(allowed='',upload=core.dumps(a)),status=400)
        self.request('/intake-preview',self.form(kind='form',upload=core.dumps(a)),status=400)
        self.request('/intake-preview',self.form(upload=core.dumps(a)),headers={'Host':'localhost'},status=403)
        ticket=self.preview(upload=core.dumps(a))
        self.request('/intake-apply',dict(ticket,source='elsewhere'),status=400)
        self.request('/intake-apply',ticket)
        self.assertNotIn('action="./review-next"',self.request('/?id=1'))
        self.request('/review-next',{},status=403)
        self.request('/review',dict(ids=1,status='approved',expected='pending'),status=403)
        self.assertEqual(core.get(self.db,'sales',1)['status'],'pending')
        self.s.writable=True
        self.assertIn('action="./review-next"',self.request('/?id=1'))
        self.request('/review',dict(ids=1,status='rejected',expected='pending'))
        detail = self.request('/?id=1').split('<aside')[1]
        self.assertIn('name="expected" value="rejected"',detail)
        self.assertNotIn('button name="status" value="rejected"',detail)
        with self.assertRaisesRegex(core.Problem,'invalid_intake_kind'):
            intake_desk.Session(self.db,'sales','web','synthetic',kind='other')

    def test_cancel_replace_expire_and_replay(self):
        self.assertIn('enctype="multipart/form-data"',self.request('/intake'))
        first = self.preview()
        self.assertIn(first['ticket'],self.request('/intake?ui=ko'))
        self.assertFalse(core.details(self.db,'sales')['total'])
        newer = self.preview()
        self.assertNotEqual(first,newer)
        self.request('/intake-apply',first,status=409)
        self.assertIn('Preview cancelled',self.request('/intake-cancel',newer))
        self.request('/intake-apply',newer,status=409)
        expired = self.preview()
        self.session.pending['expiry'] = 0
        self.request('/intake-apply',expired,status=409)
        self.assertIsNone(self.session.pending)
        self.assertFalse(intake.log(self.db,'sales'))
        ticket = self.preview()
        self.request('/intake-apply',dict(ticket,csrf='bad'),status=403)
        self.request('/intake-apply',dict(ticket,ids=1),status=400)
        self.request('/intake-apply',dict(ticket,source='other'),status=400)
        self.assertIn('data-added="1"',self.request('/intake-apply',ticket))
        self.request('/intake-apply',ticket,status=409)
        self.assertEqual(len(intake.log(self.db,'sales')),1)
        self.assertIn('Added 1',self.request('/intake?ui=en'))

    def test_withdrawal_covers_queue_evidence_approval_and_download(self):
        self.request('/intake-apply',self.preview())
        self.request('/review',dict(ids='1',status='approved',expected='pending'))
        self.assertIn('GEO quote',self.request('/?id=1'))
        expected = exports.approved(self.db,'sales',{})['items_sha256']
        data = dict(format='json',filters='{}',expected=expected)
        self.assertEqual(json.loads(self.request('/approved',data))['total'],1)
        blocked = dict(STOP,service_request='NEVER_RENDER_THIS')
        ticket = self.preview(upload=core.dumps(blocked))
        preview = self.request('/intake?ui=en')
        self.assertIn('Already approved 1',preview)
        self.assertIn('#1 · demo_a</bdi>',preview)
        self.assertIn('Hide 1 · Approved 1',preview)
        self.assertNotIn('NEVER_RENDER_THIS',preview)
        self.assertIn('confirm_holds_required',self.request('/intake-apply',ticket,status=400))
        self.assertEqual(core.details(self.db,'sales')['total'],1)
        ticket = self.preview(upload=core.dumps(blocked))
        result = self.request('/intake-apply',dict(ticket,confirm_holds='yes'))
        self.assertIn('data-hidden="1"',result)
        self.assertEqual(json.loads(self.request('/export'))['total'],0)
        self.request('/?id=1',status=400)
        self.request('/approved',data,status=409)
        self.request('/review',dict(ids=1,status='pending',expected='approved'),status=400)
        self.assertNotIn('GEO quote',self.request('/intake-preview',self.form()))
        self.assertNotIn('NEVER_RENDER_THIS','\n'.join(self.db.iterdump()))

    def test_other_tasks_and_sources_do_not_expire_upload(self):
        ticket = self.preview()
        peer = core.database(self.path)
        self.addCleanup(peer.close)
        core.create(peer,'other',core.task_config(PROFILES,'geo'))
        args = peer,'sales','other','synthetic',core.dumps(ONE),'json'
        plan = intake.process(*args)
        intake.process(*args,expected=plan['plan_id'])
        self.assertIn('GEO quote',self.request('/intake?ui=en'))
        self.request('/intake-apply',ticket)
        self.assertEqual(core.details(self.db,'sales')['total'],2)

    def test_changes_in_another_connection_disable_an_old_preview(self):
        ticket = self.preview()
        peer = core.database(self.path)
        self.addCleanup(peer.close)
        args = peer,'sales','web','synthetic',core.dumps(STOP),'json'
        plan = intake.process(*args)
        intake.process(*args,expected=plan['plan_id'],confirm_holds=True)
        body = self.request('/intake?ui=en')
        self.assertNotIn('GEO quote',body)
        self.assertIn('data-step="1"',body)
        self.assertIsNone(self.session.pending)
        self.request('/intake-apply',ticket,status=409)
        self.assertFalse(core.details(self.db,'sales')['total'])
        self.assertNotIn('GEO quote',self.request('/intake-preview',self.form()))

    def test_ticket_rechecked_after_obtaining_sqlite_write_lock(self):
        peer = core.database(self.path)
        self.addCleanup(peer.close)
        ticket = self.preview()
        writes = []

        def commit_elsewhere(sql):
            if sql == 'BEGIN IMMEDIATE' and not writes:
                args = peer,'sales','web','synthetic',core.dumps(STOP),'json'
                plan = intake.process(*args)
                intake.process(*args,expected=plan['plan_id'],confirm_holds=True)
                writes.append(sql)
        self.db.set_trace_callback(commit_elsewhere)
        try:
            self.request('/intake-apply',ticket,status=409)
        finally:
            self.db.set_trace_callback(None)
        self.assertEqual(writes,['BEGIN IMMEDIATE'])
        self.assertFalse(core.details(self.db,'sales')['total'])
        self.assertEqual(len(intake.log(self.db,'sales')),1)
        self.assertFalse(self.db.in_transaction)

    def test_ticket_expiration_while_waiting_for_write_lock(self):
        ticket = self.preview()
        expiry = self.session.pending['expiry']
        now = [expiry-1]

        def delay(sql):
            if sql == 'BEGIN IMMEDIATE':
                now[0] = expiry
        self.db.set_trace_callback(delay)
        try:
            with patch('intake_desk.time.monotonic',side_effect=lambda:now[0]):
                with self.assertRaisesRegex(core.Problem,'plan_changed'):
                    self.session.finish('apply',ticket)
        finally:
            self.db.set_trace_callback(None)
        self.assertFalse(intake.log(self.db,'sales'))
        self.assertIsNone(self.session.pending)
        self.assertFalse(self.db.in_transaction)

    def test_scope_and_review_changes_invalidate_pending_upload(self):
        self.request('/intake-apply',self.preview())
        ticket = self.preview(upload=core.dumps(STOP))
        core.review(self.db,'sales',[1],'approved')
        core.review(self.db,'sales',[1],'pending',expected='approved')
        self.request('/intake-apply',dict(ticket,confirm_holds='yes'),status=409)
        self.assertEqual(core.get(self.db,'sales',1)['status'],'pending')
        self.assertEqual(len(intake.log(self.db,'sales',source='web')),1)
        self.assertEqual(intake.log(self.db,'sales',source='other'),[])

    def test_headers_disabled_and_demo_paths_fail_closed(self):
        for headers in [{'Host':'localhost'}, {'Origin':'null'}, {'Sec-Fetch-Site':'cross-site'},
                        {'Content-Type':'application/json'}, {'Transfer-Encoding':'identity'}]:
            self.request('/intake-preview',self.form(),headers=headers,status=403)
        self.request('/intake-preview',self.form(),headers={'Content-Length':str(intake_desk.MAX_BODY+1)},
                     status=413)
        self.request('/intake-preview',self.form(csrf='invalid'),status=403)
        self.request('/intake-preview',dict(sample='inquiries'),status=403)
        self.request('/intake?ui=en&ui=zh',status=400)
        self.request('/intake?id=1',status=400)
        self.request('/intake?ui=xx',status=400)
        self.s.intake = None
        self.request('/intake',status=404)
        self.request('/intake-preview',self.form(),status=403)
        self.request('/intake-apply',{'ticket':'bogus'},status=403)
        with self.assertRaisesRegex(core.Problem,'invalid_sample'):
            intake_desk.Session(self.db,'sales','web','synthetic',synthetic=True)
        memory = core.database(':memory:')
        self.addCleanup(memory.close)
        core.create(memory,'sales',core.task_config(PROFILES,'geo'))
        self.s = desk.server(memory,'sales','',True,allow_export=True,
                             intake=intake_desk.Session(memory,'sales','web','synthetic',synthetic=True))
        self.addCleanup(self.s.server_close)
        self.request('/intake-preview',self.form(),status=403)
        self.request('/intake-preview',dict(sample='../inquiries'),status=400)
        self.request('/intake-preview',dict(sample='inquiries',upload='fake'),status=400)
        with patch('intake.Path.read_bytes',return_value=b'changed'):
            self.assertIn('sample_changed',self.request('/intake-preview',dict(sample='inquiries'),status=400))
        self.assertFalse(intake.log(self.db,'sales'))
        self.assertFalse(intake.log(memory,'sales'))

    def test_flat_upload_parser_and_validation(self):
        data = [dict(ONE,published='SECRET'),dict(ONE,service_request='13812345678')]
        output = self.request('/intake-preview',self.form(upload=core.dumps(data)),status=400)
        for key in ('published','service_request','invalid_time','sensitive_or_markup','UTC'):
            self.assertIn(key,output)
        self.assertNotIn('SECRET',output)
        self.assertNotIn('13812345678',output)
        good = self.form()
        self.assertEqual(intake_desk.form(good[:-2],self.mime)['upload'],[core.dumps(ONE).encode()])
        for data in [good+b'\r\n',good[:-4],b'a'+good,good.replace(b'\r\n',b'\n'),
                     good.replace(b'name="fmt"',b'name="ui"'),
                     good.replace(b'name="fmt"',b'name="unknown"'),
                     good.replace(b'ignored.csv',b'bad"\r\nX: 1'),
                     good.replace(b'text/csv',b'multipart/mixed; boundary=child'),
                     good.replace(b'../../ignored.csv',b''), self.form(mapping='m'*4097),
                     self.form(fmt='bad'), self.form(mapping='[]'), self.form(ui='xx'),
                     self.form(pasted='both'), self.form(upload=b''), self.form(allowed='no'),
                     self.form(upload=b'\xff'), self.form(pasted=b'\xff',upload=b'')]:
            with self.subTest(length=len(data)):
                self.request('/intake-preview',data,status=400)
        for mime in ['text/plain',self.mime+'; other=value',self.mime.replace('Rune.Test-01','x'*71)]:
            with self.assertRaises(core.Problem):
                intake_desk.form(good,mime)
        with self.assertRaisesRegex(core.Problem,'size_limit'):
            intake_desk.form(self.form(upload=b'a'*(intake.LIMIT+1)),self.mime)
        self.assertFalse(intake.log(self.db,'sales'))
        self.assertIsNone(self.session.pending)
        self.assertFalse(core.details(self.db,'sales')['total'])

    def test_mapped_fields_and_escaped_rendering(self):
        doc = 'id\tstatus\tbody\r\nq2\tallowed\tGEO <b>quote</b>\r\nq3\tunknown\tNEVER_SHOW'
        mapping = dict(source_id='id',permission='status',text='body')
        ticket = self.preview(upload=b'',pasted=doc,mapping=core.dumps(mapping),fmt='tsv')
        page = self.request('/intake?ui=ko')
        self.assertIn('&lt;b&gt;quote&lt;/b&gt;',page)
        self.assertNotIn('<b>quote</b>',page)
        self.assertNotIn('NEVER_SHOW',page)
        self.request('/intake-apply',ticket)
        self.assertEqual(core.get(self.db,'sales',1)['evidence']['text'],'GEO <b>quote</b>')
        self.assertNotIn('NEVER_SHOW','\n'.join(self.db.iterdump()))


if __name__=='__main__':
    unittest.main(verbosity=2)
