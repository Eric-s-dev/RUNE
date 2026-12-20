"""Invented offline advertising sheets only."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'app'))
import core
import leads
import rescore

PROFILES = core.decode((ROOT/'profiles.json').read_text())


class Ads(unittest.TestCase):
    def setUp(self):
        self.db = core.database(':memory:')
        self.addCleanup(self.db.close)
        core.create(self.db,'sales',core.task_config(PROFILES,'geo'))
        self.args = self.db,'sales','ads','synthetic'

    def apply(self,batch):
        plan = batch.run(*self.args)
        batch.run(*self.args,expected=plan['plan_id'],confirm_batch='permission' not in batch.mapping,
                  confirm_holds=bool(plan['new_holds']))
        return plan

    def test_refusal_language(self):
        from calls import refusal, classify
        yes = """客户说不要再打了
请勿联系
已退订
不同意电话回访
以后别再给我打电话
请不要再联络我
用户明确拒绝联系
不希望再收到短信
不要再打扰
停止联系
asked us not to call again
DO NOT CONTACT
please don't phone me
unsubscribed
opted out yesterday
no more calls please
stop texting me
never contact me again
remove me from your call list
doesn't want to be contacted
연락하지 마세요
다시 전화하지 말아 주세요
수신 거부
동의 철회
연락 금지
전화 거절 요청
연락을 원하지 않아요
문자 보내지 마세요
구독 취소
전화하지 말라고 함""".splitlines()
        no = """拒接两次，晚点再打
