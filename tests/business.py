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


if __name__=='__main__':
    unittest.main()
