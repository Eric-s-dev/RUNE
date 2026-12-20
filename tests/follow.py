"""Synthetic post-approval workflow. No user storage or external services."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
import core
import ledger
import follow
import exports

PROFILES = core.decode((ROOT/'profiles.json').read_text(encoding='utf-8'))


def lead(ref, text='GEO quote'):
    return dict(platform='fixture',source_id=ref,text=text)


def change(i=3, status='contacted', expected=0, note=''):
    return dict(id=i,status=status,expected=expected,note=note)


class Follow(unittest.TestCase):
    def setUp(self):
        self.db = db = core.database(':memory:')
        self.addCleanup(db.close)
        core.create(db,'t',core.task_config(PROFILES,'geo'))
        core.ingest(db,'t',[lead('A00'+str(i)) for i in range(5)],'json','synthetic')
        core.review(db,'t',[3,4],'approved')


    def test_separate_review(self):
        db = self.db
        with self.assertRaises(core.Problem):
            core.review(db,'t',[3],'contacted')
        before = core.get(db,'t',3)
        self.assertEqual(before.pop('follow')['status'],'waiting')
        self.assertEqual(core.details(db,'t')['follow_counts']['waiting'],2)
        self.assertFalse(ledger.exists(db,'followups'))
        for note in ('test@example.invalid','010-1234-5678','<b>','x'*241):
            with self.assertRaises(core.Problem):
                follow.save(db,'t',[change(note=note)])
        self.assertFalse(ledger.exists(db,'followups'))
        follow.save(db,'t',[change(note='call again')])
        self.assertNotIn('call again',core.dumps(ledger.events(db,'t')))
        after = core.get(db,'t',3)
        self.assertEqual(after.pop('follow')['version'],1)
        self.assertEqual(before,after)
        self.assertEqual(core.search(db,'t',follow='contacted')['total'],1)
        self.assertEqual(core.search(db,'t',follow='waiting')['total'],1)
        self.assertEqual(core.details(db,'t')['follow_counts']['contacted'],1)
        core.review(db,'t',[3],'pending',expected='approved')
        self.assertIsNone(core.get(db,'t',3).get('follow'))
        with self.assertRaises(core.Problem):
            follow.save(db,'t',[change(expected=1)])
        core.review(db,'t',[3],'approved')
        self.assertEqual(core.get(db,'t',3)['follow']['note'],'call again')

    def test_lookup(self):
        import mcp, views
        db = self.db
        core.ingest(db,'t',[lead('XS001'),lead('xs001','unrelated'),lead('XS0012'),
                            lead('xs002','GEO XS001'),lead('XS003','unrelated XS001')],'json','synthetic')
        core.review(db,'t',[6],'rejected')
        s = mcp.Server(db,'t')
        page = s.invoke('list_items',dict(source_id=" \t'Xs001\t "))
        self.assertEqual({i['source_id']:i['status'] for i in page['items']},
                         {'XS001':'rejected','xs001':'unmatched'})
        self.assertEqual(s.invoke('list_items',dict(query='XS001'))['total'],1)
        self.assertEqual(s.invoke('list_items',dict(source_id='XS00'))['total'],0)
        html,page = views.render(db,'t',dict(query='XS001',status='pending'),'x','',True)
        self.assertEqual(page['total'],3)
        self.assertIn('xs001',html)

    def test_mcp(self):
        import mcp
        self.assertNotIn('follow',mcp.Server(self.db,'t',writable=True).tools)
        s = mcp.Server(self.db,'t',allow_follow=True,allow_export=True)
        s.invoke('follow',dict(items=[change(note='private outcome')]))
        self.assertEqual(s.invoke('task_info',{})['follow_counts']['contacted'],1)
        for tool in ('list_items','export_approved'):
            page = s.invoke(tool,dict(follow='contacted'))
            self.assertEqual(page['total'],1)
            self.assertNotIn('private outcome',str(page))
        item = s.invoke('item',dict(id=3))
        self.assertEqual(item['follow']['version'],1)
        self.assertNotIn('private outcome',str(item))

    def test_conflicts(self):
        db = self.db
        for bad in (change(4,expected=1),change(expected=1),change(1),change(expected=True)):
            before = ledger.events(db,'t')
            with self.assertRaises(core.Problem):
                follow.save(db,'t',[change(),bad])
            self.assertEqual(ledger.events(db,'t'),before)
            self.assertFalse(ledger.exists(db,'followups'))
        follow.save(db,'t',[change(),change(4)])
        follow.save(db,'t',[change(status='waiting',expected=1)])
        with self.assertRaisesRegex(core.Problem,'stale_follow'):
            follow.save(db,'t',[change(4,'won',1),change()])
        self.assertEqual(core.get(db,'t',4)['follow']['status'],'contacted')

class Commands(unittest.TestCase):
    def setUp(self):
        import tempfile
        tmp = tempfile.TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.cli = [sys.executable,'-ISB',str(ROOT/'run.py'),'--state',tmp.name]
        self.call('create','t','geo')
        self.sheet(0,5)
        self.call('review','t','approved','3','4')

    def call(self,*args,data='',error=False):
        import subprocess
        p = subprocess.run(self.cli+list(args),input=data,text=True,capture_output=True)
        self.assertEqual(p.returncode,2 if error else 0,p.stderr)
        return core.decode(p.stderr if error else p.stdout)

    def sheet(self,start,end):
        data = 'lead_id,text,permission\n'+''.join(
            f'A00{i},GEO quote,allowed\n' for i in range(start,end))
        args = ('intake','t','-','--source','ad','--basis','synthetic','--lead-sheet')
        plan = self.call(*args,data=data)
        self.call(*args,'--apply',plan['plan_id'],data=data)

    def test_cli(self):
        self.assertEqual(self.call('list','t','--query','A003')['total'],0)
        self.assertEqual(self.call('list','t','--source-id',"'a003 ")['items'][0]['id'],4)
        self.call('follow','t','contacted','3','4','--expected','0')
        self.call('follow','t','won','3','--expected','0',error=True)
        self.assertEqual(self.call('info','t')['follow_counts']['contacted'],2)
        page = self.call('list','t','--follow','contacted')
        self.assertEqual(page['total'],2)
        self.assertEqual(self.call('show','t','3')['follow']['version'],1)

if __name__ == '__main__':
    unittest.main()
