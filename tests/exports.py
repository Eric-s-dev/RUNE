"""Offline approval-to-export checks. Only synthetic inputs and loopback traffic."""
import csv
from contextlib import contextmanager, closing
import hashlib
import http.client
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import select
import socket
import time
from html import unescape
import re
from urllib.parse import parse_qs
import subprocess
import sys
import unittest
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
sys.path.insert(0,str(ROOT/'app'))
import core
import desk
import exports
import mcp
import storage

PROFILES = core.decode((ROOT/'profiles.json').read_text(encoding='utf-8'))
SAMPLE = dict(platform='fixture', source_id='f1', url='https://example.invalid/item',
              text='GEO quote', language='en', region='SG', author_ref='source_a',
              alias='Synthetic A', bio='sample bio', published='2026-05-01T01:00:00.1Z')


def rows(blob):
    return list(csv.DictReader(io.StringIO(blob.decode('utf-8'),newline=''),strict=True))


class Projection(unittest.TestCase):
    def setUp(self):
        self.db = core.database(':memory:')
        self.addCleanup(self.db.close)
        for task in ('demo','other'):
            core.create(self.db,task,core.task_config(PROFILES,'geo'))

    def add(self, count, *, task='demo', approved=True):
        items = [dict(SAMPLE,source_id='f'+str(i),region='SG' if i%2==0 else 'GB')
                 for i in range(count)]
        core.ingest(self.db,task,items,'json','fixture-only')
        if approved:
            ids = [r[0] for r in self.db.execute('SELECT id FROM leads WHERE task=? ORDER BY id',(task,))]
            for pos in range(0,len(ids),100):
                core.review(self.db,task,ids[pos:pos+100],'approved','private synthetic note')

    def test_guided_requires_empty_memory_and_bundled_fixture(self):
        sample=core.decode((ROOT/'examples/demo.json').read_text(encoding='utf-8'))
        with self.assertRaisesRegex(core.Problem,'guided_sample_only'):
            desk.GuidedSample(self.db,'demo',[*sample, SAMPLE])
        with self.assertRaises(core.Problem):
            desk.server(self.db,'demo','',True,allow_export=False,guided=sample)
        with self.assertRaises(core.Problem):
            desk.server(self.db,'demo','synthetic',True,allow_export=True,guided=sample)
        restricted=dict(core.task_config(PROFILES,'geo'),regions=['xx'])
        core.create(self.db,'restricted',restricted)
        with self.assertRaisesRegex(core.Problem,'guided_profile_mismatch'):
            desk.GuidedSample(self.db,'restricted',sample)
        self.add(1)
        with self.assertRaisesRegex(core.Problem,'guided_sample_only'):
            desk.GuidedSample(self.db,'demo',sample)
        with testenv.TemporaryDirectory(dir=ROOT,prefix='.review.') as temp:
            db=core.database(str(Path(temp)/'synthetic.sqlite'))
            try:
                core.create(db,'demo',core.task_config(PROFILES,'geo'))
                with self.assertRaisesRegex(core.Problem,'guided_sample_only'):
                    desk.GuidedSample(db,'demo',sample)
                self.assertEqual(core.details(db,'demo')['total'],0)
            finally:
                db.close()

    def test_all_pages_filtered_and_task_isolated(self):
        self.add(5,task='other')
        self.add(205)
        core.review(self.db,'demo',[6],'pending',expected='approved')
        core.review(self.db,'demo',[7],'rejected',expected='approved')
        report = exports.approved(self.db,'demo',{})
        self.assertEqual((report['total'],report['status']), (203,'approved'))
        self.assertEqual([r['id'] for r in report['items']],list(range(8,211)))
        self.assertEqual(report['items_sha256'],core.digest(report['items']))
        self.assertEqual(list(report['items'][0]),list(exports.COLUMNS))
        self.assertTrue(all(r['task']=='demo' and r['status']=='approved' for r in report['items']))
        self.assertEqual(len(rows(exports.serialize(report,'csv'))),203)
        filters = dict(platform='fixture',query='GEO',alias='A',bio='sample',work_url=SAMPLE['url'],
                       author_ref='source_a',since=SAMPLE['published'],until='2026-05-02T01:00:00Z',
                       region='GB',minimum=100,after_id=35)
        selected = exports.approved(self.db,'demo',filters)
        page = core.search(self.db,'demo',status='approved',order='arrival',limit=100,**filters)
        self.assertGreater(selected['total'],20)
        self.assertEqual([r['id'] for r in page['items']],[r['id'] for r in selected['items']])
        self.assertEqual(exports.approved(self.db,'demo',dict(filters,region='KR'))['items'],[])
        self.assertEqual(exports.approved(self.db,'demo',dict(until=SAMPLE['published']))['total'],0)

    def test_only_documented_summary_fields(self):
        item = dict(SAMPLE, context='synthetic hidden context', heat=0, text='GEO quote '+'A'*400)
        core.ingest(self.db,'demo',[item],'csv','synthetic basis')
        core.review(self.db,'demo',[1],'approved','synthetic note')
        source = core.get(self.db,'demo',1)
        result = exports.approved(self.db,'demo',{})
        row = result['items'][0]
        self.assertEqual(row['evidence_sha256'],core.digest(source['evidence']))
        self.assertEqual(row['reviewed_utc'],source['history'][0]['at'])
        self.assertEqual((row['heat'],row['score'],row['intent_points']), (0,100,50))
        self.assertEqual(row['excerpt'],item['text'][:240])
        self.assertIs(row['excerpt_truncated'],True)
        for fmt in ('csv','json'):
            out=exports.serialize(result,fmt)
            for secret in ('synthetic hidden context','synthetic basis','synthetic note',
                           'source_a','Synthetic A','sample bio','A'*241):
                self.assertNotIn(secret.encode(),out)
        self.assertEqual(json.loads(exports.serialize(result,'json')),result)

    def test_csv_formula_and_quoting_boundaries(self):
        cases=['=1+1',' +2','-3','@stub','\tplain','\nformula','\ufeff=1','　＠demo',
               '\u200b＝1','\u00a0-1','\n+2','，=x','plain "double",comma\n다음 줄']
        items = [dict(SAMPLE,source_id=f's{i}',text=prefix+' GEO quote', region=prefix)
                 for i,prefix in enumerate(cases)]
        core.ingest(self.db,'demo',items,'csv','synthetic')
        core.review(self.db,'demo',list(range(1,len(cases)+1)),'approved')
        result = exports.approved(self.db,'demo',{})
        csv_rows=rows(exports.serialize(result,'csv'))
        self.assertEqual(len(csv_rows),len(cases))
        for i,value in enumerate(cases):
            prefix = "'" if i < 11 else ''
            self.assertEqual(csv_rows[i]['region'],prefix+value)
            self.assertEqual(csv_rows[i]['excerpt'],prefix+value+' GEO quote')
            self.assertEqual(result['items'][i]['region'],value)
            self.assertEqual(csv_rows[i]['excerpt_truncated'],'false')

    def test_no_pagination_override_or_broader_scope(self):
        self.add(3)
        for bad in [None,[],dict(task='other'),dict(status='pending'),dict(limit=10),
                    dict(offset=10),dict(order='time'),dict(minimum=True),dict(missing=''),
                    dict(after_id=-1),dict(region=' '),dict(query='\t'),dict(alias=42),
                    dict(work_url='http://example.invalid'),dict(output='unwanted.json')]:
            with self.subTest(bad=bad), self.assertRaises(core.Problem):
                exports.approved(self.db,'demo',bad)
        with self.assertRaisesRegex(core.Problem,'unknown_task'):
            exports.approved(self.db,'absent',{})
        self.assertEqual(exports.approved(self.db,'demo',{'query':"' OR 1=1 --"})['total'],0)

    def test_paged_byte_limits_context_and_private_notes(self):
        items = [dict(SAMPLE,source_id=str(i),context='=A1'+'中'*1000) for i in range(105)]
        core.ingest(self.db,'demo',items,'json','fixture')
        for ids in (list(range(1,101)),list(range(101,106))):
            core.review(self.db,'demo',ids,'approved','+private')
        server = mcp.Server(self.db,'demo',allow_export=True,allow_export_context=True)
        after, seen = 0, []
        while after is not None:
            page = server.invoke('export_approved',dict(limit=100,after_id=after,include_context=True))
            self.assertLessEqual(len(exports.json_bytes(page)),exports.AGENT_BYTES)
            self.assertNotIn('private',core.dumps(page))
            self.assertEqual(page['items'][0]['context'],items[0]['context'])
            seen.extend(r['id'] for r in page['items'])
            self.assertLessEqual(len(seen),105)
            after = page['next_after_id']
        self.assertEqual(seen,list(range(1,106)))
        for key in ('include_note','include_notes'):
            with self.assertRaises(mcp.Fault):
                server.call(dict(name='export_approved',arguments={key:True}))
        with patch.object(exports,'AGENT_BYTES',100), self.assertRaisesRegex(core.Problem,'export_item_too_large'):
            server.invoke('export_approved',dict(limit=1))
        local = exports.approved(self.db,'demo',{},limit=10,include_context=True,include_notes=True)
        row = rows(exports.serialize(local,'csv'))[0]
        self.assertTrue(row['context'].startswith("'="))
        self.assertEqual(row['note'],"'+private")

    def test_limits_fail_without_partial_results(self):
        self.add(101)
        with self.assertRaisesRegex(core.Problem,'export_too_large'):
            exports.approved(self.db,'demo',{},agent=True)
        self.assertEqual(exports.approved(self.db,'demo',dict(region='SG'),agent=True)['total'],51)
        with patch.object(exports,'MAX_ROWS',100), self.assertRaisesRegex(core.Problem,'export_too_large'):
            exports.approved(self.db,'demo',{})
        report=exports.approved(self.db,'demo',{})
        for key in ('MAX_BYTES','AGENT_BYTES'):
            with patch.object(exports,key,100), self.assertRaisesRegex(core.Problem,'export_too_large'):
                exports.approved(self.db,'demo',dict(after_id=100),agent=key=='AGENT_BYTES')
        with patch.object(exports,'MAX_BYTES',100), self.assertRaisesRegex(core.Problem,'export_too_large'):
            exports.serialize(report,'csv')

    def test_consistency_and_revocation(self):
        self.add(3)
        first=exports.approved(self.db,'demo',{})
        self.assertEqual(exports.approved(self.db,'demo',{}),first)
        core.review(self.db,'demo',[1],'pending',expected='approved')
        self.assertEqual(exports.approved(self.db,'demo',{})['total'],2)
        with patch.object(core,'stamp',return_value='2026-08-05T13:54:11.000001+00:00'):
            core.review(self.db,'demo',[1],'approved')
        self.assertNotEqual(first['items_sha256'],exports.approved(self.db,'demo',{})['items_sha256'])
        with self.db:
            self.db.execute("UPDATE leads SET score=5 WHERE id=2")
        with self.assertRaisesRegex(core.Problem,'score_mismatch'):
            exports.approved(self.db,'demo',{})
        with self.db:
            self.db.execute('DELETE FROM history WHERE lead=1')
        with self.assertRaisesRegex(core.Problem,'review_evidence_missing'):
            exports.approved(self.db,'demo',{})

    def test_export_requires_explicit_mcp_capability(self):
        self.add(101)
        server=mcp.Server(self.db,'demo')
        self.assertNotIn('export_approved',server.tools)
        with self.assertRaises(core.Problem):
            server.invoke('export_approved',{})
        with self.assertRaisesRegex(core.Problem,'exclusive_browser_session'):
            mcp.Server(self.db,'demo',browser_run='dummy',allow_export=True)
        server=mcp.Server(self.db,'demo',allow_export=True)
        self.assertEqual(len(server.tools),5)
        self.assertNotIn('review',server.tools)
        self.assertNotIn('add_selection',server.tools)
        for bad in ('path','file','output','format','limit','offset','status'):
            with self.assertRaises(mcp.Fault):
                server.call(dict(name='export_approved',arguments={bad:'value'}))
        reply=server.call(dict(name='export_approved'))
        self.assertTrue(reply['isError'])
        self.assertEqual(json.loads(reply['content'][0]['text'])['error'],'export_too_large')
        self.assertIn('limit',reply['content'][0]['text'])