没接
客户拒绝了上家报价，想找我们
不要再打折了
说不需要代理费
怕打扰，先加微信
之前说别联系，今天又主动来问价
无效
空号
已成交
no answer
missed call
declined our proposal
not interested in discounts
please call later
did not call yet
do not call before noon
opted out but opted back in today
not unsubscribed
no more discounts
부재중
전화 안 받음
견적 거절
다음 주 연락
오전에 전화하지 마세요
구독 취소 아님
수신 거부 해제
가격 문의
잘못된 번호
계약 완료""".splitlines()
        for expected,examples in ((True,yes),(False,no)):
            self.assertEqual(len(examples),30)
            for phrase in examples:
                with self.subTest(phrase=phrase):
                    if phrase in ('已退订','停止联系','unsubscribed','opted out yesterday','수신 거부','동의 철회','구독 취소'):
                        self.assertEqual(classify(phrase),('',True))
                    else:
                        self.assertEqual(bool(refusal(phrase)),expected)

    def sheet(self,data):
        return leads.Batch(data.encode('utf-8-sig'),db=self.db)

    def test_alias_collision(self):
        stamp = ',2026-12-03 10:30:47'
        self.apply(self.sheet('phone,time\n13800000001'+stamp))
        self.apply(self.sheet('用户编号,time\nredX'+stamp))
        data = '用户编号,phone,time\nredX,13800000001'+stamp
        with self.assertRaisesRegex(core.Problem,'ambiguous_identity') as err:
            self.sheet(data[:-3]).run(*self.args)
        self.assertEqual(err.exception.details['rows'][0]['sheet_row'],2)
        self.assertEqual(self.sheet(data.replace('redX','redZ')).run(*self.args)['would_add'],0)

    def test_note_decision(self):
        import tempfile,writeback,ledger,lifecycle
        ledger.bind(self.db,'sales','cli')
        raw = 'id,phone,备注\na,13810000001,请不要再联系了\nb,13810000001,ok'
        self.apply(self.sheet(raw))
        core.review(self.db,'sales',[2],'approved')
        core.review(self.db,'sales',[1],'approved',expected='rejected')
        with tempfile.TemporaryDirectory() as d:
            def copy(s):
                return writeback.run(self.db,'sales','ads',s.encode('utf-8-sig'),Path(d)/'copy.xlsx')
            self.assertEqual(copy(raw)['written'],2)
            (Path(d)/"copy.xlsx").unlink()
            self.assertEqual(copy(raw.replace('请','以后请'))['written'],0)
        self.assertNotIn('staff_refusal_rows',self.apply(self.sheet(raw)))
        self.assertEqual(core.get(self.db,'sales',1)['status'],'approved')
        self.apply(self.sheet(raw.replace('请','以后请')))
        self.assertEqual(core.get(self.db,'sales',1)['status'],'rejected')
        core.review(self.db,'sales',[1],'approved',expected='rejected')
        p = lifecycle.purge(self.db,'sales','id',ident=1)
        lifecycle.purge(self.db,'sales','id',ident=1,expected=p['plan_id'],confirm=True)
        self.assertFalse(self.db.execute('SELECT 1 FROM ad_notes WHERE lead=1').fetchone())

    def test_reported_refusals(self):
        import calls
        for phrase in ('别再打来','不让打电话','不愿意接受推销电话','拒绝任何形式的回访',
                       'said never to call him again',
                       'asked to be taken off the list','연락 안 받겠다고'):
            with self.subTest(phrase=phrase):
                self.assertTrue(calls.refusal(phrase))
        for phrase in ('再打就投诉','要求删除联系方式','停止推送','번호 삭제 요청','전화하면 신고'):
            with self.subTest(phrase=phrase):
                self.assertEqual(calls.classify(phrase),('',True))
        for phrase in ('之前退订过短信，这次主动加微信要方案','客户不想联系上家了，找我们做',
                       'do not email, call his mobile','别打电话，加微信','晚上别打','他再打就能接通',
                       '不要发送合同原件','别打电话，改成短信','no calls, send a text instead'):
            self.assertFalse(calls.refusal(phrase))

    def test_possible_refusal(self):
        import calls,writeback,tempfile,sheets
        raw = 'id,备注\na,客户对回访有投诉倾向'
        p = self.apply(self.sheet(raw))
        self.assertTrue(p['rows'][0]['possible_refusal'])
        self.assertEqual(core.search(self.db,'sales',possible_refusal='yes')['total'],1)
        core.review(self.db,'sales',[1],'approved')
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'calls.xlsx'
            report = writeback.run(self.db,'sales','ads',raw.encode('utf-8-sig'),path)
            self.assertEqual(report['written'],0)
            self.assertFalse(path.exists())
            writeback.run(self.db,'sales','ads',raw.encode('utf-8-sig'),path,include_possible=True)
            self.assertIn('先看原文',str(sheets.read(path.read_bytes())[0]))
        version = calls.note_version(self.db,'sales',1)
        calls.decide(self.db,'sales',1,version,'allow')
        self.assertFalse(self.apply(self.sheet(raw))['rows'][0].get('possible_refusal'))
        self.assertEqual(core.search(self.db,'sales',possible_refusal='yes')['total'],0)
        self.apply(self.sheet(raw+'，待核对'))
        with self.assertRaises(core.Problem):
            calls.decide(self.db,'sales',1,version,'allow')
        calls.decide(self.db,'sales',1,calls.note_version(self.db,'sales',1),'stop')
        self.assertFalse(self.apply(self.sheet(raw+"，待核对"))["rows"][0].get("possible_refusal"))
        self.assertEqual(core.get(self.db,'sales',1)['status'],'rejected')
        self.assertNotIn('possible_refusal',core.get(self.db,'sales',1))

    def test_customer_message(self):
        raw = 'id,留言\na,别再给我打电话了\nb,退订\nc,不要打电话，加微信聊，GEO多少钱'
        p = self.apply(self.sheet(raw))
        self.assertEqual(p['staff_refusal_rows'],[2])
        self.assertTrue(p['rows'][1]['possible_refusal'])
        self.assertEqual([core.get(self.db,'sales',i)['status'] for i in (1,2,3)],
                         ['rejected','pending','pending'])

    def test_account_values(self):
        import follow, tempfile, writeback, sheets
        header = ['id','手机号','微信号','小红书号','备注']
        rows = [header]
        for value in ('wechat','weixinhao',' ＷＥＩＸＩＮ ','微信：wechat','同手机','手机号就是微信','微信同号','请先打电话','昵称🙂','青山','见备注','wx: abc123 或 def456'):
            for _ in range(2):
                i = len(rows)
                rows.append([f'a{i}',f'1390000{i:04}',value,'平台同名',''])
        count = len(rows)-1
        rows.extend([['w1','同微信','微信：ＡＢＣ１２３','', ''],
                     ['w2','见备注',' abc123（微信） ','', '']])
        def batch():
            return leads.Batch(sheets.write(rows),db=self.db)
        p = self.apply(batch())
        for row in p['rows'][:count]:
            self.assertNotIn('related_rows',row)
        self.assertEqual(p['rows'][-1]['customer_count'],2)
        core.review(self.db,'sales',list(range(1,len(rows))),'approved')
        follow.save(self.db,'sales',[dict(id=i,status='contacted',expected=0) for i in (1,count+1)])
        with tempfile.TemporaryDirectory() as d:
            def copy(name,waiting=False):
                return writeback.run(*self.args[:3],sheets.write(rows),Path(d)/name,waiting_only=waiting)
            report = copy('waiting.xlsx',True)
            self.assertEqual(report['rows']['customer_contacted'],[count+3])
            self.assertEqual(report['written'],count-1)
            rows[1][-1]=rows[-2][-1]='请勿联系'
            self.assertEqual(copy('fresh.xlsx')['written'],count-1)
            self.apply(batch())
            self.assertNotIn('refusal_lead',core.get(self.db,'sales',2))
            self.assertEqual(core.get(self.db,'sales',count+2)['refusal_lead'],count+1)
            self.assertEqual(copy('after.xlsx')['written'],count-1)

    def test_account_formats(self):
        import calls
        key = b'local synthetic'
        for role,values in [(2,('1234','小明','https://example.com','abc@123','张三-123','wx1','1abcdz',
                                'ab c123','one,two','_hello','手机号就是微信','abc123(加好友)','4001234567')),
                            (0,('小红书用户','同手机','😀😀','昵称-2026','use my name','@@@','猫咪')),
                            (1,('见备注','同微信','010-88888888转123','abc1234567'))]:
            for v in values:
                with self.subTest(value=v):
                    self.assertIsNone(calls.identity(key,role,v))
        for role,x,y in [(2,'WeChat: A_B-99','a_b-99'),(2,'微信号：12345678','12345678'),
                         (2,' ＷＸａｂｃＤ ','wxabcd'),(0,' ＲＥＤ_123 ','red_123'),(0,'123456789','１２３４５６７８９')]:
            self.assertTrue(calls.identity(key,role,x))
            self.assertEqual(calls.identity(key,role,x),calls.identity(key,role,y))

        with self.assertRaisesRegex(core.Problem,'private_column'):
            self.sheet('id,微信号\nABC123,微信：abc123')
        batch = self.sheet('id,微信号,留言\na,微信：ＡＢＣ１２３,ＡＢＣ１２３ abc123')
        self.assertNotIn('abc123',str(vars(batch)).lower())
        self.assertNotIn('ＡＢＣ１２３',str(vars(batch)))

    def test_ambiguous_demands(self):
        import calls
        for text in ('想把豆包里关于我们的错误信息删除','想把旧网站信息删掉，重新做GEO',
                     'we want to unsubscribe from our old SEO agency and switch',
                     '客户说前台电话别打，直接打他手机','说不要电话里谈，要见面聊',
                     '退订','停止推送','删除联系方式','投诉骚扰电话','我想投诉','取消订单',
                     '别烦他','叫我们死心','leave me alone','lose his number','已经拉黑我们',
                     '以后有需要自己找别老打','不接受电访','要求撤销留资','不用打电话，先给我报价',
                     'Please stop calling. What is the price for 10 boxes?', '구독 취소','번호 삭제 요청'):
            with self.subTest(text=text):
                self.assertEqual(calls.classify(text),('',True))
        for text in ('请不要再联系我','客户明确说别再打给他','请从你们的名单里删除我','Please remove me from your contact list',
                     'Do not phone me again','연락하지 마세요'):
            with self.subTest(text=text):
                self.assertTrue(calls.refusal(text))
        data = 'id,留言,备注,线索标签\na,退订,,\nb,询价,删除信息,\nc,,,退订\nd,,请别再联系了,'
        p = self.apply(self.sheet(data))
        self.assertEqual(p['new_holds'],1)
        self.assertEqual(p['staff_refusal_rows'],[5])
        self.assertEqual([row['row'] for row in p['rows'] if row.get('possible_refusal')],[1,2])

    def test_numeric_wechat(self):
        p = self.apply(self.sheet('id,微信号,手机号\na,+86 138-0000-1234,\nb,,13800001234'))
        self.assertEqual(p['rows'][0]['customer_count'],2)
        self.assertEqual(core.get(self.db,'sales',1)['related'][0]['id'],2)

    def test_refusal_preview(self):
        import intake_views,intake_desk
        self.apply(self.sheet('id,留言,手机号\na,需要报价,13810000001'))
        core.review(self.db,'sales',[1],'approved')
        s = intake_desk.Session(*self.args,lead_sheet=True)
        s.can_return = True
        raw = 'id,留言,手机号,备注\na,需要报价,13810000002,不要再打了'
        s.preview(dict(fmt='leads',offset='',mapping='',pasted='',upload=raw.encode('utf-8-sig')))
        html = intake_views.render(s,'zh','token')
        for label in ('从通过改为排除','原来已通过 1 条','有更新','第 2 行','需要报价','>#1<'):
            self.assertIn(label,html)

    def test_cumulative(self):
        import follow
        first = 'id,text,广告名称,备注,线索标签,手机号\na,想做GEO,广告,本人,一般,13810000001'
        self.apply(self.sheet(first))
        core.review(self.db,'sales',[1],'approved')
        follow.save(self.db,'sales',[dict(id=1,status='contacted',note='later',expected=0)])
        today = self.sheet(first.replace('GEO','GEO 预算两万').replace('广告,','新广告,').replace('本人','老板 要报价').replace('一般','高意向').replace('001','002'))
        p = today.run(*self.args)
        self.assertEqual(p['would_add'],0)
        self.assertEqual(p['would_update'],1)
        self.assertEqual(p['contact_changed_rows'],[2])
        self.assertEqual(set(p['rows'][0]['changes']),{'text','context','remark','tag'})
        r = today.run(*self.args,expected=p['plan_id'],confirm_batch=True)
        self.assertEqual(r['skipped_updates'],1)
        p = today.run(*self.args)
        today.run(*self.args,expected=p['plan_id'],confirm_batch=True,confirm_updates=True)
        row = core.get(self.db,'sales',1)
        self.assertTrue(row['updated_after_review'])
        self.assertEqual(row['follow']['note'],'later')
        self.assertIn('两万',row['evidence']['text'])
        self.assertEqual(today.run(*self.args)['duplicates'],1)
        p = self.sheet('id,备注\na,  ').run(*self.args)
        self.assertEqual(p['ignored_blanks'],1)
        self.assertFalse(p.get('would_update'))
        partial = self.sheet('id,手机号,微信号\na,13810000002,wxname')
        p = partial.run(*self.args)
        partial.run(*self.args,expected=p['plan_id'],confirm_batch=True,confirm_updates=True)
        p = self.sheet('id,手机号,微信号\na,13810000002,').run(*self.args)
        self.assertEqual(p['ignored_blanks'],1)
        self.assertFalse(p.get('would_update'))
        self.assertFalse(self.sheet('id,手机号\na,13810000002').run(*self.args).get('would_update'))

    def test_precision(self):
        for j,seconds in enumerate((':37','')):
            raw = f'手机号,创建时间,留言\n1381000000{j},2026-12-12 10:00'
            self.apply(self.sheet(raw+seconds+',hi'))
            other = raw+('' if seconds else ':37')
            self.assertEqual(self.apply(self.sheet(other+',hi'))['duplicates'],1)
            self.assertEqual(self.sheet(other+',hi2').run(*self.args)['would_update'],1)
        self.assertEqual(self.apply(self.sheet(raw+':39,hi'))['would_add'],1)
        with self.assertRaisesRegex(core.Problem,'ambiguous_minute'):
            self.sheet(raw+',hi').run(*self.args)

    def test_customer_guard(self):
        import writeback, tempfile, mcp
        head = 'id,手机号,备注,线索标签\n'
        data = head+'a,+86 138-1000-0001,,\nb,13810000001,,'
        self.apply(self.sheet(data))
        core.review(self.db,'sales',[1,2],'approved')
        changed = data.replace('0001,,','0001,请不要再打电话,',1)
        with tempfile.TemporaryDirectory() as d:
            def copy(s):
                return writeback.run(self.db,'sales','ads',s.encode('utf-8-sig'),Path(d)/'copy.xlsx')
            self.assertEqual(copy(changed)['written'],0)
            self.apply(self.sheet(changed))
            self.assertEqual(core.get(self.db,'sales',1)['status'],'rejected')
            self.assertEqual(copy(data)['written'],0)
            with self.assertRaisesRegex(core.Problem,'local_operator_required'):
                mcp.Server(self.db,'sales',writable=True).invoke('review',dict(id=1,status='approved',expected='rejected'))
            self.db.via='library'
            core.review(self.db,'sales',[1],'approved',expected='rejected')
            self.assertEqual(copy(data)['written'],2)
            (Path(d)/'copy.xlsx').unlink()
            p = self.apply(self.sheet(head+'a,13810000001,,拒绝联系'))
            self.assertEqual(p['approved_to_hide'],1)
            self.assertEqual(core.get(self.db,'sales',2)['refusal_source'],dict(source='ads',sheet_row=2))
            self.assertEqual(copy(data)['written'],0)

    def test_large_ads(self):
        self.assertEqual(len(leads.Batch(b'id,text\n'+b'a,hi\n'*5000).rows),5000)

    def test_links(self):
        import lifecycle, ledger
        ledger.bind(self.db,"sales","cli")
        head = 'id,小红书号,手机号,微信号,备注\n'
        batch = self.sheet(head+'a,red_01,13810000001,,\nb,red_01,,wxABC1,\nc,,13810000001,,')
        self.assertEqual(self.apply(batch)['rows'][0]['customer_count'],3)
        other = self.sheet(head+'d,other,,WXabc1,')
        args = self.db,'sales','elsewhere','synthetic'
        plan = other.run(*args)
        other.run(*args,expected=plan['plan_id'],confirm_batch=True)
        self.assertEqual(core.get(self.db,'sales',1)['customer_count'],4)
        self.apply(self.sheet(head+'a,red_01,13810000001,,请勿联系'))
        self.assertEqual(core.get(self.db,'sales',4)['refusal_lead'],1)
        p = lifecycle.purge(self.db,'sales','id',ident=1)
        lifecycle.purge(self.db,'sales','id',ident=1,expected=p['plan_id'],confirm=True)
        self.assertFalse(self.db.execute('SELECT 1 FROM ad_people WHERE lead=1').fetchone())
        self.assertIn('refusal_lead',core.get(self.db,'sales',4))
        self.assertIn('refusal_lead',core.get(self.db,'sales',3))
        self.apply(self.sheet(head+'x,无,400-123-4567,-,\ny,无,4001234567,-,\nz,0,138****0001,0,\nw,0,138****0001,0,'))
        for i in [5,6,7,8]:
            item = core.get(self.db,'sales',i)
            self.assertNotIn('related',item)
            self.assertEqual(bool(item.get('possible_customer')),i<7)

    def test_requeue_and_stale(self):
        import assessment
        self.apply(self.sheet('id,text\na,招聘\nb,hi'))
        self.assertEqual(core.get(self.db,'sales',1)['status'],'unmatched')
        assessment.save(self.db,'sales',[dict(id=1,category='seller',reason='check',expected=0)])
        day = self.sheet('id,text\na,想要报价\nb,招聘')
        def confirm(plan):
            day.run(*self.args,expected=plan['plan_id'],confirm_batch=True,confirm_updates=True)
        stale = day.run(*self.args)
        core.review(self.db,'sales',[2],'approved')
        with self.assertRaisesRegex(core.Problem,'plan_changed'):
            confirm(stale)
        p = day.run(*self.args)
        confirm(p)
        with self.assertRaisesRegex(core.Problem,'plan_changed'):
            confirm(p)
        item = core.get(self.db,'sales',1)
        self.assertEqual(item['status'],'pending')
        self.assertTrue(item['assessment']['before_update'])
        self.assertEqual(core.search(self.db,'sales',updated='yes')['items'][0]['id'],2)
        self.assertEqual(core.get(self.db,'sales',2)['status'],'approved')

    def test_linked_copy_and_minute(self):
        import follow,sheets,tempfile,writeback
        data = '手机号,创建时间,备注\n13810100001,2026-01-01 11:23:45,询价\n13810100001,2026-01-02 11:24:33,询价'
        self.apply(self.sheet(data))
        core.review(self.db,'sales',[1,2],'approved')
        with tempfile.TemporaryDirectory() as d:
            def copy(raw,waiting=False):
                path = Path(d)/'calls.xlsx'
                report = writeback.run(self.db,'sales','ads',raw.encode('utf-8-sig'),path,waiting_only=waiting)
                if path.exists():
                    result = sheets.read(path.read_bytes())[0]
                    path.unlink()
                    return result
                return report
            today = data.replace(':45,',',').replace(':33,',',')
            self.assertIn('同一客户，另见第 3 行',copy(today))
            follow.save(self.db,'sales',[dict(id=1,status='contacted',expected=0)])
            self.assertIn('线索 #1 联系过',copy(today))
            self.assertEqual(copy(today,True)['rows']['customer_contacted'],[3])
            self.assertEqual(copy(today.replace('询价','请勿联系',1))['written'],0)
            self.apply(self.sheet(today.replace('询价','请勿联系',1)))
            self.assertEqual(copy(data)['written'],0)

    def test_page_transactions(self):
        import queue_review as review
        self.apply(leads.Batch(b'id,text\na,hello\nb,hello\nc,hello'))
        args = self.db,'sales'
        filters = dict(order='arrival',limit=2,offset=0)
        def snap():
            return review.snapshot(*args,filters,core.search(*args,**filters))
        before = snap()
        core.review(*args,[1],'approved')
        core.review(*args,[1],'pending',expected='approved')
        with self.assertRaisesRegex(core.Problem,'stale_page'):
            review.change(*args,filters,before,'approved')
        self.assertEqual(core.details(*args)['counts']['pending'],3)
        core.review(*args,[1],'rejected')
        undo = review.change(*args,filters,snap(),'approved')
        self.assertEqual(core.details(*args)['counts']['approved'],2)
        review.restore(*args,undo)
        self.assertEqual([core.get(*args,i)['status'] for i in (1,2,3)],['rejected','pending','pending'])
        undo = review.change(*args,filters,snap(),'approved')
        core.review(*args,[1],'pending',expected='approved')
        with self.assertRaisesRegex(core.Problem,'stale_page'):
            review.restore(*args,undo)
        self.assertEqual(core.get(*args,2)['status'],'approved')

    def test_review_denominators(self):
        import performance
        args = self.db,'sales'
        self.apply(leads.Batch(('id,text\n'+''.join(f'u{i},GEO\n' for i in range(31))).encode()))
        def item():
            return performance.summary(*args)['items'][0]
        self.assertIsNone(item()['approval_rate'])
        self.assertTrue(item()['approval_small_sample'])
        self.assertFalse(item()['win_small_sample'])
        self.assertEqual(item()['win_rate'],0)
        core.review(*args,[1],'rejected')
        self.assertEqual(item()['approval_rate'],0)
        core.review(*args,list(range(2,31)),'approved')
        self.assertEqual(item()['approval_rate'],29/30)
        self.assertFalse(item()['approval_small_sample'])
        self.assertFalse(item()['small_sample'])

    def test_sources(self):
        import follow
        import mcp
        import performance
        self.apply(leads.Batch('id,text,广告计划\na,hi,ABC\nb,hi,ABC\nc,hi,'.encode('utf-8-sig')))
        core.review(self.db,'sales',[1,3],'approved')
        follow.save(self.db,'sales',[dict(id=1,status='won',expected=0)])
        args = self.db,'sales'
        report = performance.summary(*args)
        self.assertEqual(report['total'],3)
        self.assertEqual(report['items'][0]['campaign'],'未记录')
        row = report['items'][1]
        self.assertEqual((row['source'],row['pending'],row['approved'],row['won']),('ads',1,1,1))
        self.assertEqual((row['approval_rate'],row['win_rate'],row['small_sample']),(1,.5,True))
        self.assertIn('ABC',performance.csv_bytes(report).decode())
        self.assertEqual(performance.summary(*args,group_by='source')['items'][0]['approved'],2)
        self.assertEqual(performance.summary(*args,until='2000-01-01T00:00:00Z')['total'],0)
        self.assertEqual(mcp.Server(*args).invoke('task_info',dict(summary=True)),report)
        core.review(*args,[1],'rejected',expected='approved')
        self.assertEqual(performance.summary(*args)['items'][1]['won'],0)
        page = mcp.Server(*args).invoke('task_info',dict(summary=True,limit=1))
        self.assertEqual(page['next_offset'],1)
        with self.db:
            self.db.execute("UPDATE intake_keys SET ref='broken' WHERE lead=2")
        with self.assertRaisesRegex(core.Problem,'source_conflict'):
            performance.summary(*args)

    def test_owned(self):
        data = 'id,text\na,多少钱\nb,\nc,欢迎咨询\nd,招聘\ne,你好'.encode('utf-8-sig')
        plan = self.apply(leads.Batch(data))
        self.assertEqual((plan['would_add'],plan['unmatched']),(5,1))
        self.assertEqual(plan['rows'][3]['exclude'],['招聘'])
        self.assertGreater(plan['rows'][0]['score'],plan['rows'][1]['score'])
        self.assertGreater(plan['rows'][1]['score'],plan['rows'][2]['score'])
        self.assertEqual(core.get(self.db,'sales',2)['evidence']['text'],'')
        options = dict(edits={'topics':(['newword'],['geo'])})
        p = rescore.run(self.db,'sales',PROFILES,**options)
        rescore.run(self.db,'sales',PROFILES,p['plan_id'],**options)
        self.assertEqual(core.get(self.db,'sales',5)['status'],'pending')
        self.assertEqual(core.get(self.db,'sales',4)['status'],'unmatched')
        self.assertEqual(leads.Batch(data).run(*self.args)['duplicates'],5)
        other = leads.Batch(data,owned=False).run(self.db,'sales','other','synthetic')
        self.assertEqual(other['unmatched'],3)
        self.assertEqual(other['filtered'],{'excluded':1,'missing_text':1})


    def test_ad_headers(self):
        one = '线索创建时间,小红书号,用户昵称,地区,线索标签,电话号码,微信号,是否开口,备注,是否自动识别,标注客服,是否留资,笔记链接,广告计划\n2026-1-2 9:05,REDONLY,NICK,北京,报价,13800000000,wxONLY,否,多少钱 13800000000,否,TEAM,否,LINK,PLAN'
        two = '用户小红书昵称,用户小红书ID,线索生成时间,归属账号,来源笔记,流量类型,创意名称,创意ID,转化方式,手机号,微信号\nNICK,REDONLY,2026/01/02 09:05:00,ACCOUNT,NOTE,广告,CREATIVE,NUMBER,表单,13800000000,wxONLY'
        three = '线索 Id（必填）,创建时间,姓名,手机号,城市,广告计划\nabc,,NAME,13800000000,北京,PLAN'
        def parse(s):
            return leads.Batch(s.encode('utf-8-sig'),db=self.db)
        batch = parse(one)
        self.assertEqual(self.apply(batch)['would_add'],1)
        r = core.get(self.db,'sales',1)['evidence']
        self.assertEqual((r['campaign'],r['text']),('PLAN',''))
        self.assertIn('多少钱',r['staff_note'])
        self.assertIn(leads.MARK,r['staff_note'])
        self.assertEqual(parse(two).rows[0][1]['source_id'],r['source_id'])
        other = parse(two.replace('09:05','09:06'))
        self.assertEqual(self.apply(other)['would_add'],1)
        explicit = parse(three)
        self.assertNotIn('identity',explicit.sheet)
        self.assertEqual(self.apply(explicit)['would_add'],1)
        self.assertEqual(batch.sheet['identity'],['小红书号'])
        both = parse('线索ID,留言,备注,线索标签\nx,hello,STAFF,TAG')
        self.assertEqual(both.sheet['dropped'],[])
        self.assertEqual(both.extras[1]['remark'],'STAFF')
        self.assertEqual(both.extras[1]['tag'],'TAG')
        self.assertEqual(core.get(self.db,'sales',2)['evidence']['context'],'NOTE\nCREATIVE')
        for token in ['REDONLY','NICK','13800000000','wxONLY','ACCOUNT','TEAM','NUMBER','LINK','NAME']:
            self.assertNotIn(token,str(vars(batch))+str(vars(other))+str(list(map(tuple,self.db.execute('SELECT * FROM leads')))))
        with self.assertRaisesRegex(core.Problem,'invalid_sheet_mapping'):
            leads.columns(['id','备注'],{'text':'备注'})
        for name in ['是否开口','是否留资','是否自动识别']:
            with self.assertRaisesRegex(core.Problem,'permission_column'):
                leads.columns(['id',name],{'permission':name})
        with self.assertRaisesRegex(core.Problem,'scientific_reference'):
            parse(one.replace('REDONLY','3.41E+20'))
        with self.assertRaisesRegex(core.Problem,'no_complete_rows'):
            parse(two.replace('REDONLY','').replace('13800000000','').replace('wxONLY',''))
        with self.assertRaisesRegex(core.Problem,'reverse_permission'):
            parse(three.replace('姓名','姓名（拒绝联系）'))
        with self.assertRaisesRegex(core.Problem,'private_column'):
            leads.columns(['用户小红书ID','留言'],{'source_id':'用户小红书ID'})

    def test_note_search(self):
        import mcp
        import views
        data = '线索ID,备注,广告计划\nABC,接待 <复诊>,Winter & Spring\nXYZ,,Other'
        self.apply(leads.Batch(data.encode('utf-8-sig'),db=self.db))
        for query in ('复诊','winter'):
            html,page = views.render(self.db,'sales',dict(query=query),'token','',True)
            self.assertEqual(page['total'],1)
            table = html.split('<tbody>')[1].split('</tbody>')[0]
            self.assertIn('客服备注',table)
            self.assertIn('接待 &lt;复诊&gt;',table)
            self.assertIn('Winter &amp; Spring',table)
            self.assertNotIn('没有留言',table)
        row = mcp.Server(self.db,'sales').invoke('list_items',dict(source_id='ABC'))['items'][0]
        self.assertEqual((row['excerpt'],row['staff_note'],row['no_message']),('','接待 <复诊>',True))
        self.assertEqual(row['campaign'],'Winter & Spring')

    def test_key_snapshot(self):
        import storage
        import tempfile
        from contextlib import closing
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            backup = folder/'backup'
            backup.mkdir(mode=0o700)
            data = '创建时间,手机号\n2026-12-12 11:12,13800000000'.encode('utf-8-sig')
            with closing(core.database(storage.database_path(folder))) as db:
                core.create(db,'sales',core.task_config(PROFILES,'geo'))
                batch = leads.Batch(data,db=db)
                args = db,'sales','ads','synthetic'
                batch.run(*args,expected=batch.run(*args)['plan_id'],confirm_batch=True)
                (folder/'local.sqlite').chmod(0o600)
                storage.snapshot(folder,backup)
                (folder/'ad.key').unlink()
                with self.assertRaisesRegex(core.Problem,'missing_ad_key'):
                    leads.Batch(data,db=db)
            self.assertEqual((backup/'ad.key').stat().st_mode & 0o777,0o600)
            with closing(storage.open_existing(backup,readonly=True)) as db:
                self.assertEqual(leads.Batch(data,db=db).run(db,*self.args[1:])['duplicates'],1)

    def test_workbook(self):
        import sheets
        import io
        import zipfile
        xml = '''<worksheet><sheetData>
        <row r="1"><c r="A1" t="inlineStr"><is><t>Marketing</t></is></c></row>
        <row r="3"><c r="A3" t="s"><v>0</v></c><c r="C3" t="str"><v>text</v></c>
        <c r="D3" t="str"><v>time</v></c><c r="E3" t="str"><v>permission</v></c></row>
        <row r="4" hidden="1"><c r="A4"><v>123</v></c><c r="C4" t="s"><v>1</v></c>
        <c r="D4" s="1"><v>45292.5</v></c><c r="E4" t="b"><v>1</v></c></row>
        <row r="6"><c r="A6" t="str"><f>UNTRUSTED()</f><v>abc</v></c>
        <c r="E6" t="b"><v>0</v></c></row></sheetData></worksheet>'''
        def make(content,extra=None):
            out = io.BytesIO()
            with zipfile.ZipFile(out,'w') as z:
                z.writestr('xl/workbook.xml','<workbook xmlns:r="r"><sheets><sheet name="x" r:id="s"/><sheet name="y" r:id="t"/></sheets></workbook>')
                z.writestr('xl/_rels/workbook.xml.rels','<Relationships><Relationship Id="s" Target="/xl/worksheets/a.xml"/><Relationship Id="t" Target="worksheets/b.xml"/></Relationships>')
                z.writestr('xl/worksheets/a.xml',content)
                z.writestr('xl/worksheets/b.xml',extra or '<worksheet><sheetData/></worksheet>')
                z.writestr('xl/styles.xml','<styleSheet><cellXfs><xf/><xf numFmtId="22"/></cellXfs></styleSheet>')
                z.writestr('xl/sharedStrings.xml','<sst><si><t>id</t></si><si><r><t>多</t></r><rPh><t>NO</t></rPh><r><t>少钱</t></r></si></sst>')
            return out.getvalue()
        batch = leads.Batch(make(xml),offset='+09:00')
        csv = 'id,text,time,permission\n123,多少钱,2024-01-01 12:00:00,Y\n\nabc,,,N'
        self.assertEqual(batch.rows,leads.Batch(csv.encode('utf-8-sig'),offset='+09:00').rows)
        self.assertEqual(batch.sheet['hidden_rows'],1)
        self.assertEqual(batch.sheet['header_row'],3)
        with self.assertRaisesRegex(core.Problem,'choose_sheet'):
            leads.Batch(make(xml,xml))
        self.assertEqual(leads.Batch(make(xml,xml),sheet_name='y').rows,leads.Batch(make(xml)).rows)
        with self.assertRaisesRegex(core.Problem,'scientific_reference'):
            leads.Batch(make(xml.replace('123','1234567890123456')))
        for bad in ('<!DOCTYPE sheet>'+xml,'<!ENTITY xx "test">'+xml,xml[:25]):
            with self.assertRaises(core.Problem):
                leads.Batch(make(bad))
        with self.assertRaisesRegex(core.Problem,'xlsx'):
            leads.Batch(b'id,text\na,b',suffix='.xlsx')
        with self.assertRaisesRegex(core.Problem,'xlsx'):
            leads.Batch(b'<html>',suffix='.xlsx')
        self.assertEqual(leads.Batch(sheets.write([['id','text'],['001','abc']])).rows[0][1]['source_id'],'001')

    def test_partial_sheet(self):
        import sheets
        import tempfile
        import writeback
        rows = [['title'],[],['创建时间','手机号','许可']]
        data = [['2026-01-01 09:00',f'1380000{i:04}','是'] for i in range(120)]
        data[60][1] = ''
        data[99][0] = ''
        raw = sheets.write(rows+data)
        batch = leads.Batch(raw,db=self.db)
        plan = batch.run(*self.args)
        self.assertEqual((plan['received'],plan['would_add'],plan['skipped_count']),(120,118,2))
        self.assertEqual(plan['skipped_rows'],[
            dict(row=61,sheet_row=64,reason='missing_identity'),
            dict(row=100,sheet_row=103,reason='missing_creation_time')])
        result = batch.run(*self.args,expected=plan['plan_id'])
        self.assertEqual(result['skipped_rows'],plan['skipped_rows'])
        self.assertEqual(result['added'],118)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)/'calls.xlsx'
            report = writeback.run(self.db,'sales','ads',raw,dest,all_rows=True)
            self.assertEqual(report['rows'],dict(missing_identity=[64],missing_creation_time=[103]))
            self.assertEqual(report['written'],118)
            self.assertIn(data[-1][1],sheets.read(dest.read_bytes())[0])
        for permission in ('拒绝','撤回'):
            with self.assertRaisesRegex(core.Problem,'row_2:missing_identity') as err:
                leads.Batch(sheets.write(rows+[data[0],['time','',permission]]),db=self.db)
            self.assertEqual(err.exception.details['rows'][0]['sheet_row'],5)
        with self.assertRaisesRegex(core.Problem,'scientific_reference'):
            leads.Batch(sheets.write(rows+[data[0],['','1E+17','是']]),db=self.db)
        with self.assertRaisesRegex(core.Problem,'no_complete_rows'):
            leads.Batch(sheets.write(rows+[data[60],data[99]]),db=self.db)

    def test_sheet_positions(self):
        import sheets
        raw = sheets.write([['title'],[],['id','text'],['a','x'],[],['a','x']])
        rows = leads.Batch(raw,db=self.db).run(*self.args)['rows']
        self.assertEqual([(r['row'],r['sheet_row']) for r in rows],[(1,4),(3,6)])
        self.assertEqual(rows[-1]['first_sheet_row'],4)

    def test_limits(self):
        import io
        import zipfile
        import sheets
        def archive(entries):
            b = io.BytesIO()
            with zipfile.ZipFile(b,'w',compression=zipfile.ZIP_DEFLATED) as f:
                for k,v in entries:
                    f.writestr(k,v)
            return b.getvalue()
        for entries,code in [([('../x','')],'xlsx_unsafe'),([('/xl/workbook.xml','')],'xlsx_unsafe'),
                             ([('x.xml','<!DOCTYPE x>'.encode('utf-16'))],'xlsx_unsafe'),
                             ([(str(i),'') for i in range(257)],'xlsx_limit'),
                             ([('x','a'*(sheets.EXPANDED+1))],'xlsx_limit')]:
            with self.assertRaisesRegex(core.Problem,code):
                leads.Batch(archive(entries))
        with self.assertRaisesRegex(core.Problem,'split_sheet'):
            leads.Batch(sheets.write([['id']]+[['a']]*5001))
        for suffix,code in [('.xls','xlsx_legacy'),('.xlsm','xlsx_macro'),('.xlsx','xlsx_encrypted')]:
            with self.assertRaisesRegex(core.Problem,code):
                leads.Batch(b'\xd0\xcf\x11\xe0',suffix=suffix)

    def call_fixture(self):
        import csv, io, sheets, writeback, tempfile, outcomes
        db = self.db
        data = sheets.write([['id','phone','备注','text']]+[
            [str(n),'1380000900'+str(n),'','报价\r\n请发 '] for n in range(1,5)])
        self.apply(leads.Batch(data,db=db))
        core.review(db,'sales',[1,2,3,4],'approved')
        def output():
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp)/'calls.xlsx'
                writeback.run(db,'sales','ads',data,path)
                return list(csv.reader(io.StringIO(sheets.read(path.read_bytes())[0])))
        def read(rows,**opts):
            raw = rows if isinstance(rows,bytes) else sheets.write(rows)
            args = db,'sales','ads'
            return outcomes.Batch(*args,raw).run(*args,**opts)
        return output,read

    def test_return_conflict_refusal(self):
        import follow,calls
        output,read = self.call_fixture()
        rows = output()
        follow.save(self.db,'sales',[dict(id=i,status='interested',expected=0) for i in (1,2)])
        rows[1][-10],rows[1][-3] = '拒绝联系','客户说以后不要再打电话了'
        rows[2][-3] = '投诉骚扰'
        rows[3][-10],rows[3][0] = '不要再联系','other'
        rows[4][-10] = '拒绝联系'
        rows.append(rows[4][:])
        plan = read(rows)
        self.assertEqual(plan['issues']['unresolved_refusal'],[4,5,6])
        self.assertEqual(read(rows,expected=plan['plan_id'])['excluded'],1)
        self.assertEqual(core.get(self.db,'sales',1)['status'],'rejected')
        self.assertTrue(core.get(self.db,'sales',2)['possible_refusal'])
        self.assertEqual(core.get(self.db,'sales',2)['follow']['note'],'')
        self.assertEqual(len(output()),3)
        calls.decide(self.db,'sales',2,calls.note_version(self.db,'sales',2),'allow')
        self.assertFalse(read(rows)['rows'][0]['refusal'])
        rows = output()
        rows[1][2] = '不方便联系'
        read(rows,expected=read(rows)['plan_id'])
        self.assertTrue(core.get(self.db,'sales',2)['possible_refusal'])
        import sheets
        self.apply(leads.Batch(sheets.write([['id','备注'],['2','旧备注']]),db=self.db))
        self.assertTrue(core.get(self.db,'sales',2)['possible_refusal'])

    def test_return_columns(self):
        output,read = self.call_fixture()
        rows = output()
        rows[1][2] = '客户说别再打了'
        rows[2][1],rows[2][-10] = '13800009999','签了'
        rows[3][3],rows[3][-10] = '报价\n请发','已打电话'
        rows[4][0] = 'changed'
        for row in rows:
            row.insert(2,'extra')
            row.append('right')
        p = read(rows)
        self.assertEqual(p['changes'],3)
        self.assertEqual(p['issues']['changed_id'],[5])
        self.assertEqual(p['missing'],[])
        for row in rows:
            del row[4]
        self.assertEqual(read(rows)['changes'],3)
        self.assertEqual(read(rows,expected=read(rows)['plan_id'])['excluded'],1)
        for col in (-1,1):
            rows = output()
            rows[1][col],rows[2][col] = rows[2][col],rows[1][col]
            self.assertEqual(read(rows)['issues']['changed_id'],[2,3])
        rows = output()
        rows[1][-10] = '有意向'
        self.assertEqual(read([rows[0]]+rows[:0:-1])['changes'],1)
        import sheets,zipfile,io
        files = sheets._archive(sheets.write(rows))
        files['xl/workbook.xml'] = files['xl/workbook.xml'].replace(
            b'<sheets>',b'<sheets><sheet name="scratch" sheetId="2" r:id="rId2"/>')
        rels = 'xl/_rels/workbook.xml.rels'
        files[rels] = files[rels].replace(b'</Relationships>',
            b'<Relationship Id="rId2" Target="worksheets/sheet2.xml"/></Relationships>')
        files['xl/worksheets/sheet2.xml'] = sheets._archive(sheets.write([['other']]))['xl/worksheets/sheet1.xml']
        buf = io.BytesIO()
        with zipfile.ZipFile(buf,'w') as z:
            for key,value in files.items():
                z.writestr(key,value)
        self.assertEqual(read(buf.getvalue())['changes'],1)
        with self.assertRaisesRegex(core.Problem,'missing_marker'):
            read([r[:-1] for r in rows])
        with self.assertRaisesRegex(core.Problem,'calls_xlsx'):
            read(b'id,phone')

    def test_return_lineage(self):
        import follow
        output,read = self.call_fixture()
        a,b = output(),output()
        a[1][-10] = '已打电话'
        read(a,expected=read(a)['plan_id'])
        a[1][-10] = b[1][-10] = '已成交'
        self.assertEqual(read(b)['conflicts'],[2])
        self.assertEqual(read(a)['conflicts'],[])
        read(a,expected=read(a)['plan_id'])
        self.assertEqual(core.get(self.db,'sales',1)['follow']['status'],'won')
        a[1][-10] = '待联系'
        self.assertEqual(read(a)['changes'],1)
        a[1][-10] = '已成交'
        follow.save(self.db,'sales',[dict(id=1,status='waiting',expected=2)])
        self.assertEqual(read(a)['conflicts'],[2])

    def test_private_return_cells(self):
        output,read = self.call_fixture()
        rows = output()
        for value in '加他abc_12345微信|abc_12345 是他微信|v：abc12345|lihua88（微信）|一三八零零零零一二三四|q 12345678|12345678（QQ）|a(at)b.com|abc_12345 is his WeChat ID|abc_12345 (KakaoTalk)|abc_12345 카톡 아이디|abc_12345（위챗）|qq99881（微信号）|Q: 543210|yuki99 (Telegram)|이메일 a (at) b.co.kr|幺三八〇〇〇〇一二三四|abc_777 是她的微訊|12345678 是他的QQ号|abc12345 (LINE)'.split('|'):
            rows[1][-10],rows[2][-3] = value,value
            rows[2][-10] = '成交'
            p = read(rows)
            with self.subTest(value=value):
                self.assertNotIn(value,str(p))
                self.assertEqual(p['unknown_groups'],[])
                self.assertEqual(p['issues']['invalid_note'],[3])
                self.assertEqual(p['issues']['unknown_status'],[2])
                self.assertEqual(p['rows'][0]['after']['status'],'won')
        read(rows,expected=p['plan_id'])
        self.assertEqual(core.get(self.db,'sales',2)['follow']['note'],'')

    def test_return_fields(self):
        import outcomes
        output,read = self.call_fixture()
        rows = output()
        for value in ('2026.12.28','2026年12月28日','20261228','2026-12-28 14:37:58','2026-12-28T15:39Z'):
            self.assertEqual(outcomes._date(value),'2026-12-28')
        rows[1][-10],rows[1][-2] = '已成交','下周一'
        rows[2][-10],rows[2][-3],rows[2][-2] = '过几天再看','报价','20261228'
        rows[3][-10],rows[3][-3] = '签了','13800009001'
        rows[4][-10] = '过几天再看'
        p = read(rows)
        self.assertEqual(p['unknown_groups'],[dict(group=1,value='过几天再看',rows=[3,5])])
        self.assertEqual(p['issues']['invalid_date'],[2])
        self.assertEqual(p['issues']['invalid_note'],[4])
        read(rows,expected=p['plan_id'],choices={1:'interested'})
        self.assertEqual([core.get(self.db,'sales',i)['follow']['status'] for i in range(1,5)],
                         ['won','interested','won','interested'])
        self.assertEqual(core.get(self.db,'sales',2)['follow']['next_contact'],'2026-12-28')
        self.assertEqual(core.get(self.db,'sales',2)['follow']['note'],'报价')
        rows[2][-10] = '13800009001'
        self.assertNotIn('13800009001',str(read(rows)))
        self.assertEqual(read(rows)['unknown_groups'][0]['rows'],[5])

    def test_return_combinations(self):
        import outcomes
        from itertools import product
        # Exercise the same kernels in different time, subject and tone frames.
        cases = [
            (['','今天','昨天客户','刚刚对方','他已经','客户一直'],
             ['','啊','啦！','。'], ['还没','准备','要是','听说','下周','等他'], '吗',
             dict(won=['签了','付完款了','定金已收'], contacted=['沟通过','加了好友','接通了'],
                  waiting=['没人接电话','占线','关机了'], interested=['有意向','要报价'],
                  invalid_lead=['是空号','停机了'])),
            (['','Yesterday ','The customer just ','She already '],['','!',' today.'],
             ['not ','will ','if ','someone said ','has not yet '], '?',
             dict(won=['paid','signed'],contacted=['called','got in touch'],
                  waiting=['no answer','line busy'],interested=['interested','requested a quote'],
                  invalid_lead=['wrong number','number does not exist'])),
            (['','어제 ','오늘 고객님이 ','방금 '],['','!','요.'],
             ['안 ','못 ','아직 안 ','다음 주 ','다른 사람이 '], '나요',
             dict(won=['결제했어','계약 완료'],contacted=['전화했어','통화 완료'],
                  waiting=['부재중','통화 중'],interested=['관심 있음','견적 요청'],
                  invalid_lead=['결번','본인 아님'])),
        ]
        for prefixes,endings,negatives,question,groups in cases:
            for expected,cores in groups.items():
                for prefix,base,end in product(prefixes,cores,endings):
                    phrase = prefix+base+end
                    self.assertEqual(outcomes.classify(phrase),expected,phrase)
                    self.assertNotIn(outcomes.classify(phrase+question),core.FOLLOW,phrase)
                    for neg in negatives:
                        denied = prefix+neg+base+end
                        self.assertNotIn(outcomes.classify(denied),core.FOLLOW,denied)
        for text,expected in [('号码不存在','invalid_lead'),('电话停机了','invalid_lead'),
                              ('号码是空号','invalid_lead'),('这是个空号','invalid_lead'),
                              ('一直不在服务区','waiting'),('电话没接通','waiting'),
                              ('客户刚打款了','won'),('已经签了','won'),('已付定金','won'),
                              ('the number does not exist','invalid_lead'),('계약했어요','won'),
                              ('Could not reach','waiting'),('电话号码不存在','invalid_lead'),
                              ('暂时没有人接听','waiting'),('已加上了微信','contacted'),
                              ('客户已付清尾款','won'),('昨天收到了货款','won')]:
            self.assertEqual(outcomes.classify(text),expected,text)
        for text in ('签','付','定金','接','明天签了','准备付款','还没签呢','能签吗','下周已经签了',
                     '客户说别人签了','等签了','给客户打款了','他给别人付了','不打算付','没兴趣','差点成交了','还没加上呢',
                     'not signed','not yet paid','will be contacted','has he signed','paid yet',
                     'have they paid','is the customer interested','收到了','收过','交过','款项','今天收到了',
                     '관심 없어요','못 했어요','계약 예정','입금 안 했음','계약 완료인가요'):
            self.assertNotIn(outcomes.classify(text),core.FOLLOW,text)

    def test_return_words(self):
        import outcomes
        for expected,values in {
                'contacted':'已添加微信|电话打完了|Spoke with client|통화함',
                'waiting':'没打通|无人应答|No response|미응답',
                'won':'签约成功|款已付|Paid|계약 성사',
                'invalid_lead':'号码不存在|不是本人|Bad number|잘못된 번호',
                'interested':'意向强|想要报价|Very interested|관심 보임',
                'unknown':'没签|还没加上|能签吗|not signed|没兴趣|成交？|계약 안 함|Not interested',
                'stop':'请不要再加我','possible':'不方便联系|Take me off'}.items():
            for value in values.split('|'):
                self.assertEqual(outcomes.classify(value),expected,value)

    def test_return_safety(self):
        import csv, io, tempfile, sheets, writeback, outcomes, calls, follow
        db = self.db
        raw = sheets.write([['id','phone','wechat','备注'],['a','13800009991','springbirds',''],
                            ['b','13800009992','otherbirds','']])
        self.apply(leads.Batch(raw,db=db))
        core.review(db,'sales',[1,2],'approved')
        with tempfile.TemporaryDirectory() as tmp:
            def copy(data,name,**options):
                path = Path(tmp)/name
                report = writeback.run(db,'sales','ads',data,path,**options)
                return report,list(csv.reader(io.StringIO(sheets.read(path.read_bytes())[0]))) if path.exists() else []
            newer = sheets.write([['id','wechat','备注'],['a','springbirds','投诉骚扰'],['b','otherbirds','']])
            _,rows = copy(newer,'latest.xlsx',include_possible=True)
            old = calls.note_version(db,'sales',1)
            rows[1][-10] = '签了'
            rows[2][-3] = 'springbirds'
            def update():
                sheet = outcomes.Batch(db,'sales','ads',sheets.write(rows))
                p = sheet.run(db,'sales','ads')
                self.assertNotIn('springbirds',str(vars(sheet))+str(p))
                sheet.run(db,'sales','ads',expected=p['plan_id'])
                return p
            p = update()
            self.assertEqual(p['issues']['invalid_note'],[3])
            with self.assertRaisesRegex(core.Problem,'stale_page'):
                calls.decide(db,'sales',1,old,'allow')
            self.assertEqual(copy(raw,'after.xlsx')[0]['rows']['possible_refusal'],[2])
            calls.decide(db,'sales',1,calls.note_version(db,'sales',1),'allow')
            self.assertEqual(copy(newer,'ok.xlsx')[0]['written'],2)
            _,rows = copy(raw,'second.xlsx',lang='ko')
            rows[2][-10] = 'not a status'
            rows[2][-3] = '不要再联系'
            p = update()
            self.assertEqual(p['issues']['unknown_status'],[3])
            self.assertEqual(core.get(db,'sales',2)['status'],'rejected')
            core.review(db,'sales',[2],'approved',expected='rejected')
            self.assertNotIn('possible_refusal',core.get(db,'sales',2))
            self.assertEqual(update()['changes'],0)
            rows[1][-10] = '拒绝联系'
            rows[1][-3] = '13800009991'
            rows[1][-2] = '2026-02-30'
            p = update()
            self.assertEqual(p['issues']['invalid_note'],[2])
            self.assertEqual(core.get(db,'sales',1)['status'],'rejected')
            self.assertNotIn('13800009991',str(p))

    def test_return_sheet(self):
        import csv, io, tempfile, sheets, writeback, follow, calls
        import outcomes
        db = self.db
        original = sheets.write([['id','phone','name']]+[[str(i),'1380000000'+str(i),'PrivateName']
                                                         for i in (1,2,3,4,5,6,7)])
        self.apply(leads.Batch(original,db=db))
        core.review(db,'sales',list(range(1,7)),'approved')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'out.xlsx'
            writeback.run(db,'sales','ads',original,path,all_rows=True)
            raw = path.read_bytes()
        self.assertIn(b'dataValidation',sheets._archive(raw)['xl/worksheets/sheet1.xml'])
        with self.assertRaisesRegex(core.Problem,'return_sheet'):
            leads.Batch(raw,db=db)
        rows = list(csv.reader(io.StringIO(sheets.read(raw)[0])))
        def plan(data=rows,source='ads',**options):
            return outcomes.Batch(db,'sales',source,sheets.write(data)).run(db,'sales',source,**options)
        self.assertEqual(plan()['changes'],0)
        for i,value in enumerate(('签了','已打电话','加微信了','空号','没接通','不确定','成交'),1):
            rows[i][5] = value
        rows[1][-3:-1] = ['报价','2026-12-31']
        rows[2][-3] = '不要再联系'
        rows[3][-3] = '投诉骚扰'
        rows[5][-3] = '13800000005'
        p = plan()
        self.assertEqual(p['changes'],4)
        self.assertEqual(p['issues']['invalid_note'],[6])
        self.assertEqual(p['issues']['unknown_status'],[7])
        self.assertEqual(p['issues']['not_approved'],[8])
        self.assertNotIn('1380000',core.dumps(p))
        self.assertNotIn('PrivateName',core.dumps(p))
        self.assertEqual(plan(rows[:-1])['missing'],[8])
        self.assertEqual(plan(rows[:1])['missing'],list(range(2,9)))
        self.assertEqual(plan(rows[:1],source='other')['issues']['wrong_source'],[1])
        self.assertEqual(plan(rows+[rows[1]])['issues']['duplicate'],[2,9])
        self.assertIn('wrong_source',plan(source='other')['issues'])
        rows[1][0] = 'wrong'
        self.assertIn('changed_id',plan()['issues'])
        rows[1][0] = '1'
        follow.save(db,'sales',[dict(id=1,status='contacted',expected=0)])
        with self.assertRaisesRegex(core.Problem,'plan_changed'):
            plan(expected=p['plan_id'])
        p = plan()
        self.assertEqual(p['conflicts'],[2])
        plan(expected=p['plan_id'],accept=[2])
        self.assertEqual(core.get(db,'sales',1)['follow']['status'],'won')
        self.assertEqual(core.get(db,'sales',1)['follow']['next_contact'],'2026-12-31')
        self.assertEqual(core.get(db,'sales',2)['status'],'rejected')
        self.assertTrue(core.get(db,'sales',3)['possible_refusal'])
        calls.decide(db,'sales',3,calls.note_version(db,'sales',3),'allow')
        self.assertFalse(core.get(db,'sales',3).get('possible_refusal'))
        self.assertEqual(plan()['changes'],0)
        db.via='mcp'
        with self.assertRaisesRegex(core.Problem,'local_operator_required'):
            plan()

    def test_writeback(self):
        import assessment
        import follow
        import sheets
        import tempfile
        import writeback
        rows = [['id','phone','Name','text','consent'],['001','01000000000','=cmd','多少钱','Y'],
                ['002','+10000000002','+x','','Y'],['003','10000000003','-x','Hi','Y'],
                ['004','10000000004','@x','Hi','Y'],['005','10000000005','x','Hi','N']]
        self.apply(leads.Batch(sheets.write(rows),db=self.db))
        assessment.save(self.db,'sales',[dict(id=1,category='customer',reason='quote',expected=0)])
        core.review(self.db,'sales',[1],'approved')
        follow.save(self.db,'sales',[dict(id=1,expected=0,status='won')])
        core.review(self.db,'sales',[3],'rejected')
        self.apply(leads.Batch(b'id,consent\n004,withdrawn',db=self.db))
        def copy(path,raw=rows,source='ads',**kw):
            return writeback.run(self.db,'sales',source,sheets.write(raw),path,**kw)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'copy.xlsx'
            report = copy(path)
            self.assertEqual(report['written'],1)
            self.assertEqual(report['rows']['withheld'],[5,6])
            self.assertEqual(report['rows']['rejected'],[4])
            self.assertEqual(path.stat().st_mode & 0o777,0o600)
            contents = sheets.read(path.read_bytes())[0]
            self.assertIn('001,01000000000,=cmd',contents)
            self.assertIn('成交',contents)
            self.assertIn('客户',contents)
            with self.assertRaisesRegex(core.Problem,'export_exists'):
                copy(path)
            path.unlink()
            self.assertEqual(copy(path,source='bad')['rows']['wrong_source'],[2,3,4,5,6])
            self.assertFalse(path.exists())
            self.assertEqual(copy(path,all_rows=True)['written'],2)
            contents = sheets.read(path.read_bytes())[0]
            self.assertIn('+10000000002',contents)
            self.assertNotIn('10000000003',contents)
            path.unlink()
            modified = [rows[0],rows[1],rows[1],['002','20000000000',*rows[2][2:]],['999','','','','Y']]
            report = copy(path,modified,all_rows=True)
            self.assertEqual(report['rows']['duplicate'],[2,3])
            self.assertEqual(report['rows']['contact_changed'],[4])
            self.assertEqual(report['rows']['unmatched'],[5])
            self.assertIn('20000000000',sheets.read(path.read_bytes())[0])

    def test_copy_language(self):
        import sheets
        import tempfile
        import writeback
        data = sheets.write([['id','RUNE 审核状态','RUNE 审核状态 (2)'],['x','first','second']])
        self.apply(leads.Batch(data,db=self.db))
        core.review(self.db,'sales',[1],'approved')
        with tempfile.TemporaryDirectory() as tmp:
            for lang,words in [('zh',['RUNE 审核状态 (3)','通过','待联系','没有留言']),
                               ('ko',['승인','연락 전','메시지 없음']),('en',['Approved','To contact','No message'])]:
                path = Path(tmp)/(lang+'.xlsx')
                writeback.run(self.db,'sales','ads',data,path,**({} if lang=='zh' else dict(lang=lang)))
                raw = sheets.read(path.read_bytes())[0]
                self.assertTrue(raw.startswith('id,RUNE 审核状态,RUNE 审核状态 (2),'))
                for word in words:
                    self.assertIn(word,raw)
                for code in ('own_ad','no_message','approved','waiting'):
                    self.assertNotIn(code,raw)

    def test_waiting_copy(self):
        import follow
        import sheets
        import tempfile
        import writeback
        data = b'id,text\na,x\nb,y\nc,z'
        self.apply(leads.Batch(data,db=self.db))
        core.review(self.db,'sales',[1,2],'approved')
        follow.save(self.db,'sales',[dict(id=1,expected=0,status='contacted')])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'waiting.xlsx'
            report = writeback.run(self.db,'sales','ads',data,path,waiting_only=True)
            self.assertEqual(report['written'],1)
            self.assertEqual(report['rows'],dict(not_waiting=[2],not_approved=[4]))
            self.assertIn('b,y,',sheets.read(path.read_bytes())[0])

    def test_contact_roles(self):
        import sheets
        import tempfile
        import writeback
        header = ['id','电话','手机号','电话跟进状态']
        rows = [header,['a','13800000000','13800000001','未拨'],['b','13800000002','','未拨']]
        self.apply(leads.Batch(sheets.write(rows),db=self.db))
        core.review(self.db,'sales',[1,2],'approved')
        rows[1][1],rows[1][2] = rows[1][2],rows[1][1]
        rows[2][3] = '已拨'
        with tempfile.TemporaryDirectory() as tmp:
            report = writeback.run(self.db,'sales','ads',sheets.write(rows),Path(tmp)/'roles.xlsx')
            self.assertEqual(report['rows'],dict(contact_changed=[2],changed=[3]))

    def test_daily_copy(self):
        import sheets
        import tempfile
        import writeback
        header = ['id','小红书号','电话','微信号','线索标签','备注']
        rows = [header]+[[k,'RED','13800000000','WX','tag','note'] for k in 'abcdef']
        self.apply(leads.Batch(sheets.write(rows),db=self.db))
        core.review(self.db,'sales',list(range(1,7)),'approved')
        today = [r[:] for r in rows[:5]]
        for n,column in enumerate((4,2,3,1),1):
            today[n][column] = 'new'+str(n)
        today[1][5] = 'updated'
        self.apply(leads.Batch(sheets.write(today),db=self.db))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp)/'today.xlsx'
            report = writeback.run(self.db,'sales','ads',sheets.write(today),out)
            self.assertEqual(report['written'],4)
            self.assertEqual(report['counts'],dict(changed=1,contact_changed=3))
            self.assertEqual(report['rows'],dict(changed=[2],contact_changed=[3,4,5]))
            self.assertEqual(report['missing_approved'],['e','f'])
            self.assertEqual(report['missing_count'],2)
            raw = sheets.read(out.read_bytes())[0]
            self.assertEqual(raw.count('联系方式与导入时不同，请核对'),3)
            self.assertIn('new1,updated',raw)
            self.assertIn('new2',raw)

    def test_missing_approvals(self):
        import tempfile
        import writeback
        self.apply(leads.Batch(b'id,text\na,x\nb,y\nc,z',db=self.db))
        core.review(self.db,'sales',[1,2],'approved')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'calls.xlsx'
            report = writeback.run(self.db,'sales','ads',b'id,text\nc,z',path)
            self.assertFalse(path.exists())
            self.assertEqual(report['missing_approved'],['a','b'])
            self.assertIn('更长时间范围',report['notice'])

    def test_legacy_copy(self):
        import tempfile
        import writeback
        import sheets
        raw = b'id,text\na,hello'
        self.apply(leads.Batch(raw,owned=False))
        core.review(self.db,'sales',[1],'approved',expected='unmatched')
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'calls.xlsx'
            report = writeback.run(self.db,'sales','ads',raw,path)
            self.assertEqual(report['written'],1)
            self.assertIn('旧版导入，无法比对',sheets.read(path.read_bytes())[0])

    def test_adopt(self):
        data = b'id,text\na,hello\nb,hello'
        self.apply(leads.Batch(data,owned=False))
        core.review(self.db,'sales',[2],'rejected',expected='unmatched')
        plan = leads.adopt(self.db,'sales','ads')
        self.assertEqual(plan['to_pending'],1)
        self.assertEqual(core.get(self.db,'sales',1)['status'],'unmatched')
        with self.assertRaisesRegex(core.Problem,'stale_plan'):
            leads.adopt(self.db,'sales','ads','0'*64)
        leads.adopt(self.db,'sales','ads',plan['plan_id'])
        self.assertTrue(core.get(self.db,'sales',1)['evidence']['own_ad'])
        self.assertEqual(core.get(self.db,'sales',2)['status'],'rejected')
        self.assertEqual(self.apply(leads.Batch(data,db=self.db))['duplicates'],2)
        self.assertIn('_seal',core.decode(self.db.execute('SELECT evidence FROM leads WHERE id=1').fetchone()[0]))
        self.assertEqual(leads.adopt(self.db,'sales','ads')['to_pending'],0)
        with self.assertRaisesRegex(core.Problem,'ad_source'):
            leads.adopt(self.db,'sales','other')

    def test_uncertain_calls(self):
        import subprocess, tempfile, json, sheets
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            def cli(*args,data=b'',fail=False):
                cmd = [sys.executable,'-ISB',str(ROOT/'run.py'),'--state',str(base/'store'),*args]
                p = subprocess.run(cmd,input=data,capture_output=True,timeout=12)
                if fail:
                    self.assertNotEqual(p.returncode,0)
                    return
                self.assertEqual(p.returncode,0,p.stderr[:180])
                return json.loads(p.stdout)
            def sheet(note):
                return sheets.write([['id','phone','微信号','备注'],['A','13844440001','abc123',note],
                                     ['B','13844440002','abc123','']])
            cli('create','sales','geo')
            args = ['intake','sales','-','--source','ads','--basis','synthetic','--lead-sheet']
            raw = sheet('ok')
            p = cli(*args,data=raw)
            cli(*args,'--apply',p['plan_id'],'--confirm-batch',data=raw)
            cli('review','sales','approved','1','2')
            path = base/'next.xlsx'
            def copy(data,*opts):
                if path.exists():
                    path.unlink()
                return cli('writeback','sales','-','--source','ads','--output',str(path),*opts,data=data)
            warned = sheet('投诉骚扰，勿再致电')
            r = copy(warned)
            self.assertEqual(r['written'],1)
            self.assertEqual(r['rows']['possible_refusal'],[2])
            self.assertIn('没有写电话',r['notice'])
            text = sheets.read(path.read_bytes())[0]
            self.assertIn('线索 #1',text)
            self.assertNotIn('13844440001',text)
            self.assertEqual(copy(raw,'--all')['written'],1)
            self.assertEqual(copy(warned,'--include-possible-refusals')['written'],2)
            self.assertIn('先看原文',sheets.read(path.read_bytes())[0])
            self.assertEqual(cli('list','sales','--possible-refusal')['total'],1)
            version = cli('show','sales','1')['note_version']
            decision = ['note-decision','sales','1','allow','--expected',version]
            cli(*decision)
            cli(*decision,fail=True)
            self.assertEqual(copy(warned)['written'],2)
            self.assertEqual(copy(sheet('do not call again per customer'))['written'],1)
            self.assertEqual(copy(sheet('请勿联系'),'--include-possible-refusals')['written'],0)
            cli('note-decision','sales','1','stop','--expected',cli('show','sales','1')['note_version'])
            self.assertEqual(copy(raw,'--include-possible-refusals')['written'],0)

    def test_two_days(self):
        import json
        import sqlite3
        import subprocess
        import tempfile
        import sheets
        from contextlib import closing
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            state = base/'store'
            cmd = [sys.executable,'-I','-S','-B',str(ROOT/'run.py'),'--state',str(state)]
            captured = []
            def call(*args,data=b'',rpc=False):
                p = subprocess.run(cmd+list(args),input=data,capture_output=True,timeout=12)
                captured.extend([p.stdout,p.stderr])
                self.assertEqual(p.returncode,0,p.stderr[:180])
                return [json.loads(s) for s in p.stdout.splitlines()] if rpc else json.loads(p.stdout)
            call('create','sales','geo')
            markers = ['UNIQUE_PERSON_6','13800006666','WX_PRIVATE_6','REDONLY_6']
            rows = [['线索创建时间','姓名','手机号码','微信号','小红书号','广告计划','备注']]
            with closing(sqlite3.connect(state/'local.sqlite')) as peer:
                peer.execute('PRAGMA journal_mode=WAL').fetchone()
                peer.execute('SELECT count(*) FROM tasks').fetchone()
                for day in (1,2):
                    rows.append([f'2026-01-0{day} 13:25',*markers,'Plan',' '.join(markers) if day==1 else ''])
                    raw = sheets.write(rows)
                    args = ['intake','sales','-','--source','ads','--basis','synthetic','--lead-sheet']
                    plan = call(*args,data=raw)
                    self.assertEqual((plan['would_add'],plan['duplicates']),(1,day-1))
                    call(*args,'--apply',plan['plan_id'],'--confirm-batch',data=raw)
                    frames = [dict(method='initialize',id=1,params=dict(protocolVersion='2025-11-25',
                              capabilities={},clientInfo=dict(name='local',version='1'))),
                              dict(method='notifications/initialized'),dict(method='tools/list',id=2)]
                    for name,arguments in [('task_info',dict(summary=True)),('list_items',{}),('item',dict(id=day)),
                                           ('assess',dict(items=[dict(id=day,category='uncertain',reason='check',expected=0)]))]:
                        frames.append(dict(method='tools/call',id=len(frames),params=dict(name=name,arguments=arguments)))
                    wire = ''.join(json.dumps(dict(f,jsonrpc='2.0'))+'\n' for f in frames).encode()
                    responses = call('mcp','sales','--allow-assess',data=wire,rpc=True)
                    self.assertNotIn('writeback',[t['name'] for t in responses[1]['result']['tools']])
                    self.assertFalse(any(r['result']['isError'] for r in responses[2:]))
                    self.assertNotIn('_seal',str(responses))
                    stats = call('summary','sales')
                    self.assertEqual(stats,json.loads(responses[2]['result']['content'][0]['text']))
                    self.assertEqual(stats['items'][0]['own_ad'],day)
                    self.assertNotIn('delete_task',[t['name'] for t in responses[1]['result']['tools']])
                    output = state/f'summary{day}.csv'
                    call('summary','sales','--format','csv','--output',str(output))
                    self.assertIn('Plan',output.read_text())
                    self.assertEqual(output.stat().st_mode & 0o777,0o600)
                    call('review','sales','approved',str(day))
                    out = base/f'calls{day}.xlsx'
                    report = call('writeback','sales','-','--source','ads','--output',str(out),data=raw)
                    self.assertEqual(report['written'],day)
                    contents = sheets.read(out.read_bytes())[0]
                    self.assertEqual(contents.count('不确定'),day)
                    self.assertIn(markers[1],contents)
                extra = base/'ko.xlsx'
                result = call('writeback','sales','-','--source','ads','--output',str(extra),
                              '--lang','ko','--waiting-only',data=raw)
                self.assertEqual(result['written'],2)
                self.assertIn('연락 전',sheets.read(extra.read_bytes())[0])
                for token, in peer.execute('SELECT token FROM ad_people'):
                    self.assertFalse(any(token.encode() in data for data in captured))
                call('follow','sales','contacted','1','--expected','0','--note','later')
                today = [row[:] for row in rows]
                today[1][5] = 'Winter'
                today[1][2] = '13800006667'
                today.append(['2026-01-03 12:00','Customer','13800006668','WXTHIRD','REDTHIRD','Plan','不要再打了'])
                raw = sheets.write(today)
                plan = call(*args,data=raw)
                self.assertEqual(plan['contact_changed_rows'],[2])
                self.assertEqual(plan['staff_refusal_rows'],[4])
                call(*args,'--apply',plan['plan_id'],'--confirm-batch','--confirm-updates',data=raw)
                frames = frames[:2]
                for name,arguments in [('item',dict(id=1)),('list_items',dict(status='rejected')),
                                       ('review',dict(id=3,status='approved',expected='rejected'))]:
                    frames.append(dict(method='tools/call',id=len(frames)+1,params=dict(name=name,arguments=arguments)))
                wire = ''.join(json.dumps(dict(f,jsonrpc='2.0'))+'\n' for f in frames).encode()
                responses = call('mcp','sales','--allow-review',data=wire,rpc=True)
                item = json.loads(responses[1]['result']['content'][0]['text'])
                self.assertEqual(item['related'][0]['id'],2)
                self.assertTrue(item['assessment']['before_update'])
                self.assertTrue(responses[-1]['result']['isError'])
                path = base/'today.xlsx'
                report = call('writeback','sales','-','--source','ads','--output',str(path),data=raw)
                self.assertEqual(report['written'],2)
                self.assertNotIn('contact_changed',report['rows'])
                self.assertNotIn('13800006668',sheets.read(path.read_bytes())[0])
                markers.extend(['13800006667','13800006668','WXTHIRD','REDTHIRD'])
                for table in ('ad_people','ad_stops','ad_notes'):
                    for token, in peer.execute('SELECT token FROM '+table):
                        if token:
                            self.assertFalse(any(token.encode() in data for data in captured))
                call('audit','sales')
                call('intake-log','sales')
                call('export','sales')
                backup = base/'backup'
                backup.mkdir(mode=0o700)
                call('snapshot',str(backup))
                self.assertTrue((state/'local.sqlite-wal').exists())
                for folder in [state,backup]:
                    captured += [path.read_bytes() for path in folder.rglob('*') if path.is_file()]
                for token in markers:
                    self.assertFalse(any(token.encode() in data for data in captured),token)

if __name__ == '__main__':
    unittest.main()
