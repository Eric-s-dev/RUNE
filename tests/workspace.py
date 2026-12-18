"""Synthetic regression cases for contact warnings, workspace stdio and unmatched review."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
import core
import intake
import mcp
import selection
import support

PROFILES = core.decode((ROOT/'profiles.json').read_text(encoding='utf-8'))
DATES = ['ready 2026-05-14 10:00','window 2026.01.05 - 2026.02.10',
         '1200-1500 2000-2500 kg','2028-02-29 12:30','2026-05-01 - 2026-05-30']
PHONES = ['13812345678','138 1234 5678','010-1234-5678','+82 10 1234 5678']


def row(text, ident='a'):
    return dict(platform='local',source_id=ident,text=text)


class Numbers(unittest.TestCase):
    def setUp(self):
        self.db = core.database(':memory:')
        self.addCleanup(self.db.close)
        core.create(self.db,'cargo',core.task_config(PROFILES,'logistics'))

    def test_import_warnings(self):
        rows = [row('freight quote '+s) for s in DATES+PHONES+['PO 4500123456']]
        rows.append(dict(row('freight'),context=PHONES[0]))
        args = self.db,'cargo',rows,'json','test'
        plan = core.checked_import(*args)
        for report in [plan,core.checked_import(*args,expected=plan['plan_id']),
                       core.checked_import(*args,direct=True)]:
            self.assertEqual(report['possible_contact_rows'],list(range(len(DATES)+1,len(rows)+1)))
            self.assertNotIn('138',str(report['possible_contact_rows']))
            self.assertNotIn('4500123456',str(report))

    def test_strict_channels(self):
        def check(s):
            text = 'freight quote '+s
            form = dict(submission_ref='one',permission='allowed',service_request=text)
            case = dict(ticket_ref='one',role='customer',permission='allowed',revision='1',turn='1',message=text)
            args = self.db,'cargo','web','test'
            return [lambda: intake.process(*args,core.dumps(form),'json'),
                    lambda: support.Batch(core.dumps([case]),'json').run(*args),
                    lambda: selection.receive(self.db,'cargo',dict(row(text),url='https://example.invalid/a'),'test')]
        for s in DATES:
            for call in check(s):
                call()
        bad = ['PO 4500123456','2026-02-30 10:00','010-1234-5678 kg']+PHONES
        for phone in PHONES:
            for context in DATES:
                bad.extend([context+' '+phone,phone+' '+context])
        for s in bad:
            for call in check(s):
                with self.subTest(text=s), self.assertRaisesRegex(core.Problem,'sensitive_or_markup'):
                    call()

    def test_readable_status(self):
        result=mcp.Server(self.db,'cargo').call(dict(name='list_items',arguments=dict(status='no')))
        self.assertIn('empty',json.loads(result['content'][0]['text'])['expected'])

if __name__ == "__main__":
    unittest.main()