class Download(HTMLParser):
    def __init__(self, data, action='approved', inside_panel=False):
        super().__init__()
        self.action='./'+action
        self.inside_panel=inside_panel
        self.panel=False
        self.next=None
        self.step=None
        self.batch=None
        self.outcomes=[]
        self.active=False
        self.hidden={}
        self.formats=[]
        self.feed(data.decode('utf-8'))
        self.close()

    def handle_starttag(self, tag, attrs):
        attrs=dict(attrs)
        if tag=='aside':
            self.panel=True
        if 'data-step' in attrs:
            self.step=attrs['data-step']
        if 'data-outcome' in attrs:
            self.outcomes.append(attrs['data-outcome'])
        if 'data-added' in attrs:
            self.batch=tuple(int(attrs['data-'+n]) for n in ('added','duplicates','filtered'))
        if tag=='a' and 'data-next' in attrs:
            assert attrs['href'].startswith('./?') and self.next is None
            self.next=attrs['href'][2:]
        if tag=='form':
            self.active=(attrs.get('action')==self.action and attrs.get('method')=='post'
                         and (self.panel or not self.inside_panel))
        if self.active and tag=='input' and attrs.get('type')=='hidden':
            self.hidden[attrs['name']]=attrs['value']
        if self.active and tag=='button' and attrs.get('name')=='format':
            self.formats.append(attrs['value'])

    def handle_endtag(self, tag):
        if tag=='aside':
            self.panel=False
        if tag=='form':
            self.active=False


