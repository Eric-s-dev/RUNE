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

    def test_owned(self):
        data = 'id,text\na,多少钱\nb,\nc,欢迎咨询\nd,招聘\ne,你好'.encode('utf-8-sig')
        plan = self.apply(leads.Batch(data))
        self.assertEqual((plan['would_add'],plan['unmatched']),(5,1))
        self.assertEqual(plan['rows'][3]['exclude'],['招聘'])
        self.assertGreater(plan['rows'][0]['score'],plan['rows'][1]['score'])
        self.assertGreater(plan['rows'][1]['score'],plan['rows'][2]['score'])
        self.assertEqual(core.get(self.db,'sales',2)['evidence']['text'],'')
        options = dict(edits={'topics':(['newword'],[])})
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
        self.assertEqual(self.apply(parse(three))['would_add'],1)
        self.assertEqual(core.get(self.db,'sales',2)['evidence']['context'],'NOTE\nCREATIVE')
        for token in ['REDONLY','NICK','13800000000','wxONLY','ACCOUNT','TEAM','NUMBER','LINK','NAME']:
            self.assertNotIn(token,str(vars(batch))+str(vars(other))+str(list(map(tuple,self.db.execute('SELECT * FROM leads')))))
        with self.assertRaisesRegex(core.Problem,'row_1:missing_identity'):
            parse(two.replace('REDONLY','').replace('13800000000','').replace('wxONLY',''))
        with self.assertRaisesRegex(core.Problem,'reverse_permission'):
            parse(three.replace('姓名','姓名（拒绝联系）'))
        with self.assertRaisesRegex(core.Problem,'private_column'):
            leads.columns(['用户小红书ID','留言'],{'source_id':'用户小红书ID'})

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

if __name__ == '__main__':
    unittest.main()
