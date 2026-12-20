"""Local operator only. Join an explicit second upload under the review lock."""
from collections import Counter
import os
from pathlib import Path

import core
from core import require
import intake
import leads
import ledger
import sheets

COLUMNS = ['RUNE status','RUNE score','RUNE follow','RUNE assessment','RUNE reason','RUNE ID','RUNE evidence']
NOTICE = ('Approval grants no permission to contact anyone. The new workbook contains contact '
          'details. Keep it private and delete it when no longer needed.')


def _publish(path,data):
    require(path.suffix.lower()=='.xlsx','export_extension')
    try:
        fd = os.open(path,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError:
        raise core.Problem('export_exists') from None
    with os.fdopen(fd,'wb') as out:
        os.fchmod(fd,0o600)
        out.write(data)
        out.flush()
        os.fsync(fd)


def _join(db,task,source,batch,original,all_rows):
    header = original[0]
    result = [header+COLUMNS]
    skipped = {}
    initialized,_ = core.intake_schema(db)
    known = initialized and db.execute('SELECT 1 FROM intake_log WHERE task=? AND source=? LIMIT 1',
                                       (task,source)).fetchone()
    counts = Counter(row['source_id'] for _,row in batch.rows)
    scope,params = ledger.visible(db,task)
    for n,(state,row),cells in zip(batch.numbers,batch.rows,original[1:]):
        number = n+batch.sheet['header_row']
        ref = row['source_id']
        key = core.digest([task,source,ref])
        reason = None
        if not known:
            reason = 'wrong_source'
        elif state in intake.HOLD or ref in batch.refusals or db.execute(
                'SELECT 1 FROM intake_holds WHERE task=? AND ref=?',(task,key)).fetchone():
            reason = 'withheld'
        elif state!='allowed' or ref in batch.undecided:
            reason = 'unknown'
        elif counts[ref]!=1:
            reason = 'duplicate'
        else:
            matches = db.execute("""SELECT l.id,l.evidence,l.status FROM intake_keys k JOIN leads l
                                    ON k.task=l.task AND k.lead=l.id WHERE k.task=? AND k.ref=?
                                    AND l.origin=? AND l.status!='withheld'"""+scope+' LIMIT 2',
                                 [task,key,'intake:'+source]+params).fetchall()
            if not matches:
                reason = 'unmatched'
            elif len(matches)>1:
                reason = 'duplicate'
            elif matches[0]['status']=='rejected':
                reason = 'rejected'
            else:
                ident,raw,status = matches[0]
                seal = core.decode(raw).get('_seal')
                if not seal:
                    reason = 'unverified'
                elif batch.extras[n].get('_seal')!=seal:
                    reason = 'changed'
                elif status!='approved' and not all_rows:
                    reason = 'not_approved'
                else:
                    item = core.get(db,task,ident)
                    if status=='approved':
                        require(item['history'] and item['history'][-1]['current']=='approved',
                                'review_evidence_missing')
                    advice = item['assessment'] or {}
                    evidence = item['evidence']
                    basis = ['own_ad'] if evidence.get('own_ad') else ['keywords']
                    if evidence.get('no_message'):
                        basis.append('no_message')
                    if evidence.get('staff_note'):
                        basis.append('staff_note')
                    result.append(cells+[status,item['score'],item.get('follow',{}).get('status',''),
                                         advice.get('category',''),advice.get('reason',''),ref,', '.join(basis)])
        if reason:
            skipped.setdefault(reason,[]).append(number)
    report = dict(received=len(batch.rows),written=len(result)-1,rows=skipped,
                  counts={k:len(v) for k,v in skipped.items()},notice=NOTICE)
    return report,result


def run(db,task,source,data,output,*,all_rows=False,**options):
    require(not db.in_transaction and db.via!='mcp','local_operator_required')
    intake.source_name(source)
    path = Path(output).expanduser()
    require(path.suffix.lower()=='.xlsx','export_extension')
    require(not path.is_symlink() and not path.exists(),'export_exists')
    original = []
    batch = leads.Batch(data,db=db,original=original,create_key=False,**options)
    with db:
        db.execute('BEGIN IMMEDIATE')
        core.config(db,task)
        report,rows = _join(db,task,source,batch,original,all_rows)
        ledger.log(db,task,'writeback',amount=report['written'],receipt=core.digest([batch.content_id,report]))
        if report['written']:
            _publish(path,sheets.write(rows))
    return report