class Workflow(unittest.TestCase):
    def test_short_stdio(self):
        samples = [dict(platform='fixture',source_id=str(i),text='GEO quote',context='budget',
                        alias='PRIVATE',bio='PRIVATE',author_ref='private') for i in range(100)]
        self.run_cli('import','sales','-','--basis','PRIVATE',data=json.dumps(samples).encode())
        process = subprocess.Popen(self.command+['mcp','sales','--allow-assess'],cwd=self.base,
                                   env=self.env,stdin=subprocess.PIPE,stdout=subprocess.PIPE)
        def exchange(method,params,ident):
            raw = (json.dumps(dict(jsonrpc='2.0',method=method,id=ident,params=params))+'\n').encode()
            process.stdin.write(raw)
            process.stdin.flush()
            self.assertTrue(testenv.pipe_ready(process.stdout,8))
            line = process.stdout.readline()
            self.assertLessEqual(len(line),65536)
            self.assertNotIn(b'private',line.lower())
            result = json.loads(line)['result']
            self.assertFalse(result['isError'])
            sizes.append(len(raw)+len(line))
            return json.loads(result['content'][0]['text'])
        sizes = []
        def call(name,**args):
            return exchange('tools/call',dict(name=name,arguments=args),len(sizes)+1)
        try:
            process.stdin.write(b'{"jsonrpc":"2.0","method":"initialize","id":0,"params":{"protocolVersion":"2025-11-25","capabilities":{},"clientInfo":{"name":"test","version":"1"}}}\n')
            process.stdin.flush()
            process.stdout.readline()
            process.stdin.write(b'{"jsonrpc":"2.0","method":"notifications/initialized"}\n')
            seen = []
            for status in ('pending','unmatched'):
                after = 0
                while True:
                    page = call('list_items',status=status,order='arrival',assessment='none',after_id=after)
                    if not page['items']:
                        break
                    batch = []
                    for row in page['items']:
                        if not row.get('complete'):
                            call('item',id=row['id'])
                        else:
                            self.assertEqual(row['context'],'budget')
                        seen.append(row['id'])
                        batch.append(dict(id=row['id'],expected=0,category='customer',reason='asks for quote'))
                    self.assertEqual(call('assess',items=batch)['updated'],len(batch))
                    after = page['next_after_id']
            self.assertEqual(seen,list(range(1,101)))
            self.assertLessEqual(len(sizes),15,(len(sizes),sum(sizes)))
            self.assertLess(sum(sizes),69500,sum(sizes))
        finally:
            process.stdin.close()
            process.stdout.close()
            process.wait(timeout=5)

    def test_daily_stdio(self):
        for start,end,ids,refs in [(0,5,[3,4],['A002','A003']),(5,7,[1,6],['A000','A005'])]:
            sheet = 'lead_id,text,permission\n'+''.join(
                f'A00{i},GEO quote,allowed\n' for i in range(start,end))
            args = ('intake','sales','-','--lead-sheet','--source','ads','--basis','synthetic')
            plan = self.run_cli(*args,data=sheet.encode())
            self.run_cli(*args,'--apply',plan['plan_id'],data=sheet.encode())
            calls = [('review',dict(id=i,expected='pending',status='approved')) for i in ids]
            _,changes = self.call(['--allow-review'],calls)
            self.assertEqual([r['updated'] for r in changes],[1,1])
            batch = self.run_cli('export','sales','--new')
            self.assertEqual([i['source_id'] for i in batch['items']],refs)
            calls = [('list_items',dict(source_id=refs[0].lower())),
                     ('follow',dict(items=[dict(id=i,status='contacted',expected=0) for i in ids])),
                     ('export_approved',dict(follow='contacted')),
                     ('export_approved',dict(new=True))]
            _,(page,change,export,error) = self.call(['--allow-follow','--allow-export'],calls)
            self.assertEqual(page['items'][0]['source_id'],refs[0])
            self.assertEqual(change['updated'],2)
            self.assertEqual(export['total'],2 if not start else 4)
            self.assertEqual(error,-32602)

    def test_follow_desk(self):
        self.run_cli('import','sales','-','--basis','synthetic',
                     data=json.dumps([dict(SAMPLE,source_id='XS'+str(i)) for i in range(2)]).encode())
        self.run_cli('review','sales','approved','1','2')
        with self.desk() as web:
            self.assertNotIn(b'action="./follow"',web('?id=1'))
            web('?panel=follow',code=400)
        with self.desk('--allow-review','--allow-export') as web:
            pages = []
            for lang in ('zh','en','ko'):
                page = web('?panel=follow&status=approved&ui='+lang)
                self.assertIn(b'value="1:0"',page)
                pages.append(dict(kind='follow',language=lang,html=page.decode()))
                listing = web('?status=approved&ui='+lang)
                pages.append(dict(kind='batch-list',language=lang,html=listing.decode()))
                panel = web('?panel=batches&ui='+lang)
                response = web('new',Download(panel,'new').hidden)
                pages.append(dict(kind='batch-receipt',language=lang,html=response.decode()))
                panel = web('?panel=batches&ui='+lang)
                pages.append(dict(kind='batches',language=lang,html=panel.decode()))
                self.run_cli('review','sales','pending','1','2','--expected','approved')
                self.run_cli('review','sales','approved','1','2')
            data = dict(Download(page,'follow').hidden,ids=['1:0','2:0'],status='contacted',note='waiting again')
            web('follow',data)
            web('follow',data,400)
            self.assertEqual(json.loads(web('export?follow=contacted'))['total'],2)
            page = web('?query=xs0&id=1')
            fields = Download(page,'follow',inside_panel=True).hidden
            self.assertEqual(fields['ids'],'1:1')
            self.assertIn(b'name="clear_note"',page)
            web('follow',dict(fields,status='won',note=''))
            self.assertIn(b'waiting again',web('?id=1'))
            web('follow',dict(fields,ids='1:2',status='won',note='',clear_note='yes'))
            self.assertNotIn(b'waiting again',web('?id=1&follow=won'))
            self.assertEqual(json.loads(web('export?follow=won'))['total'],1)
            if sys.platform=='darwin':
                p = subprocess.run(['/usr/bin/osascript','-l','JavaScript',str(ROOT/'tests/desk.js')],
                                   cwd=self.base,env=self.env,text=True,encoding='utf-8',input=json.dumps(pages),
                                   capture_output=True,timeout=45,check=True)
                self.assertEqual(json.loads(p.stdout),dict(checks=36,issues=[]))

    def test_assessment_desk_and_download_boundary(self):
        from labels import labels
        items=[dict(SAMPLE,text='GEO quote contact us for details'),dict(SAMPLE,text='GEO quote',source_id='b'),
               dict(SAMPLE,text='Unmatched example',source_id='c')]
        self.run_cli('import','sales','-','--basis','synthetic',data=json.dumps(items).encode())
        reason='Request & context '+('a'*200)
        with self.desk() as web:
            old=web('export?order=score')
            self.assertTrue(all(set(item['matches']) <= {'topics','context','intent','triggers'}
                                for item in json.loads(old)['items']))

            _,result=self.call(['--allow-assess'],[('assess',dict(items=[
                dict(id=i,category='customer',reason=reason,expected=0) for i in (1,3)]))])
            self.assertEqual(result[0]['updated'],2)
            self.assertEqual(old,web('export?order=score'))
            pages=[]
            for lang in ('zh','en','ko'):
                t=labels(lang)
                self.assertIn("AI",t["unverified"])
                page=web('?ui='+lang).decode()
                self.assertIn('name="assessment"',page)
                self.assertIn('value="priority" selected',page)
                self.assertLess(page.index('GEO quote contact us for details'),page.index('GEO quote</div>'))
                for label in ('customer','seller','uncertain','irrelevant','none','unverified','promotion'):
                    self.assertIn(t[label],page)
                self.assertIn('Request &amp; context',page)
                target=unescape(re.search(r'data-customers href="([^"]+)"',page)[1])
                filtered=web(target[2:]).decode()
                self.assertIn('Unmatched example',filtered)
                self.assertNotIn('GEO quote',filtered)
                self.assertNotIn('Request &amp; context',web('?assessment=none').decode())
                detail=web('?ui='+lang+'&id=1').decode()
                self.assertIn(t['promotion']+' -50',detail)
                self.assertIn('Request &amp; context',detail.split('<aside')[1])
                pages.append(dict(kind='assessment',language=lang,html=page))
            if sys.platform=='darwin':
                process=subprocess.run(['/usr/bin/osascript','-l','JavaScript',str(ROOT/'tests/desk.js')],
                                       cwd=self.base,env=self.env,text=True,encoding='utf-8',input=json.dumps(pages),
                                       capture_output=True,timeout=45,check=True)
                self.assertEqual(json.loads(process.stdout),dict(checks=9,issues=[]))

    def setUp(self):
        temp=testenv.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(temp.cleanup)
        self.base=Path(temp.name)
        self.state=self.base/('state 合成 #%' if testenv.WINDOWS else 'state 合成 #?')
        self.command=[sys.executable,'-I','-S','-B',str(ROOT/'run.py'),'--state',str(self.state)]
        self.env=testenv.child_env(self.base)
        self.run_cli('create','sales','geo')

    def run_cli(self,*args,data=b'',error=None,raw=False):
        p=subprocess.run(self.command+list(args),env=self.env,capture_output=True,input=data,
                         timeout=10,cwd=self.base)
        self.assertEqual(p.returncode,2 if error else 0,(args,p.stderr))
        if error:
            self.assertFalse(p.stdout)
            self.assertEqual(json.loads(p.stderr)['error'],error)
            return
        self.assertFalse(p.stderr)
        return p.stdout if raw else json.loads(p.stdout)

    def call(self,flags,calls):
        lines=[dict(jsonrpc='2.0',method='initialize',id=1,params=dict(
            protocolVersion='2025-11-25',capabilities={},clientInfo=dict(name='local',version='1'))),
            dict(jsonrpc='2.0',method='notifications/initialized'),
            dict(jsonrpc='2.0',id=2,method='tools/list')]
        for i,(tool,args) in enumerate(calls,3):
            lines.append(dict(jsonrpc='2.0',id=i,method='tools/call',params=dict(name=tool,arguments=args)))
        data=''.join(json.dumps(line)+'\n' for line in lines).encode()
        wire=self.run_cli('mcp','sales',*flags,data=data,raw=True)
        replies=[json.loads(s) for s in wire.splitlines()]
        self.assertEqual([x['id'] for x in replies],list(range(1,len(lines))))
        names=[item['name'] for item in replies[1]['result']['tools']]
        payload=[]
        for reply in replies[2:]:
            if 'error' in reply:
                payload.append(reply['error']['code'])
                continue
            result=reply['result']
            value=json.loads(result['content'][0]['text'])
            self.assertEqual(result['isError'],'error' in value)
            payload.append(value)
        return names,payload

    @contextmanager
    def desk(self,*flags,demo=None,include_address=False,guided=True):
        command=(self.command+['desk','sales',*flags] if demo is None else
                 self.command[:-1]+[str(self.base/'unused'),'demo',demo,*flags]+(['--guided'] if guided else []))
        process=subprocess.Popen(command,env=self.env,cwd=self.base,
                                 stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.PIPE)
        try:
            self.assertTrue(testenv.pipe_ready(process.stderr,8))
            url=urlsplit(process.stderr.readline().decode().strip())
            self.assertEqual((url.scheme,url.hostname),('http','127.0.0.1'))

            def request(target='',payload=None,code=200,origin=None):
                conn=http.client.HTTPConnection('127.0.0.1',url.port,timeout=4)
                try:
                    headers={'Origin':origin or 'http://'+url.netloc,
                             'Content-Type':'application/x-www-form-urlencoded',
                             'Sec-Fetch-Site':'same-origin'}
                    conn.request('GET' if payload is None else 'POST',url.path+target,
                                 None if payload is None else urlencode(payload,doseq=True),headers)
                    with conn.getresponse() as r:
                        body=r.read()
                        self.assertEqual(r.status,code,target)
                        self.assertEqual(r.getheader('Cache-Control'),'no-store')
                        if code!=200:
                            self.assertIsNone(r.getheader('Content-Disposition'))
                        elif payload and target=='approved':
                            ext=payload['format']
                            self.assertEqual(r.getheader('Content-Disposition'),
                                             'attachment; filename="approved.'+ext+'"')
                            types=dict(json='application/json',csv='text/csv')
                            self.assertEqual(r.getheader('Content-Type'),types[ext]+'; charset=utf-8')
                        return body
                finally:
                    conn.close()
            yield (request,url.geturl()) if include_address else request
        finally:
            if process.poll() is None:
                process.terminate()
            process.wait(6)
            process.stderr.close()

    def seed(self):
        fixture=ROOT/'examples/demo.json'
        args=('import','sales',str(fixture),'--basis','synthetic')
        preview=self.run_cli(*args,'--dry-run')
        self.assertEqual(preview['would_add'],9)
        self.assertEqual(self.run_cli('info','sales')['total'],0)
        receipt=self.run_cli(*args,'--expect-plan',preview['plan_id'])
        self.assertEqual((receipt['added'],receipt['duplicates'],sum(receipt['filtered'].values())),(9,1,2))
        replay=self.run_cli(*args)
        self.assertEqual((replay['added'],replay['duplicates']),(0,10))

    def test_optional_fields_and_cli_pages(self):
        self.seed()
        self.run_cli('review','sales','approved','1','4','--note','synthetic note')
        page = self.run_cli('export','sales','--limit','1','--include-context','--include-notes')
        self.assertEqual(page['next_after_id'],1)
        self.assertEqual(page['items'][0]['note'],'synthetic note')
        self.assertIsNone(self.run_cli('export','sales','--limit','1','--after-id','1')['next_after_id'])
        with self.desk('--allow-export') as web:
            form=Download(web('?panel=approved_export&status=approved&include_context=yes&include_notes=yes'))
            result=json.loads(web('approved',dict(form.hidden,format='json')))
            self.assertEqual(result['items'][1]['note'],'synthetic note')
            self.assertTrue(result['items'][1]['context'])
        args = ('export_approved',dict(include_context=True,limit=1,after_id=1))
        self.assertEqual(self.call(['--allow-export'],[args])[1],[-32602])
        item = self.call(['--allow-export','--allow-export-context'],[args])[1][0]['items'][0]
        self.assertTrue(item['context'])
        self.assertNotIn('note',item)

    def test_cli_mcp_desk_roundtrip(self):
        self.seed()
        request=dict(region='CA',minimum=80)
        tools,results=self.call(['--allow-review'],[('list_items',request),('item',dict(id=4)),
            ('review',dict(id=4,status='approved',expected='pending',note='local-only synthetic note'))])
        self.assertNotIn('export_approved',tools)
        page,evidence,review=results
        self.assertEqual((page['total'],page['items'][0]['id'],evidence['score']),(1,4,80))
        self.assertEqual(evidence['reasons']['points'],dict(topics=0,context=30,intent=50))
        self.assertEqual(evidence['evidence']['source_id'],'g4')
        self.assertEqual(review,dict(status='approved',updated=1))
        with self.desk('--allow-export') as web:
            html=web('?status=approved&region=CA&minimum=80')
            self.assertIn(b'panel=approved_export',html)
            self.assertNotIn(b'action="./review"',html)
            preview=web('?status=approved&region=CA&minimum=80&panel=approved_export')
            form=Download(preview)
            self.assertEqual(form.formats,['json','csv'])
            self.assertEqual(json.loads(form.hidden['filters']),request)
            result=web('approved',dict(form.hidden,format='json'))
            spreadsheet=web('approved',dict(form.hidden,format='csv'))
            self.assertEqual(self.run_cli('export','sales','--minimum','80','--region','CA',raw=True),result)
            self.assertEqual(self.run_cli('export','sales','--format','csv',raw=True),spreadsheet)
            self.assertEqual(rows(spreadsheet)[0]['reviewed_utc'],json.loads(result)['items'][0]['reviewed_utc'])
            self.assertEqual(json.loads(result)['items'][0]['evidence_sha256'],core.digest(evidence['evidence']))
            self.assertNotIn(b'local-only synthetic note',result+spreadsheet)
            names,payload=self.call(['--allow-export'],[('export_approved',request),
                ('export_approved',dict(output='absent.json')),('review',dict(id=4,status='pending',expected='approved'))])
            self.assertIn('export_approved',names)
            self.assertEqual(payload,[json.loads(result),-32602,-32602])
            self.assertFalse((self.base/'absent.json').exists())
            self.run_cli('review','sales','pending','4','--expected','approved')
            web('approved',dict(form.hidden,format='csv'),409)
            self.assertEqual(self.run_cli('export','sales')['total'],0)
            self.assertNotIn(b'action="./approved"',web('?status=approved&panel=approved_export'))

    def test_guided_from_empty(self):
        for biz,total,first,filtered,source,score in (
                ('geo',5,1,6,'g4',80),('logistics',3,0,9,'l3',100)):
            for ui in ('zh','en','ko'):
                with self.subTest(biz=biz,ui=ui), self.desk(demo=biz) as web:
                    home='?ui='+ui
                    landing=Download(web(home),'sample')
                    self.assertEqual(landing.step,'1')
                    self.assertEqual(landing.hidden['ui'],ui)
                    self.assertEqual(landing.outcomes.count('would_add'),total)
                    self.assertEqual(landing.outcomes.count('duplicate_in_batch'),first)
                    self.assertEqual(landing.outcomes.count('filtered'),filtered)
                    self.assertEqual(json.loads(web('export'))['total'],0)
                    received=Download(web('sample',landing.hidden))
                    self.assertEqual(received.batch,(total,first,filtered))
                    replay=Download(web(received.next),'sample')
                    self.assertEqual(replay.step,'2')
                    # Both copies of g2 are in the store when the second preview starts.
                    self.assertEqual(replay.outcomes.count('already_stored'),total+first)
                    self.assertNotIn('would_add',replay.outcomes)
                    self.assertNotEqual(replay.hidden['expected'],landing.hidden['expected'])
                    web('sample',landing.hidden,409)
                    same=Download(web('sample',replay.hidden))
                    self.assertEqual(same.batch,(0,first+total,filtered))
                    self.assertEqual(json.loads(web('export?status=pending'))['total'],total)
                    step3=Download(web(same.next))
                    self.assertEqual(step3.step,'3')
                    data=web(step3.next)
                    self.assertIn(('example.invalid/'+source).encode(),data)
                    self.assertIn(('lang="'+ui+'"').encode(),data)
                    self.assertIn(b'+50',data)
                    if score==80:
                        self.assertIn(b'+30',data)
                        self.assertIn(b'Could we get a quote?',data)
                    choice=Download(data,'review',inside_panel=True).hidden
                    self.assertEqual(choice['expected'],'pending')
                    self.assertEqual(choice['status'],'approved')
                    result=Download(web('review',choice))
                    self.assertEqual(Download(web(home)).step,'4')
                    review=Download(web(result.next))
                    self.assertEqual(review.formats,['json','csv'])
                    report=json.loads(web('approved',dict(review.hidden,format='json')))
                    values=rows(web('approved',dict(review.hidden,format='csv')))
                    self.assertEqual((report['total'],len(values)),(1,1))
                    self.assertEqual((values[0]['source_id'],report['items'][0]['score']),(source,score))
                    self.assertEqual(json.loads(web('export?status=pending'))['total'],total-1)
                    again=Download(web('sample',replay.hidden))
                    self.assertEqual(again.batch,(0,first+total,filtered))
                    self.assertEqual(json.loads(web('export?status=approved'))['total'],1)
                    self.assertFalse((self.base/'unused').exists())

    @unittest.skipUnless(sys.platform=='darwin' and Path('/usr/bin/osascript').is_file(),
                         'Optional nonpersistent macOS WebKit layout checks')
    def test_guided_layout_in_webkit(self):
        # Render copies of the exact loopback responses, without a base URL or form submissions.
        pages=[]
        for language in ('zh','en','ko'):
            with self.desk(demo='geo') as web:
                def add(kind,body):
                    policy=('<meta http-equiv="Content-Security-Policy" '
                            'content="default-src \'none\'; style-src \'unsafe-inline\'; form-action \'none\'">')
                    html=body.decode().replace('<head>','<head>'+policy)
                    self.assertNotRegex(html,r'(?:href|action|src)="(?:https?:|//)')
                    pages.append(dict(kind=kind,language=language,html=html))
                    return body
                home='?ui='+language
                first=Download(add('preview',web(home)),'sample')
                add('receipt',web('sample',first.hidden))
                again=Download(add('replay',web(home)),'sample')
                web('sample',again.hidden)
                example=Download(add('list',web(home)))
                choice=Download(add('evidence',web(example.next)),'review',inside_panel=True)
                result=Download(add('approved',web('review',choice.hidden)))
                add('ready',web(home))
                add('download',web(result.next))
        program=ROOT/'tests'/'desk.js'
        process=subprocess.run(['/usr/bin/osascript','-l','JavaScript',str(program)],
                               cwd=self.base,env=self.env,text=True,encoding='utf-8',input=json.dumps(pages),
                               capture_output=True,timeout=45)
        self.assertEqual(process.returncode,0,process.stderr[:200])
        result=json.loads(process.stdout)
        self.assertEqual(result['checks'],72)
        self.assertFalse(result['issues'],result['issues'][:3])

    @unittest.skipUnless(sys.platform=='darwin' and Path('/usr/bin/osascript').is_file(),
                         'Optional native form submission test with system WebKit')
    def test_native_form_submissions(self):
        for mode,expected,pending in (('guided','approved',4),('preloaded','selected',5)):
            with self.subTest(mode=mode), self.desk(
                    demo='geo',include_address=True,guided=(mode=='guided')) as (web,address):
                result=subprocess.run(['/usr/bin/osascript','-l','JavaScript',str(ROOT/'tests/loopback.js'),mode],
                                      input=address,text=True,encoding='utf-8',env=self.env,cwd=self.base,timeout=35,
                                      capture_output=True)
                self.assertEqual(result.returncode,0,result.stderr[-160:])
                self.assertEqual(result.stdout.strip(),expected)
                approved=json.loads(web('export?status=approved'))
                self.assertEqual(approved['total'],1)
                self.assertEqual(approved['items'][0]['source_id'],'g4')
                self.assertEqual(json.loads(web('export?status=pending'))['total'],pending)
                if mode=='preloaded':
                    selected=json.loads(web('export?platform=sample'))
                    self.assertEqual(selected['total'],1)
                    self.assertEqual(selected['items'][0]['excerpt'],'AI search visibility\nGEO quote')

    def test_review_returns_to_filtered_page(self):
        for lang in ('zh','en','ko'):
            with self.desk(demo='geo',guided=False) as web:
                params=dict(ui=lang,limit='1',offset='1',status='pending',order='arrival',minimum='50')
                for pos in (1,3):
                    params['offset']=str(pos)
                    target='?'+urlencode(params)
                    form=Download(web(target),'review').hidden
                    row=json.loads(web('export'+target))['items'][0]
                    payload=dict(form,ids=row['id'],expected='pending',status='approved')
                    web('review',dict(payload,queue='{"redirect":"//example.invalid"}'),400)
                    result=web('review',payload).decode()
                    link=unescape(re.search(r'autofocus href="(\./\?[^"]+)"',result)[1])
                    expected=dict(params,offset='1' if pos==1 else '2')
                    self.assertEqual(parse_qs(urlsplit(link).query),{k:[v] for k,v in expected.items()})
                    self.assertTrue(json.loads(web('export'+link[2:]))['items'])

    def test_incomplete_request_cannot_block_another_tab(self):
        with self.desk(demo='geo',include_address=True) as (web,address):
            url=urlsplit(address)
            addr=(url.hostname,url.port)
            with socket.create_connection(addr,timeout=6) as slow, socket.create_connection(addr), \
                    socket.create_connection(addr,timeout=6) as partial:
                slow.sendall(b'GET /')
                partial.sendall(b'POST / HTTP/1.1\r\nContent-Length: 20\r\n\r\nfirst')
                time.sleep(.2)
                start=time.monotonic()
                self.assertTrue(web())
                self.assertLess(time.monotonic()-start,2)
                # A second byte before the idle timeout cannot extend the absolute deadline.
                time.sleep(1)
                slow.sendall(b'x')
                self.assertTrue(select.select([slow],[],[],5)[0])
                self.assertEqual(slow.recv(1),b'')
                self.assertLess(time.monotonic()-start,4.8)
                self.assertEqual(partial.recv(1),b'')

    def test_navigation_and_idle_capacity(self):
        with self.desk(demo='geo',include_address=True) as (web,address):
            url = urlsplit(address)
            nav = {'Sec-Fetch-Site':'cross-site','Sec-Fetch-Mode':'navigate','Sec-Fetch-Dest':'document'}
            def fetch(path='',method='GET',headers=nav):
                with closing(http.client.HTTPConnection(url.hostname,url.port,timeout=3)) as conn:
                    conn.request(method,url.path+path,headers=headers)
                    with conn.getresponse() as response:
                        response.read()
                        return response.status
            self.assertEqual(fetch(),200)
            self.assertEqual(fetch('export'),403)
            self.assertEqual(fetch('sample','POST'),403)
            self.assertEqual(fetch(headers=dict(nav,**{'Sec-Fetch-Dest':'iframe'})),403)
            self.assertEqual(fetch(headers=dict(nav,**{'Sec-Fetch-Mode':'cors'})),403)
            idle = []
            try:
                for _ in range(16):
                    idle.append(socket.create_connection((url.hostname,url.port),timeout=3))
                self.assertTrue(web())
                time.sleep(4.2)
                idle[-1].sendall(f'GET {url.path} HTTP/1.0\r\nHost: {url.netloc}\r\n\r\n'.encode())
                self.assertIn(b' 200 ',idle[-1].recv(100))
            finally:
                for sock in idle:
                    sock.close()

    def test_preconnect_cannot_stall_the_desk(self):
        with self.desk(demo='geo', include_address=True) as (_,address):
            url=urlsplit(address)
            # An idle browser preconnection should still work later, without
            # blocking another tab or requiring a new thread for SQLite.
            idle=http.client.HTTPConnection(url.hostname,url.port,timeout=2)
            active=http.client.HTTPConnection(url.hostname,url.port,timeout=2)
            try:
                idle.connect()
                active.request('GET',url.path)
                with active.getresponse() as response:
                    self.assertEqual(response.status,200)
                    self.assertEqual(response.getheader('Referrer-Policy'),'same-origin')
                    form=Download(response.read(),'sample').hidden
                idle.request('POST',url.path+'sample',urlencode(form),
                             {'Origin':'null','Content-Type':'application/x-www-form-urlencoded'})
                with idle.getresponse() as response:
                    self.assertEqual(response.status,403)
                    response.read()
            finally:
                idle.close()
                active.close()

    def test_guided_denials_and_reset(self):
        self.run_cli('demo','--guided','--channel','all',error='guided_sample_only')
        self.run_cli('demo','--guided','--capability','x',error='guided_sample_only')
        with self.desk(demo='geo') as web:
            landing=web('?ui=en')
            self.assertNotIn(b'panel=selection',landing)
            form=Download(landing,'sample').hidden
            self.assertEqual(set(form),{'ui','expected','csrf'})
            for extra in (dict(ids='1'),dict(file='sample.json'),dict(payload='[]'),dict(expected=''),
                          dict(url='https://example.invalid/'),dict(expected=['0'*64,'0'*64])):
                web('sample',dict(form,**extra),400)
            web('sample',dict(form,csrf='bad'),403)
            web('sample',form,403,origin='https://example.invalid')
            web('sample',dict(form,expected='0'*64),409)
            web('select',dict(form,allowed='yes'),403)
            web('selection-json',dict(form,allowed='yes'),403)
            web('?panel=selection',code=400)
            web('sample',code=404)
            self.assertEqual(json.loads(web('export'))['total'],0)
            web('sample',form)
        with self.desk(demo='geo') as web:
            web('sample',form,403)
            self.assertEqual(json.loads(web('export'))['total'],0)
        with self.desk('--allow-review','--selection-basis','synthetic') as web:
            token=Download(web('?panel=selection'),'select').hidden['csrf']
            web('sample',dict(form,csrf=token),403)
            self.assertNotIn(b'action="./sample"',web())
            self.assertEqual(json.loads(web('export'))['total'],0)

    def test_desk_selection_and_bulk_review(self):
        with self.desk('--selection-basis','synthetic','--allow-review','--allow-export') as web:
            field=web('?panel=selection').decode().split('name="csrf" value="')[1].split('"')[0]
            entry=dict(csrf=field,allowed='yes',platform='fixture',text='GEO quote\r\nextra',
                       region='CA',url='https://example.invalid/selected')
            web('select',entry)
            web('select',entry)
            web('select',dict(entry,url='https://example.invalid/second',region='SG'))
            self.assertEqual(json.loads(web('export'))['total'],2)
            self.assertIn(b'GEO quote\nextra',web('?id=1'))
            for invalid in ('+1',' 1','01','１','0_1'):
                web('review',dict(csrf=field,ids=invalid,expected='pending',status='approved'),400)
            web('review',dict(csrf=field,ids=[1,2],expected='pending',status='approved',note=''))
            page=json.loads(web('export?status=approved&limit=1&offset=1'))
            self.assertEqual(len(page['items']),1)
            self.assertEqual(page['total'],2)
            for lang in ('zh','en','ko'):
                preview=Download(web('?panel=approved_export&status=approved&limit=1&offset=1&ui='+lang))
                self.assertEqual(json.loads(preview.hidden['filters']),{})
                result=json.loads(web('approved',dict(preview.hidden,format='json')))
                self.assertEqual([i['id'] for i in result['items']],[1,2])
                self.assertEqual(preview.hidden['expected'],result['items_sha256'])
            tools,details=self.call([], [('task_info',{}), ('export_approved',{})])
            self.assertEqual(len(tools),4)
            self.assertEqual(details[0]['counts']['approved'],2)
            self.assertEqual(details[1],-32602)
        self.assertEqual(self.run_cli('export','sales','--region','CA')['total'],1)

    def test_private_non_replacing_files_and_receipts(self):
        self.seed()
        self.run_cli('review','sales','approved','4')
        store=self.state/'local.sqlite'
        original=store.read_bytes()
        dest=self.base/'queue.json'
        link=self.base/'link.json'
        link.symlink_to(dest)
        self.run_cli('export','sales','--output',str(link),error='export_exists')
        self.assertFalse(dest.exists())
        receipt=self.run_cli('export','sales','--output',str(dest))
        self.assertEqual(receipt['sha256'],hashlib.sha256(dest.read_bytes()).hexdigest())
        self.assertEqual(receipt['bytes'],dest.stat().st_size)
        self.assertEqual(receipt['total'],1)
        self.assertEqual(testenv.mode(dest),0o600)
        self.run_cli('export','sales','--output',str(dest),error='export_exists')
        self.assertEqual(self.run_cli('export','sales',raw=True),dest.read_bytes())
        self.run_cli('export','sales','--output',str(self.base/'bad.csv'),error='export_extension')
        folder=self.base/'untrusted'
        testenv.mkdir(folder)
        testenv.share(folder)
        self.run_cli('export','sales','--output',str(folder/'insecure.json'),error='private_state_required')
        self.assertEqual(list(folder.iterdir()),[])
        alias=self.base/'aliased'
        alias.symlink_to(self.state,target_is_directory=True)
        self.run_cli('export','sales','--output',str(alias/'new.json'),error='private_state_required')
        self.assertEqual(list(self.state.iterdir()),[store])
        self.assertEqual(store.read_bytes(),original)

    def test_exclusive_file_publication(self):
        dest=self.base/'review.csv'
        def other_writer(source,target):
            target.write_bytes(b'previous output')
            raise FileExistsError
        with patch('storage.os.link',side_effect=other_writer), self.assertRaisesRegex(core.Problem,'export_exists'):
            storage.save_export(dest,'csv',b'replacement')
        self.assertEqual(dest.read_bytes(),b'previous output')
        self.assertFalse(list(self.base.glob('.export-*')))
        with patch('storage.os.fsync',side_effect=OSError), self.assertRaises(OSError):
            storage.save_export(self.base/'new.json','json',b'{}')
        self.assertFalse((self.base/'new.json').exists())
        self.assertFalse(list(self.base.glob('.export-*')))

    def test_export_request_denials(self):
        self.seed()
        self.run_cli('review','sales','approved','4')
        with self.desk() as web:
            self.assertNotIn(b'panel=approved_export',web('?status=approved'))
            web('?status=approved&panel=approved_export',code=400)
            web('approved',dict(csrf='unused'),403)
        with self.desk('--allow-export') as web:
            for status in ('pending','rejected',''):
                web('?status='+status+'&panel=approved_export',code=400)
            web('approved',code=404)
            form=Download(web('?status=approved&panel=approved_export')).hidden
            base=dict(form, format='csv')
            web('approved',base,403,origin='https://example.invalid')
            web('approved',dict(base,csrf='wrong'),403)
            web('approved',dict(base,expected='wrong'),409)
            for extra in [dict(filters='{"status":"pending"}'),dict(filters='{"region":"SG","region":"CA"}'),
                          dict(filters='{"region":null}'),dict(filters='[]'),dict(filters='{"after_id":false}'),
                          dict(format='../../foo'),dict(ids='4'),dict(format=['csv','json']),dict(path='out.csv')]:
                web('approved',dict(base,**extra),400)
            self.assertEqual(len(rows(web('approved',base))),1)
        self.assertFalse((self.base/'out.csv').exists())

    def test_missing_state_and_empty_export(self):
        self.run_cli('export','missing',error='unknown_task')
        self.assertEqual(self.run_cli('export','sales')['items'],[])
        header=self.run_cli('export','sales','--format','csv',raw=True)
        self.assertEqual(rows(header),[])
        self.assertEqual(next(csv.reader([header.decode('utf-8')])),list(exports.COLUMNS))
        self.run_cli('export','sales','--minimum','101',error='invalid_range')
        self.run_cli('export','sales','--query','   ',error='invalid_filter')
        self.run_cli('export','sales','--since','2026-05-01T10:09:57.1234567Z',error='invalid_time')

    def test_desk_escapes_active_filter_and_redacts_input(self):
        item=dict(SAMPLE, text='GEO quote <outside> test', alias='demo "quoted"')
        self.run_cli('import','sales','-','--basis','synthetic',data=json.dumps(item).encode())
        self.run_cli('review','sales','approved','1')
        with self.desk('--allow-export') as web:
            query=dict(status='approved',panel='approved_export',query='<outside>',alias='"quoted"')
            page=web('?'+urlencode(query))
            self.assertNotIn(b'<outside>',page)
            self.assertIn(b'&lt;outside&gt;',page)
            form=Download(page)
            data=json.loads(web('approved',dict(form.hidden,format='json')))
            self.assertEqual(data['total'],1)
            self.assertNotIn('alias',data['items'][0])
            self.assertEqual(data['items'][0]['excerpt'],item['text'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
