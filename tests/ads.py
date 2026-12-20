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


if __name__ == '__main__':
    unittest.main()
