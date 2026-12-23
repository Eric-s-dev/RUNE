"""Offline company-intake regression tests using only invented organizations."""
from pathlib import Path
from tempfile import TemporaryDirectory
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


if __name__=='__main__':
    unittest.main()
