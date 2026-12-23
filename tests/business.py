"""Offline company-intake regression tests using only invented organizations."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
sys.path.insert(0,str(ROOT/'app'))
import core
import ledger
import sheets

# Invented identifiers with valid GB 32100 check digits.
CODE = '91300000TEQT00001'
OTHER = '91300000TEQT00002'
ALPHABET = '0123456789ABCDEFGHJKLMNPQRTUWXY'


def valid_code(prefix):
    weights = (1,3,9,27,19,26,16,17,20,29,25,13,8,24,10,30,28)
    return prefix+ALPHABET[-sum(ALPHABET.index(c)*w for c,w in zip(prefix,weights))%31]


class Input(unittest.TestCase):
    def test_headers_and_private_cells(self):
        import business_input
        raw = ('기업명,地区,industry,经营范围,설립일,官网,联系电话,contact email,x-secret@example.invalid\n'
               'Fictional Kiln,Busan,Ceramics,Testing fixture,2020-02-29,https://kiln.example.invalid,'
               '010-0000-0000,private@example.invalid,discard\n'
               'Other Kiln,Seoul,Ceramics,note leak(at)example(dot)invalid,,,,,\n').encode()
        rows, ignored = business_input.parse(raw,'csv')
        self.assertEqual(ignored,[{'column':7,'reason':'private_column'},
                                  {'column':8,'reason':'private_column'},
                                  {'column':9,'reason':'unsupported_column'}])
        self.assertEqual(rows[0],dict(row=2,fields=dict(name='Fictional Kiln',region='Busan',
            industry='Ceramics',scope='Testing fixture',founded='2020-02-29',website='https://kiln.example.invalid')))
        self.assertEqual(rows[1],dict(row=3,reason='sensitive_or_markup',field='scope'))
        self.assertNotIn('example(dot)',str(rows))

    def test_invalid_sheets_and_cells(self):
        import business_input
        for raw, fmt, err in [
            (b'', 'csv','size_limit'),
            (b'company,name\nA,B', 'csv','ambiguous_company_header'),
            (b'company,,industry\nA,,B', 'csv','invalid_sheet_header'),
            (b'id,phone,message\na,b,c','csv','wrong_company_sheet'),
            (b'industry\nCeramics','csv','company_name_required'),
            (b'company,campaign_name,phone\nA,B,C','csv','wrong_company_sheet'),
            (b'company,RUNE v2.123\nA,B','csv','wrong_company_sheet'),
            (b'company,industry\nA,"unclosed','csv','invalid_csv'),
            (b'company\n'+b'Kiln\n'*5001,'csv','company_row_limit'),
        ]:
            with self.subTest(err=err), self.assertRaisesRegex(core.Problem,err):
                business_input.parse(raw,fmt)
        rows,_ = business_input.parse(
            ('company\tcredit_code\tregion\nBlank\t\t=8+9\nOther\t123\t\n'
             f'Kiln\t{valid_code(CODE).lower()}\tNorth\n\t\t\n').encode(),'tsv')
        self.assertEqual([r.get('reason') for r in rows],['unsafe_cell','invalid_credit_code',None,'blank_row'])
        self.assertEqual(rows[2]['fields']['credit_code'],valid_code(CODE))
        payload = sheets.write([['company','industry'],['Kiln','Ceramics']])
        self.assertEqual(business_input.parse(payload,'xlsx')[0][0]['fields']['name'],'Kiln')
        import io, zipfile
        out = io.BytesIO()
        with zipfile.ZipFile(io.BytesIO(payload)) as src, zipfile.ZipFile(out,'w') as dest:
            for name in src.namelist():
                member = src.read(name)
                if name == 'xl/worksheets/sheet1.xml':
                    member = member.replace(b'<c r="B2" t="inlineStr"><is><t xml:space="preserve">Ceramics</t></is></c>',
                                            b'<c r="B2"><f>2+2</f><v>4</v></c>')
                    self.assertIn(b'<f>',member)
                dest.writestr(name,member)
        with self.assertRaisesRegex(core.Problem,'xlsx_formula'):
            business_input.parse(out.getvalue(),'xlsx')

class Registry(unittest.TestCase):
    def setUp(self):
        self.db = core.database(':memory:')
        self.addCleanup(self.db.close)
        ledger.bind(self.db,'operator','cli')
        cfg = core.task_config(core.decode((ROOT/'profiles.json').read_text('utf-8')),'logistics')
        for task in ('sales','other'):
            core.create(self.db,task,cfg)

    @staticmethod
    def sheet(*rows):
        return ('source_id,company,credit_code,region,industry,business_scope,email\n'+'\n'.join(rows)).encode()

    def preview(self,raw,source='one',task='sales'):
        import business
        return business.process(self.db,task,source,'synthetic reference',raw,'csv')

    def apply(self,raw,source='one',task='sales'):
        import business
        plan = self.preview(raw,source,task)
        return business.process(self.db,task,source,'synthetic reference',raw,'csv',
                                expected=plan['plan_id'],confirm=True)

    def test_cross_source_replay_and_conflicts(self):
        import business
        code, other = map(valid_code,(CODE,OTHER))
        first = self.sheet(f'a,Example Kiln,{code},North,,,test@example.invalid',
                           f'b,Example Kiln,{other},South,,,')
        self.assertEqual([row['outcome'] for row in self.apply(first)['rows']],['new','new'])
        newer = self.sheet(f'c,Example Kiln,{code.lower()},West,Ceramics,Safe scope,',
                           f'd,Wrong name,{code},East,Wrong,Untrusted,',
                           'e,Example Kiln,,North,,,','f,Bad,000,East,,,')
        result = self.apply(newer,'two')
        self.assertEqual([entry['outcome'] for entry in result['rows']],
                         ['conflict','conflict','conflict','invalid'])
        self.assertEqual([entry['outcome'] for entry in self.apply(newer,'two')['rows']],
                         ['duplicate','duplicate','conflict','invalid'])
        item = business.show(self.db,'sales',1)
        self.assertEqual(item['fields'],dict(name='Example Kiln',credit_code=code,region='North',industry='Ceramics',
                                             scope='Safe scope'))
        self.assertEqual([(row['source'],row['source_id']) for row in item['sources']],
                         [('one','a'),('two','c'),('two','d')])
        self.assertEqual(item['sources'][-1]['issue'],'same_code_different_name')
        self.assertNotIn('test@example.invalid',' '.join(self.db.iterdump()))
        self.assertEqual(business.list_companies(self.db,'sales',query='example kiln')['total'],2)
        self.assertEqual(business.list_companies(self.db,'other')['total'],0)
        self.assertEqual(self.apply(first,'one','other')['counts']['new'],2)
        self.assertEqual(core.details(self.db,'sales')['total'],0)

    def test_complete_numeric_credit_code_search(self):
        import business, mcp
        code = '919999990123456703'
        self.apply(self.sheet(f'a,Fictional Numeric Company,{code},North,,,'))
        self.assertEqual(business.list_companies(self.db,'sales',query=code)['total'],1)
        self.assertEqual(mcp.Server(self.db,'sales').invoke('list_items',dict(platform='company',query=code))['total'],1)
        for needle in (code[:-1]+'4','010-0000-0000','fake@example.invalid'):
            with self.subTest(needle=needle), self.assertRaisesRegex(core.Problem,'sensitive_or_markup'):
                business.list_companies(self.db,'sales',query=needle)

    def test_updates_staleness_and_rollback(self):
        import business
        raw = self.sheet('a,Silent Kiln,,North,,,')
        p = self.preview(raw)
        self.assertFalse(ledger.exists(self.db,'business_companies'))
        for changed in (self.sheet('a,Silent Kiln,,South,,,'),raw):
            if raw==changed:
                core.ingest(self.db,'sales',[dict(platform='manual',source_id='report',
                                                text='freight quote')],'json','synthetic')
            with self.assertRaisesRegex(core.Problem,'plan_changed'):
                business.process(self.db,'sales','one','synthetic reference',changed,'csv',
                                 expected=p['plan_id'],confirm=True)
        p = self.preview(raw)
        from unittest.mock import patch
        log = ledger.log
        def fail(db,task,action,**kw):
            if action=='business_import':
                raise RuntimeError('synthetic rollback')
            log(db,task,action,**kw)
        with patch.object(ledger,'log',fail), self.assertRaisesRegex(RuntimeError,'synthetic rollback'):
            business.process(self.db,'sales','one','synthetic reference',raw,'csv',
                             expected=p['plan_id'],confirm=True)
        self.assertFalse(ledger.exists(self.db,'business_companies'))
        self.assertEqual(core.details(self.db,'sales')['total'],1)
        self.apply(raw)
        enrich = self.sheet(f'a,Silent Kiln,{valid_code(CODE)},North,Ceramics,,')
        self.assertEqual(self.apply(enrich)['rows'][0]['outcome'],'update')
        self.assertEqual(business.list_companies(self.db,'sales')['total'],1)
        self.assertEqual(business.show(self.db,'sales',2)['fields']['industry'],'Ceramics')

    def test_review_follow_export_revoke_and_purge(self):
        import business, exports, follow, lifecycle, performance
        raw = self.sheet(f'a,Quiet Kiln,{valid_code(CODE)},North,Ceramics,,')
        self.apply(raw)
        core.review(self.db,'sales',[1],'approved')
        follow.save(self.db,'sales',[dict(id=1,status='interested',expected=0,note='Requested local review')])
        self.assertEqual(business.show(self.db,'sales',1)['follow']['status'],'interested')
        self.assertEqual(performance.summary(self.db,'sales')['total'],0)
        self.assertEqual(len(exports.approved(self.db,'sales',dict(platform='company'))['items']),1)
        self.assertEqual(len(exports.approved(self.db,'sales',{})['items']),0)
        p = business.withdraw(self.db,'sales',1)
        business.withdraw(self.db,'sales',1,expected=p['plan_id'],confirm=True)
        self.assertEqual(business.list_companies(self.db,'sales')['total'],0)
        self.assertEqual(core.search(self.db,'sales',platform='company')['total'],0)
        with self.assertRaisesRegex(core.Problem,'not_found'):
            business.show(self.db,'sales',1)
        p = lifecycle.purge(self.db,'sales','withdrawn')
        self.assertEqual(p['would_erase'],1)
        lifecycle.purge(self.db,'sales','withdrawn',expected=p['plan_id'],confirm=True)
        self.assertNotIn('Quiet Kiln',' '.join(self.db.iterdump()))
        self.assertEqual(self.apply(raw,'third')['rows'][0]['reason'],'unavailable_company')
        p = lifecycle.delete_task(self.db,'sales')
        with self.assertRaisesRegex(core.Problem,'confirm_holds_required'):
            lifecycle.delete_task(self.db,'sales',expected=p['plan_id'],confirm=True)
        lifecycle.delete_task(self.db,'sales',expected=p['plan_id'],confirm=True,confirm_holds=True)
        self.assertIsNone(self.db.execute('PRAGMA foreign_key_check').fetchone())

    def test_company_scope_matches_review_queues_batches_and_exports(self):
        import business, business_target as target, exports, views
        db = self.db
        ordinary = dict(platform='company',source_id='ordinary',text='freight quote')
        core.ingest(db,'sales',[ordinary],'json','synthetic')
        self.apply(self.sheet('a,Quiet Kiln,,North,Ceramics,,'))
        self.assertEqual(business.list_companies(db,'sales')['total'],1)
        self.assertEqual([i['id'] for i in core.search(db,'sales',platform='company')['items']],[2])
        self.assertEqual([i['id'] for i in core.search(db,'sales')['items']],[1])
        core.review(db,'sales',[1,2],'approved')
        plain = exports.approved(db,'sales',{})
        self.assertEqual([i['id'] for i in plain['items']],[1])
        self.assertNotIn('match_score',plain['items'][0])
        unscored = exports.approved(db,'sales',{'platform':'company'})
        self.assertEqual([i['id'] for i in unscored['items']],[2])
        self.assertEqual(unscored['items'][0]['record_type'],'company')
        self.assertEqual(unscored['items'][0]['match_status'],'unscored')
        self.assertIsNone(unscored['items'][0]['match_score'])
        spec = dict(prefer=dict(region=dict(values=['North'],weight=100)),exclude={})
        plan = target.change(db,'sales',spec,as_of='2025-03-01')
        target.change(db,'sales',spec,as_of=plan['as_of'],expected=plan['plan_id'],confirm=True)
        page = views.render(db,'sales',dict(platform='company',ui='en',id='2'),'token','',True)[0]
        self.assertIn('Target match · 100 / 100',page)
        self.assertIn('Company prospecting',page)
        regular = exports.new_batch(db,'sales')
        companies = exports.new_batch(db,'sales',company=True)
        self.assertEqual([i['id'] for i in regular['items']],[1])
        self.assertEqual([i['id'] for i in companies['items']],[2])
        self.assertEqual(companies['items'][0]['match_score'],100)
        self.assertEqual(companies['items'][0]['purchase_intent_score'],0)
        self.assertEqual([r['batch'] for r in exports.batches(db,'sales',company=True)],[companies['batch']])
        self.assertEqual([r['batch'] for r in exports.batches(db,'sales')],[regular['batch']])
        with self.assertRaisesRegex(core.Problem,'not_found'):
            exports.replay(db,'sales',companies['batch'])
        replay = exports.replay(db,'sales',companies['batch'],company=True)
        self.assertEqual(replay['items'][0]['match_score'],100)
        self.assertIn(b'"match_score"',exports.serialize(replay,'csv'))

    def test_expiry_and_mcp_grants(self):
        import business, lifecycle, mcp
        raw = self.sheet(f'a,Quiet Kiln,{valid_code(CODE)},North,Ceramics,,')
        self.apply(raw)
        session = mcp.Server(self.db,'sales',writable=True,allow_assess=True,allow_follow=True)
        ledger.bind(self.db,None,'mcp')
        self.assertNotIn('business_import',session.tools)
        found = session.invoke('item',dict(id=1))
        self.assertEqual(found['company']['fields']['industry'],'Ceramics')
        self.assertNotIn('synthetic reference',core.dumps(found))
        for tool,args in (
                ('review',dict(id=1,status='approved',expected='pending')),
                ('assess',dict(items=[dict(id=1,category='customer',reason='Qualified',expected=0)])),
                ('follow',dict(items=[dict(id=1,status='contacted',expected=0)]))):
            with self.subTest(tool=tool), self.assertRaisesRegex(core.Problem,'local_operator_required'):
                session.invoke(tool,args)
        ledger.bind(self.db,'operator','cli')
        p = lifecycle.retention(self.db,'sales',days=1)
        lifecycle.retention(self.db,'sales',days=1,expected=p['plan_id'])
        with self.db:
            self.db.execute("UPDATE leads SET observed='2000-01-01T00:00:00.000000+00:00'")
        self.assertEqual(business.list_companies(self.db,'sales')['total'],0)
        self.assertEqual(self.apply(raw)['rows'][0]['reason'],'unavailable_company')
        p = lifecycle.purge(self.db,'sales','expired')
        lifecycle.purge(self.db,'sales','expired',expected=p['plan_id'],confirm=True)
        self.assertIsNone(self.db.execute('SELECT 1 FROM business_sources').fetchone())
        self.assertEqual(self.apply(raw)['rows'][0]['reason'],'unavailable_company')


class Command(unittest.TestCase):
    def test_cli_legacy_staleness_and_snapshot(self):
        import subprocess
        with testenv.TemporaryDirectory() as tmp:
            root = Path(tmp)
            store = root/'state'
            sheet = root/'companies.tsv'
            sheet.write_text('company\tregion\tcredit_code\nExample Kiln\tNorth\t919999990123456703\n',encoding='utf-8')
            def invoke(*args, state=store, error=None):
                call = subprocess.run([sys.executable,'-I','-S','-B',str(ROOT/'run.py'),
                                       '--state',str(state),*args],capture_output=True,encoding='utf-8')
                if error:
                    self.assertEqual(call.returncode,2,call.stderr)
                    self.assertEqual(core.decode(call.stderr)['error'],error)
                    return
                self.assertEqual(call.returncode,0,call.stderr)
                return core.decode(call.stdout)
            invoke('create','sales','logistics')
            old = (store/'local.sqlite').read_bytes()
            self.assertEqual(invoke('business-list','sales')['total'],0)
            args = ('business-import','sales',str(sheet),'--source','directory','--basis','synthetic')
            plan = invoke(*args)['plan_id']
            self.assertEqual((store/'local.sqlite').read_bytes(),old)
            invoke(*args,'--apply',plan,error='confirm_business_required')
            self.assertTrue(invoke(*args,'--apply',plan,'--confirm')['applied'])
            invoke(*args,'--apply',plan,'--confirm',error='plan_changed')
            self.assertEqual(invoke('business-show','sales','1')['fields']['region'],'North')
            self.assertEqual(invoke('business-list','sales','--query','919999990123456703')['total'],1)
            invoke('business-list','sales','--query','010-0000-0000',error='sensitive_or_markup')
            backup = root/'backup'
            import portable
            portable.mkdir(backup)
            invoke('snapshot',str(backup))
            self.assertEqual(invoke('business-show','sales','1',state=backup)['source_total'],1)

    def test_first_launch_keeps_old_ad_source_codes(self):
        from contextlib import redirect_stderr
        from io import StringIO
        from types import SimpleNamespace
        from unittest.mock import patch
        import workbench
        with testenv.TemporaryDirectory() as tmp:
            for number,source in enumerate(('shop','ads','business','/business')):
                with self.subTest(source=source):
                    args = SimpleNamespace(task='sales',companies=False,ads=False)
                    with patch.object(workbench.permissions,'user_state',return_value=Path(tmp)/str(number)), \
                            patch.object(workbench,'prompt',side_effect=[source,'synthetic']) as prompt, \
                            redirect_stderr(StringIO()):
                        result = workbench.launch(args,lambda a:(a.companies,getattr(a,'source',None),a.basis),
                                                  lambda:'geo')
                    if source=='/business':
                        self.assertEqual(result,(True,None,None))
                        self.assertEqual(prompt.call_count,1)
                    else:
                        self.assertEqual(result,(False,source,'synthetic'))
                        self.assertEqual(prompt.call_count,2)

    def test_cli_profile_preview_confirmation(self):
        import subprocess
        with testenv.TemporaryDirectory() as tmp:
            command = [sys.executable,'-I','-S','-B',str(ROOT/'run.py'),'--state',str(Path(tmp)/'state')]
            def cli(*args, status=0):
                run = subprocess.run(command+list(args),capture_output=True,encoding='utf-8')
                self.assertEqual(run.returncode,status,run.stderr)
                return core.decode(run.stdout if status==0 else run.stderr)
            cli('create','sales','geo')
            path = Path(tmp)/'target.json'
            path.write_text('{"prefer":{"region":{"values":["North"],"weight":100}},"exclude":{}}',encoding='utf-8')
            self.assertIsNone(cli('business-target','sales')['target'])
            args = ('business-target','sales',str(path),'--as-of','2025-03-01')
            plan = cli(*args)['plan_id']
            self.assertEqual(cli(*args,'--apply',plan,status=2)['error'],'confirm_business_required')
            self.assertTrue(cli(*args,'--apply',plan,'--confirm')['applied'])
            self.assertEqual(cli('business-target','sales')['target']['version'],1)
            cli('business-target','sales',str(path),'--as-of','2025-03-02')
            self.assertEqual(cli('business-target','sales')['target']['as_of'],'2025-03-01')


class Desk(unittest.TestCase):
    def setUp(self):
        import subprocess
        from urllib.parse import urlsplit
        temp = testenv.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.state = Path(temp.name)/'state'
        self.command = [sys.executable,'-I','-S','-B',str(ROOT/'run.py'),'--state',str(self.state)]
        subprocess.run(self.command+['create','sales','logistics'],check=True,capture_output=True)
        process = subprocess.Popen(self.command+['desk','sales','--allow-company','--allow-review','--allow-export','--allow-delete'],
                                   stderr=subprocess.PIPE,stdout=subprocess.PIPE,encoding='utf-8')
        def close():
            process.kill()
            process.communicate(timeout=10)
        self.addCleanup(close)
        from concurrent.futures import ThreadPoolExecutor
        with ThreadPoolExecutor(max_workers=1) as pool:
            pending = pool.submit(process.stderr.readline)
            try:
                address = urlsplit(pending.result(timeout=10).strip())
            except TimeoutError:
                process.kill()
                raise
        self.assertEqual(address.scheme,'http',process.stderr.read() if process.poll() is not None else '')
        self.host,self.prefix = address.netloc,address.path.rsplit('/',1)[0]
        self.entry = address.path.rsplit('/',1)[-1]

    def request(self,path,fields=None,upload=None,origin=None):
        from http.client import HTTPConnection
        from urllib.parse import urlencode
        headers = {}
        body = None
        if fields is not None:
            headers['Origin'] = origin or 'http://'+self.host
            if upload is None:
                headers['Content-Type'] = 'application/x-www-form-urlencoded'
                body = urlencode(fields)
            else:
                boundary = 'CompanyTestBoundary'
                headers['Content-Type'] = 'multipart/form-data; boundary='+boundary
                parts = [f'--{boundary}\r\nContent-Disposition: form-data; name="{key}"\r\n\r\n{value}\r\n'.encode('utf-8')
                         for key,value in fields.items()]
                name,raw = upload
                parts.extend([f'--{boundary}\r\nContent-Disposition: form-data; name="upload"; filename="{name}"\r\n'
                              'Content-Type: application/octet-stream\r\n\r\n'.encode('utf-8'),
                              raw,f'\r\n--{boundary}--\r\n'.encode()])
                body = b''.join(parts)
        conn = HTTPConnection(self.host,timeout=6)
        try:
            conn.request('POST' if fields is not None else 'GET',self.prefix+'/'+path,body,headers)
            reply = conn.getresponse()
            return reply.status,reply.read().decode('utf-8')
        finally:
            conn.close()

    @staticmethod
    def hidden(html, name):
        import re
        return re.search(f'name="{name}" value="([^"]+)"',html)[1]

    def test_withdrawn_company_task_requires_hold_acknowledgement_in_three_languages(self):
        import subprocess
        _,landing = self.request('business?ui=en')
        token = self.hidden(landing,'csrf')
        raw = ('companies.csv',b'company,credit_code\nSynthetic Kiln,919999990123456703\n')
        for source in ('one','two'):
            fields = dict(csrf=token,ui='en',source=source,basis='synthetic')
            status,preview = self.request('business-import',fields,raw)
            self.assertEqual(status,200)
            confirm = dict(csrf=token,ui='en',plan=self.hidden(preview,'plan'),confirm='yes')
            self.assertEqual(self.request('business-apply',confirm,raw)[0],200)
        status,preview = self.request('delete-task',dict(csrf=token,ui='en'))
        self.assertEqual(status,200)
        self.assertNotIn('name="holds"',preview)
        status,withdrawal = self.request('business-withdraw',dict(csrf=token,ui='en',id='1'))
        self.assertEqual(status,200)
        confirm = dict(csrf=token,ui='en',id='1',plan=self.hidden(withdrawal,'plan'),confirm='yes')
        self.assertEqual(self.request('business-withdraw',confirm)[0],200)
        for ui,warning in (('zh','含 3 条'),('en','3 refusal'),('ko','차단 3건')):
            status,preview = self.request('delete-task',dict(csrf=token,ui=ui))
            self.assertEqual(status,200)
            self.assertIn('name="holds" value="yes"',preview)
            self.assertIn(warning,preview)
        confirm = dict(csrf=token,ui='en',confirm='yes',plan_id=self.hidden(preview,'plan_id'))
        self.assertEqual(self.request('delete-task',confirm)[0],400)
        saved = subprocess.run(self.command+['tasks'],check=True,capture_output=True,encoding='utf-8')
        self.assertEqual(core.decode(saved.stdout),['sales'])
        self.assertEqual(self.request('delete-task',dict(confirm,holds='yes'))[0],200)
        ended = subprocess.run(self.command+['tasks'],check=True,capture_output=True,encoding='utf-8')
        self.assertEqual(core.decode(ended.stdout),[])

    @unittest.skipUnless(sys.platform=='darwin' and Path('/usr/bin/osascript').is_file(),'macOS WebKit only')
    def test_webkit_drag_confirm_and_narrow_profile(self):
        import subprocess
        url = 'http://'+self.host+self.prefix+'/business'
        run = subprocess.run(['/usr/bin/osascript','-l','JavaScript',str(ROOT/'tests/loopback.js'),'company'],
                             input=url,encoding='utf-8',capture_output=True,timeout=45)
        self.assertEqual(run.returncode,0,run.stderr)
        self.assertEqual(run.stdout.strip(),'company imported')

    def test_http_target_preview_confirmation_and_match_filters(self):
        import subprocess
        status,workbench = self.request('business?ui=en&panel=target')
        self.assertEqual(status,200)
        self.assertIn('Target customer profile',workbench)
        token = self.hidden(workbench,'csrf')
        fields = dict(csrf=token,ui='en',asof='2025-03-01',prefer_region='North',weight_region='70',
                      prefer_website='yes',weight_website='30')
        status,preview = self.request('business-target-preview',fields)
        self.assertEqual(status,200)
        self.assertIn('Profile impact',preview)
        confirm = dict(csrf=token,ui='en',plan=self.hidden(preview,'plan'),confirm='yes')
        status,result = self.request('business-target-apply',confirm)
        self.assertEqual(status,200)
        self.assertIn('Profile saved',result)
        output = subprocess.run(self.command+['business-target','sales'],capture_output=True,
                                encoding='utf-8',check=True)
        self.assertEqual(core.decode(output.stdout)['target']['version'],1)
        _,preview = self.request('business-import',dict(csrf=token,ui='en',source='fixture',basis='synthetic'),
                                 ('fixture.csv',b'company,region,website\nKiln,North,https://kiln.example.invalid\n'))
        confirm['plan'] = self.hidden(preview,'plan')
        status,_ = self.request('business-apply',confirm,
                                ('fixture.csv',b'company,region,website\nKiln,North,https://kiln.example.invalid\n'))
        self.assertEqual(status,200)
        status,listing = self.request('business?ui=en&minimum=100&order=match&eligibility=eligible')
        self.assertEqual(status,200)
        self.assertIn('Kiln',listing)
        detail = self.request('business?ui=en&id=1')[1]
        self.assertIn('Target match',detail)
        self.assertIn('100 / 100',detail)
        self.assertIn('Pending',detail)
        self.assertIn('Matched',detail)
        status,preview = self.request('business-target-preview',dict(fields,weight_region='65'))
        self.assertEqual(status,200)
        self.assertIn('Kiln',preview)
        confirm['plan'] = self.hidden(preview,'plan')
        ordinary = core.dumps([dict(platform='company',source_id='ordinary',text='freight quote')])
        subprocess.run(self.command+['import','sales','-','--basis','synthetic'],input=ordinary,
                       encoding='utf-8',check=True,capture_output=True)
        subprocess.run(self.command+['review','sales','approved','1','2'],check=True,capture_output=True)
        self.assertEqual(self.request('business-target-apply',confirm)[0],409)
        meta = {'io.modelcontextprotocol/protocolVersion':'2026-07-28','io.modelcontextprotocol/clientCapabilities':{}}
        query = dict(jsonrpc='2.0',id=1,method='tools/call',params=dict(_meta=meta,name='item',arguments=dict(id=1)))
        output = subprocess.run(self.command+['mcp','sales'],input=core.dumps(query)+'\n',
                                capture_output=True,encoding='utf-8',check=True)
        result = core.decode(core.decode(output.stdout)['result']['content'][0]['text'])
        self.assertEqual(result['company']['match']['score'],100)
        self.assertEqual(result['score'],0)
        self.assertNotIn('basis',result)
        from html import unescape
        company = self.request('?ui=en&platform=company&id=1&status=approved')[1]
        self.assertIn('Target match · 100 / 100',company)
        self.assertIn('Purchase intent score · 0',company)
        self.assertNotIn('freight quote',company)
        follow = dict(csrf=token,ui='en',queue=unescape(self.hidden(company,'queue')),ids='1:0',status='interested')
        self.assertEqual(self.request('follow',follow)[0],200)
        status,dialog = self.request('?ui=en&platform=company&status=approved&panel=approved_export')
        self.assertEqual(status,200)
        export = dict(csrf=token,ui='en',filters=unescape(self.hidden(dialog,'filters')),
                      expected=self.hidden(dialog,'expected'),format='json')
        status,raw = self.request('approved',export)
        self.assertEqual(status,200)
        self.assertEqual([(i['id'],i['match_score']) for i in core.decode(raw)['items']],[(1,100)])
        status,receipt = self.request('new',dict(csrf=token,ui='en',platform='company'))
        self.assertEqual(status,200)
        batch_id = self.hidden(receipt,'batch')
        status,raw = self.request('batch',dict(csrf=token,ui='en',batch=batch_id,format='csv',platform='company'))
        self.assertEqual(status,200)
        self.assertIn('"match_score"',raw)
        self.assertNotIn('freight quote',raw)
        cli = subprocess.run(self.command+['export','sales','--batch',batch_id,'--platform','company'],
                             capture_output=True,encoding='utf-8',check=True)
        item, = core.decode(cli.stdout)['items']
        self.assertEqual((item['match_score'],item['follow']),(100,'interested'))
        ordinary = subprocess.run(self.command+['export','sales'],capture_output=True,encoding='utf-8',check=True)
        item, = core.decode(ordinary.stdout)['items']
        self.assertEqual(item['id'],2)
        self.assertNotIn('match_score',item)


    def test_http_upload_confirmation_and_review(self):
        self.assertEqual(self.entry,'business')
        status,landing = self.request('business?ui=en')
        self.assertEqual(status,200)
        self.assertIn('Company prospecting',landing)
        self.assertIn('Drag a sheet',landing)
        token = self.hidden(landing,'csrf')
        fields = dict(csrf=token,ui='en',source='catalog',basis='Synthetic directory')
        sheet = ('fake.xlsx',sheets.write([['회사명','지역','credit_code','email'],['Example Board','Busan','919999990123456703','fake@example.invalid']]))
        self.assertEqual(self.request('business-import',fields,sheet,origin='http://example.invalid')[0],403)
        status,preview = self.request('business-import',fields,sheet)
        self.assertEqual(status,200)
        self.assertIn('Example Board',preview)
        self.assertNotIn('fake@example.invalid',preview)
        confirm = dict(csrf=token,ui='en',plan=self.hidden(preview,'plan'),confirm='yes')
        changed = ('fake.xlsx',sheets.write([['회사명','지역'],['Other Board','Busan']]))
        self.assertEqual(self.request('business-apply',confirm,changed)[0],409)
        self.assertNotIn('Other Board',self.request('business?ui=en')[1])
        status,preview = self.request('business-import',fields,sheet)
        self.assertEqual(status,200)
        confirm['plan'] = self.hidden(preview,'plan')
        self.assertEqual(self.request('business-apply',confirm,sheet)[0],200)
        status,dossier = self.request('business?ui=ko&id=1')
        self.assertEqual(status,200)
        self.assertIn('Example Board',dossier)
        self.assertIn('catalog',dossier)
        self.assertIn('platform=company',dossier)
        self.assertIn('Example Board',self.request('business?ui=en&query=919999990123456703')[1])
        status,private = self.request('business?ui=en&query=010-0000-0000')
        self.assertEqual(status,400)
        self.assertNotIn('010-0000-0000',private)
        import subprocess
        modern = {'io.modelcontextprotocol/protocolVersion':'2026-07-28',
                  'io.modelcontextprotocol/clientCapabilities':{}}
        def rpc(needle):
            request = dict(jsonrpc='2.0',id=1,method='tools/call',params=dict(_meta=modern,
                           name='list_items',arguments=dict(platform='company',query=needle)))
            reply = subprocess.run(self.command+['mcp','sales'],input=core.dumps(request)+'\n',
                                   capture_output=True,encoding='utf-8',check=True)
            return core.decode(reply.stdout)['result']
        self.assertEqual(core.decode(rpc('919999990123456703')['content'][0]['text'])['total'],1)
        self.assertTrue(rpc('010-0000-0000')['isError'])
        self.assertEqual(self.request('?ui=en&platform=company&id=1')[0],200)
        review = dict(csrf=token,ui='en',ids=1,expected='pending',status='approved')
        self.assertEqual(self.request('review',review)[0],200)
        status,dossier = self.request('business?ui=en&id=1')
        self.assertEqual(status,200)
        self.assertIn('Approved',dossier)
        self.assertEqual(self.request('?ui=en&platform=company&status=approved&panel=approved_export')[0],200)


class Target(unittest.TestCase):
    def setUp(self):
        import business
        self.db = db = core.database(':memory:')
        self.addCleanup(db.close)
        ledger.bind(db,'local-op','cli')
        cfg = core.task_config(core.decode((ROOT/'profiles.json').read_text('utf-8')),'logistics')
        core.create(db,'sales',cfg)
        core.create(db,'other',cfg)
        core.ingest(db,'sales',[dict(platform='manual',source_id='ordinary',text='freight quote')],'json','synthetic')
        raw = (b'company,region,industry,business_scope,operating_status,founded,website\n'
               b'Quiet Kiln,North,Ceramics,Equipment,Open,2020-02-29,https://kiln.example.invalid\n'
               b'Missing Kiln,North,Ceramics,,Open,,\n'
               b'Closed Kiln,North,Ceramics,Equipment,Closed,2020-02-29,https://closed.example.invalid\n'
               b'Far Kiln,South,Distribution,Storage,Open,2030-02-28,\n')
        p = business.process(db,'sales','directory','synthetic',raw,'csv')
        business.process(db,'sales','directory','synthetic',raw,'csv',expected=p['plan_id'],confirm=True)
        self.spec = dict(prefer=dict(region=dict(values=['North'],weight=40),
                                     industry=dict(values=['ceramics'],weight=20),
                                     age=dict(min=5,max=5,weight=30),website=dict(value=True,weight=10)),
                         exclude=dict(status=dict(values=['closed'])))

    def test_explanations_ages_and_exclusions(self):
        import business_target as target
        spec = target.validate(self.spec)
        fields = dict(region=' North ',industry='Technical Ceramics',status='Open',founded='2020-02-29',
                      website='https://kiln.example.invalid')
        for as_of,score,age in (('2025-02-28',70,4),('2025-03-01',100,5),('2026-02-28',100,5),('2026-03-01',70,6)):
            with self.subTest(as_of=as_of):
                result = target.evaluate(fields,spec,as_of)
                self.assertEqual(result['score'],score)
                self.assertEqual(next(r['actual'] for r in result['preferences'] if r['field']=='age'),age)
        incomplete = target.evaluate(dict(region='north',founded='2025-03-02'),spec,'2025-03-01')
        self.assertEqual(incomplete['score'],40)
        no_site = target.validate(dict(prefer=dict(website=dict(value=False,weight=2)),exclude={}))
        self.assertEqual(target.evaluate({},no_site,'2025-03-01')['score'],0)
        self.assertEqual(target.evaluate(dict(website='none'),no_site,'2025-03-01')['score'],100)
        self.assertEqual([r['state'] for r in incomplete['preferences'] if r['field']!='region'],
                         ['unknown','unknown','unknown'])
        self.assertEqual(target.evaluate(dict(fields,status='Closed'),spec,'2025-03-01')['score'],0)
        for bad in (dict(prefer=dict(age=dict(min=7,max=2,weight=2)),exclude={}),
                    dict(prefer=dict(region=dict(values=['fake@example.invalid'],weight=2)),exclude={}),
                    dict(prefer=dict(website=dict(value='true',weight=2)),exclude={}),
                    dict(prefer=dict(scope=dict(values=['kiln'],weight=True)),exclude={})):
            with self.subTest(bad=bad), self.assertRaises(core.Problem):
                target.validate(bad)

    def test_profile_write_rolls_back_with_audit_failure(self):
        from unittest.mock import patch
        import business_target as target
        preview = target.change(self.db,'sales',self.spec,as_of='2025-03-01')
        with patch.object(ledger,'log',side_effect=RuntimeError('synthetic audit failure')):
            with self.assertRaisesRegex(RuntimeError,'synthetic audit failure'):
                target.change(self.db,'sales',self.spec,as_of=preview['as_of'],
                              expected=preview['plan_id'],confirm=True)
        self.assertIsNone(target.show(self.db,'sales'))
        self.assertFalse(ledger.exists(self.db,'business_targets'))

    def test_preview_save_stale_and_keep_human_state(self):
        import business, business_target as target, follow
        db = self.db
        before = core.get(db,'sales',1)
        p = target.change(db,'sales',self.spec,as_of='2025-03-01')
        self.assertFalse(ledger.exists(db,'business_targets'))
        self.assertEqual((p['total'],p['up'],p['newly_excluded']),(4,2,1))
        core.review(db,'sales',[2],'approved')
        follow.save(db,'sales',[dict(id=2,status='interested',expected=0,note='Requested review')])
        with self.assertRaisesRegex(core.Problem,'plan_changed'):
            target.change(db,'sales',self.spec,as_of='2025-03-01',expected=p['plan_id'],confirm=True)
        def save(spec,day):
            p = target.change(db,'sales',spec,as_of=day)
            return target.change(db,'sales',spec,as_of=day,expected=p['plan_id'],confirm=True)
        self.assertEqual(save(self.spec,'2025-03-01')['version'],1)
        first = business.show(db,'sales',2)
        self.assertEqual(first['follow']['status'],'interested')
        self.assertEqual(first['match']['score'],100)
        self.assertEqual(business.show(db,'sales',3)['match']['score'],60)
        self.assertTrue(business.show(db,'sales',4)['match']['excluded'])
        score_list = business.list_companies(db,'sales',order='match',minimum=50)
        self.assertEqual([v['id'] for v in score_list['items']],[2,3])
        self.assertEqual(target.show(db,'other'),None)
        self.assertEqual(core.get(db,'sales',1),before)
        self.assertEqual(core.get(db,'sales',2)['score'],0)
        older = target.change(db,'sales',self.spec,as_of='2025-02-28')
        replacement = dict(prefer=dict(region=dict(values=['South'],weight=100)),exclude={})
        self.assertEqual(save(replacement,'2025-03-01')['version'],2)
        with self.assertRaisesRegex(core.Problem,'plan_changed'):
            target.change(db,'sales',self.spec,as_of='2025-02-28',expected=older['plan_id'],confirm=True)
        self.assertEqual(business.show(db,'sales',2)['match']['score'],0)
        self.assertEqual(business.show(db,'sales',2)['sources'],first['sources'])
        self.assertEqual(business.show(db,'sales',2)['follow'],first['follow'])
        raw = b'company,region\nNew Storage Co,South\n'
        draft = business.process(db,'sales','invented','synthetic',raw,'csv')
        business.process(db,'sales','invented','synthetic',raw,'csv',expected=draft['plan_id'],confirm=True)
        new = business.show(db,'sales',6)
        self.assertEqual((new['match']['score'],new['status'],new['follow']),(100,'pending',None))


if __name__=='__main__':
    unittest.main()
