"""Synthetic post-approval workflow. No user storage or external services."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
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


    def test_note_contacts(self):
        import assessment
        for text in ('加他abc_12345微信|abc_12345 是他微信|v：abc12345|lihua88（微信）|一三八零零零零一二三四|q 12345678|12345678（QQ）|a(at)b.com|abc_12345 is his WeChat ID|abc_12345 (KakaoTalk)|abc_12345 카톡 아이디|abc_12345（위챗）|qq99881（微信号）|Q: 543210|yuki99 (Telegram)|이메일 a (at) b.co.kr|幺三八〇〇〇〇一二三四|abc_777 是她的微訊|12345678 是他的QQ号|abc12345 (LINE)|jackie 微信|salesman 的微信|a99xyz 是对方的微信|jackie (WeChat)|jackie WeChat ID|Q：12345|abc_12（카카오톡）|ab(at)xy(dot)net|test001是我微信号|test_id 가 카카오톡').split('|'):
            with self.subTest(text=text), self.assertRaises(core.Problem):
                assessment.validate_reason(text)
        for text in ('报价5000|首月 5000，合同 12 个月|下周三 14:30 回访|预算 100000-200000|GEO2026方案|合同编号 HT20261228|v2 方案再报一次|微信聊过|加了微信，等他回|用 iPhone15 看的|2026-12-28 再打|要 SEO+GEO|Send pricing via WeChat|WeChat: marketing strategy|카톡으로 견적 상담|Q2 review|明天电话沟通|微信支付 5000 元').split('|'):
            with self.subTest(text=text):
                assessment.validate_reason(text)

        # An older store may still contain a value rejected on new writes.
        follow.save(self.db,'t',[change(note='older')])
        with self.db:
            self.db.execute("UPDATE followups SET note='abc_12345 是他微信' WHERE lead=3")
        self.assertEqual(core.get(self.db,'t',3)['follow']['note'],'abc_12345 是他微信')
        follow.save(self.db,'t',[dict(id=3,status='won',expected=1)])
        self.assertEqual(core.get(self.db,'t',3)['follow']['note'],'abc_12345 是他微信')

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

    def test_dates(self):
        import mcp, views
        db = self.db
        for bad in ('2027-02-29','20261231',123,None):
            with self.assertRaises(core.Problem):
                follow.save(db,'t',[dict(change(),next_contact=bad)])
        follow.save(db,'t',[dict(change(),next_contact='2001-01-02'),
                            dict(change(4),next_contact='2001-01-01')])
        self.assertEqual([r['id'] for r in core.search(db,'t',due='yes')['items']],[4,3])
        self.assertIn('今天该联系',views.render(db,'t',{},'test','',True)[0])
        self.assertIn('due',mcp.schema('list_items',due='s'))
        for v,state in enumerate(('won','invalid_lead','interested'),1):
            follow.save(db,'t',[change(3,state,v)])
            self.assertEqual(core.search(db,'t',due='yes')['total'],2 if v==3 else 1)
        core.review(db,'t',[3],'rejected',expected='approved')
        self.assertEqual(core.search(db,'t',due='yes')['total'],1)
        core.review(db,'t',[3],'approved',expected='rejected')
        self.assertEqual(core.search(db,'t',due='yes')['total'],2)
        follow.save(db,'t',[dict(change(3,expected=4),next_contact='')])
        self.assertNotIn('next_contact',core.get(db,'t',3)['follow'])

    def test_rescore(self):
        import assessment, rescore
        db = self.db
        core.ingest(db,'t',[lead('extra','private text zebra')],'json','synthetic')
        assessment.save(db,'t',[dict(id=6,category='customer',reason='budget',expected=0)])
        follow.save(db,'t',[change(note='next week')])
        batch = exports.new_batch(db,'t')['batch']
        old = core.get(db,'t',3)
        profiles = dict(geo=dict(topics=['zebra'],intent=['private'],exclude=['quote']))
        plan = rescore.run(db,'t',profiles)
        self.assertEqual(plan['excluded_ids'],list(range(1,6)))
        self.assertEqual([plan[k] for k in ('up','down','to_unmatched','to_pending')],[1,5,3,1])
        self.assertNotIn('private text',core.dumps(plan))
        self.assertEqual(core.get(db,'t',3),old)
        core.review(db,'t',[1],'rejected')
        core.review(db,'t',[1],'pending',expected='rejected')
        with self.assertRaisesRegex(core.Problem,'stale_plan'):
            rescore.run(db,'t',profiles,plan['plan_id'])
        plan = rescore.run(db,'t',profiles)
        from unittest.mock import patch
        with patch.object(ledger,'log',side_effect=RuntimeError),self.assertRaises(RuntimeError):
            rescore.run(db,'t',profiles,plan['plan_id'])
        self.assertEqual(core.get(db,'t',3),old)
        rescore.run(db,'t',profiles,plan['plan_id'])
        new = core.get(db,'t',3)
        for key in ('score','reasons'):
            old.pop(key)
            new.pop(key)
        self.assertEqual(old,new)
        self.assertEqual(core.get(db,'t',6)['assessment']['category'],'customer')
        self.assertEqual(core.get(db,'t',6)['status'],'pending')
        self.assertEqual(exports.replay(db,'t',batch)['total'],2)
        self.assertEqual(ledger.events(db,'t')[-1]['previous'],plan['old_sha256'])
        count = db.total_changes
        self.assertTrue(rescore.run(db,'t',profiles)['up_to_date'])
        self.assertEqual(db.total_changes,count)

    def test_new_approvals(self):
        db = self.db
        take = lambda **kw: exports.new_batch(db,'t',**kw)
        self.assertEqual([i['id'] for i in take()['items']],[3,4])
        core.ingest(db,'t',[lead('A005'),lead('A006')],'json','synthetic')
        core.review(db,'t',[1,6],'approved')
        self.assertEqual(exports.approved(db,'t',{})['total'],4)
        self.assertEqual(exports.approved(db,'t',dict(after_id=4))['total'],1)
        self.assertEqual([i['source_id'] for i in take()['items']],['A000','A005'])
        self.assertIsNone(take())
        core.review(db,'t',[4,3],'pending',expected='approved')
        core.review(db,'t',[4,3],'approved')
        a = take(limit=1)
        self.assertEqual((a['items'][0]['id'],a['remaining']),(4,1))
        self.assertEqual(take()['items'][0]['id'],3)
        self.assertIsNone(take())
        self.assertEqual(db.execute('SELECT count(*) FROM approval_batches').fetchone()[0],4)

    def test_replay(self):
        import lifecycle
        db = self.db
        ledger.bind(db,'op','cli')
        batch = exports.new_batch(db,'t')['batch']
        follow.save(db,'t',[change()])
        self.assertEqual(exports.replay(db,'t',batch)['items'][0]['follow'],'contacted')
        core.review(db,'t',[4],'pending',expected='approved')
        self.assertEqual(exports.replay(db,'t',batch)['skipped'],1)
        core.review(db,'t',[4],'approved')
        self.assertEqual(exports.replay(db,'t',batch)['skipped'],1)
        plan = lifecycle.purge(db,'t','id',ident=3)
        lifecycle.purge(db,'t','id',ident=3,expected=plan['plan_id'],confirm=True)
        self.assertEqual(exports.replay(db,'t',batch)['skipped'],2)
        self.assertEqual(exports.batches(db,'t')[0]['total'],2)
        self.assertEqual(exports.new_batch(db,'t')['total'],1)

    def test_byte_limit(self):
        from unittest.mock import patch
        with patch.object(exports,'MAX_BYTES',1100):
            report = exports.new_batch(self.db,'t')
            self.assertEqual(report['remaining'],1)
            self.assertEqual(exports.new_batch(self.db,'t')['remaining'],0)
            for fmt in ('json','csv'):
                self.assertLessEqual(len(exports.serialize(report,fmt)),1100)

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
        self.assertIn('name="expected" required><option value="" disabled selected>',html)
        self.assertIn('name="status" required><option value="" disabled selected>',html)
        html,_ = views.render(db,'t',dict(query='XS003'),'x','',True)
        self.assertIn('value="unmatched" selected',html.split('name="expected"')[1].split('</select>')[0])
        self.assertIn('value="pending" selected',html.split('name="expected"')[1].split('name="status"')[1].split('</select>')[0])
        _,page = views.render(db,'t',dict(query='XS001',limit='2'),'x','',True)
        self.assertEqual({i['source_id'] for i in page['items']},{'XS001','xs001'})
        with self.assertRaises(core.Problem):
            s.invoke('list_items',dict(source_id=''))

    def test_mcp(self):
        import mcp
        with self.assertRaisesRegex(core.Problem,'split_sheet') as error:
            core.checked_import(self.db,'t',[{}]*543,'json','synthetic')
        self.assertEqual(error.exception.details,dict(received=543,limit=500))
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

        s.invoke('follow',dict(items=[dict(id=3,status='won',expected=1)]))
        self.assertEqual(core.get(self.db,'t',3)['follow']['note'],'private outcome')
        s.invoke('follow',dict(items=[change(expected=2,note='')]))
        self.assertEqual(core.get(self.db,'t',3)['follow']['note'],'')

    def test_page_limit(self):
        import mcp
        db = self.db
        core.ingest(db,'t',[dict(lead('long'+str(i),'GEO '+'😀'*237),context='a'*241)
                            for i in range(100)],'json','synthetic')
        s = mcp.Server(db,'t')
        seen = []
        while len(seen)<100:
            page = s.invoke('list_items',dict(limit=100,order='arrival',after_id=seen[-1] if seen else 5))
            self.assertLess(len(page['items']),100)
            self.assertTrue(page['items'])
            self.assertFalse(any(row['complete'] for row in page['items']))
            seen.extend(row['id'] for row in page['items'])
            self.assertEqual(page['next_after_id'],seen[-1])
        self.assertEqual(seen,list(range(6,106)))
        page = s.invoke('list_items',dict(limit=100))
        self.assertEqual(page['next_offset'],len(page['items']))
        # One profile can match more terms than fit on a single wire page.
        terms = ['😀'*i for i in range(1,65)]
        config = dict(geo=dict(topics=terms,intent=terms,promotion=terms,exclude=[]))
        core.create(db,'large',core.task_config(config,'geo',triggers=terms))
        core.ingest(db,'large',[lead('dense','😀'*64)],'json','synthetic')
        page = mcp.Server(db,'large').invoke('list_items',{})
        self.assertEqual(page['items'][0]['source_id'],'dense')
        self.assertFalse(page['items'][0]['complete'])
        self.assertTrue(page['items'][0]['matches_omitted'])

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
        tmp = testenv.TemporaryDirectory(dir=ROOT)
        self.addCleanup(tmp.cleanup)
        self.cli = [sys.executable,'-ISB',str(ROOT/'run.py'),'--state',tmp.name]
        self.call('create','t','geo')
        self.sheet(0,5)
        self.call('review','t','approved','3','4')

    def call(self,*args,data='',error=False):
        import subprocess
        p = subprocess.run(self.cli+list(args),input=data,text=True,encoding='utf-8',capture_output=True)
        self.assertEqual(p.returncode,2 if error else 0,p.stderr)
        return core.decode(p.stderr if error else p.stdout)

    def sheet(self,start,end):
        data = 'lead_id,text,permission\n'+''.join(
            f'A00{i},GEO quote,allowed\n' for i in range(start,end))
        args = ('intake','t','-','--source','ad','--basis','synthetic','--lead-sheet','--keywords')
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

        for i in ('3','4'):
            self.call('follow','t','contacted',i,'--expected','1','--note','next '+i)
        self.call('follow','t','won','3','4','--expected','2')
        for i in ('3','4'):
            self.assertEqual(self.call('show','t',i)['follow']['note'],'next '+i)
        self.call('follow','t','won','3','--expected','3','--clear-note')
        self.assertEqual(self.call('show','t','3')['follow']['note'],'')

    def test_rescore_edits(self):
        create = ('profile','jobs','agency','--topic','猎头')
        trial = self.call(*create,'--sample','猎头报价')
        self.call(*create,'--apply',trial['plan_id'])
        self.assertIn('--add-topic',self.call('rescore','jobs',error=True)['hint'])
        edit = ('rescore','jobs','--remove-topic','猎头','--add-topic','招聘外包','--add-topic','headhunter')
        before = self.call('info','jobs')['config']
        plan = self.call(*edit)
        self.assertEqual(set(plan['changes']['exclude']['removed']),{'招聘','hiring','채용'})
        self.assertIn('外包',plan['changes']['intent']['removed'])
        self.assertEqual(self.call('info','jobs')['config'],before)
        for extra in [('--from-task','t'),('--profiles','profiles.json'),('--add-topic','a@b.invalid'),
                      ('--remove-topic','unknown'),('--add-topic','猎头'),('--add-exclude','招聘')]:
            self.call(*edit,*extra,error=True)
        self.call('rescore','jobs','--remove-topic','猎头',error=True)
        self.call(*edit,'--apply',plan['plan_id'])
        cfg = self.call('info','jobs')['config']
        self.assertEqual(cfg['topics'],['headhunter','招聘外包'])
        self.assertEqual(cfg['exclude'],['we offer'])
        args = ['rescore','t','--remove-topic','ＧＥＯ']
        for key in ['intent','exclude','buyer','promotion','intent-ignore','promotion-prefix']:
            args.extend(['--add-'+key,'custom '+key])
        plan = self.call(*args)
        self.assertEqual(len(plan['changes']),7)
        self.assertEqual(plan['to_unmatched'],3)
        self.call('review','t','rejected','1')
        self.assertEqual(self.call(*args,'--apply',plan['plan_id'],error=True)['error'],'stale_plan')
        plan = self.call(*args)
        self.call(*args,'--apply',plan['plan_id'])
        self.assertEqual(self.call('info','t')['counts']['approved'],2)
        self.assertEqual(self.call('info','t')['counts']['unmatched'],2)
        reverse = ['rescore','t','--add-topic','geo']+[v.replace('--add-','--remove-') for v in args[4:]]
        self.call(*reverse,'--apply',self.call(*reverse)['plan_id'])
        self.assertEqual(self.call('info','t')['counts']['unmatched'],0)

    def test_profile_cli(self):
        for name,business,key in [('cargo','logistics','topic'),('brand','geo','intent'),('local','expo','intent')]:
            args = ['profile',name,business]
            if business=='expo':
                args += ['--topic','booth']
            for i in range(60):
                args.extend(['--'+key,'custom'+str(i)])
            p = self.call(*args,'--sample','custom8')
            self.call(*args,'--apply',p['plan_id'])
            add = ['rescore',name]
            for i in range(60,100):
                add.extend(['--add-'+key,'custom'+str(i)])
            self.call(*add,'--apply',self.call(*add)['plan_id'])
            self.call('rescore',name,'--add-'+key,'overflow',error=True)
            self.call('profile',name+'copy',business,'--from-task',name,'--sample','custom89')

        def create(name,topic):
            args = ('profile',name,'expo','--topic',topic)
            plan = self.call(*args,'--sample','展会搭建预算')
            self.assertNotIn(name,self.call('tasks'))
            self.call(*args,'--no-common','--apply',plan['plan_id'],error=True)
            self.assertEqual(self.call(*args,'--apply',plan['plan_id'])['total'],0)
        create('original','展会搭建')
        create('updated','展位设计')
        args = ('rescore','original','--from-task','updated')
        plan = self.call(*args)
        self.assertEqual(plan['changes']['topics']['added'],['展位设计'])
        self.assertEqual(self.call('info','original')['config']['topics'],['展会搭建'])
        self.call(*args,'--apply',plan['plan_id'])
        self.assertTrue(self.call(*args)['up_to_date'])
        self.call('rescore','original','--from-task','t',error=True)

    def test_cli_days(self):
        import shlex
        path = Path(self.cli[-1])/'custom.json'
        path.write_text(core.dumps(dict(geo=dict(topics=['alt'],intent=['quote'],exclude=[]))),encoding='utf-8')
        args = ('rescore','t','--profiles',str(path))
        plan = self.call(*args)
        self.call(*args,'--apply',plan['plan_id'])
        info = self.call('info','t')
        command = shlex.split(info['rescore_command'])
        self.assertEqual(command[-2:],['rescore','t'])
        self.assertEqual(command[-3],self.cli[-1])
        plan = self.call('rescore','t')
        self.call('rescore','t','--apply',plan['plan_id'])
        self.assertNotIn('rescore_command',self.call('info','t'))
        first = self.call('export','t','--new')
        self.sheet(5,7)
        self.call('review','t','approved','1','6')
        second = self.call('export','t','--new')
        self.assertEqual([i['source_id'] for i in second['items']],['A000','A005'])
        self.assertEqual(self.call('export','t','--new')['message'],'没有新通过的线索')
        self.assertEqual(len(self.call('batches','t')['items']),2)
        self.assertEqual(self.call('export','t','--batch',str(first['batch'])),first)
        self.assertEqual(self.call('export','t')['total'],4)
        self.call('export','t','--new','--after-id','3',error=True)
        self.call('review','t','approved','2')
        target = Path(self.cli[-1])/'existing.csv'
        target.write_bytes(b'keep')
        err = self.call('export','t','--new','--format','csv','--output',str(target),error=True)
        self.assertEqual(target.read_bytes(),b'keep')
        self.assertEqual(self.call('export','t','--batch',str(err['batch']))['total'],1)

    def test_racing_processes(self):
        import subprocess
        def race(*args):
            processes = [subprocess.Popen(self.cli+list(args),stdout=subprocess.PIPE,
                                          stderr=subprocess.PIPE,text=True,encoding='utf-8') for _ in range(2)]
            return [p.communicate(timeout=15) for p in processes]
        for version in range(4):
            if version:
                self.call('review','t','pending','3','4','--expected','approved')
                self.call('review','t','approved','4','3')
            reports = [core.decode(out) for out,err in race('export','t','--new','--limit','1')]
            self.assertEqual({r['items'][0]['id'] for r in reports},{3,4})
            self.assertEqual({r['remaining'] for r in reports},{0,1})
            self.assertEqual(self.call('export','t','--new')['total'],0)
            pair = race('follow','t','interested','3','--expected',str(version))
            self.assertEqual([core.decode(err)['error'] for out,err in pair if err],['stale_follow'])
            self.assertEqual(self.call('show','t','3')['follow']['version'],version+1)

if __name__ == '__main__':
    unittest.main()
