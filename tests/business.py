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

if __name__=='__main__':
    unittest.main()
