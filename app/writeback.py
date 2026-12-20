"""Local operator only. Join an explicit second upload under the review lock."""
from collections import Counter
import os
from pathlib import Path

import ad_labels
import labels
import core
from core import require
import intake
import leads
import ledger
import sheets

COLUMNS = ('review_status','score','follow','assessment','assessment_reason',
           'lead_number','scoring_basis','check_copy')


def _headers(header,t):
    used = set(map(core.norm,header))
    result = list(header)
    for field in COLUMNS:
        name = base = 'RUNE '+t[field]
        index = 1
        while core.norm(name) in used:
            index += 1
            name = f'{base} ({index})'
        used.add(core.norm(name))
        result.append(name)
    return result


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


def _join(db,task,source,batch,original,all_rows,waiting_only,t):
    import calls
    calls.resolve(db,task,source,batch)
    header = original[0]
    result = [_headers(header,t)]
    reported = {}
    for skip in batch.skipped:
        reported.setdefault(skip['reason'],[]).append(skip['sheet_row'])
    initialized,_ = core.intake_schema(db)
    kinds = {core.decode(r[0]).get('kind') for r in db.execute(
        'SELECT summary FROM intake_log WHERE task=? AND source=?',(task,source))} if initialized else set()
    known = 'leads' in kinds
    ad_only = kinds=={'leads'}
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
                if not seal and not ad_only:
                    reason = 'wrong_source'
                elif status!='approved' and not all_rows:
                    reason = 'not_approved'
                else:
                    current = batch.extras[n].get('_seal')
                    if not isinstance(seal,dict) or not current:
                        reason = 'unverified'
                    elif seal['contact']!=current['contact']:
                        reason = 'contact_changed'
                    elif seal['other']!=current['other']:
                        reason = 'changed'
                    item = core.get(db,task,ident)
                    if status=='approved':
                        require(item['history'] and item['history'][-1]['current']=='approved',
                                'review_evidence_missing')
                    follow = item.get('follow',{}).get('status')
                    if waiting_only and follow!='waiting':
                        reported.setdefault('not_waiting',[]).append(number)
                        continue
                    advice = item['assessment'] or {}
                    evidence = item['evidence']
                    basis = ['own_ad'] if evidence.get('own_ad') else ['keywords']
                    if evidence.get('no_message'):
                        basis.append('no_message')
                    if evidence.get('staff_note'):
                        basis.append('staff_note')
                    result.append(cells+[t[status],item['score'],t.get(follow,''),
                                         t.get(advice.get('category'),''),advice.get('reason',''),ref,
                                         ' · '.join(t[key] for key in basis),t.get(reason,'')])
        if reason:
            reported.setdefault(reason,[]).append(number)
    missing = []
    if known:
        approved = db.execute('''SELECT l.evidence FROM leads l JOIN intake_keys k
            ON k.task=l.task AND k.lead=l.id WHERE l.task=? AND l.origin=? AND l.status='approved'
            AND NOT EXISTS (SELECT 1 FROM intake_holds h WHERE h.task=k.task AND h.ref=k.ref)'''
            +scope+' ORDER BY l.id',[task,'intake:'+source]+params)
        for raw, in approved:
            record = core.decode(raw)
            if (ad_only or record.get('_seal')) and record['source_id'] not in counts:
                missing.append(record['source_id'])
    report = dict(received=len(batch.rows)+len(batch.skipped),written=len(result)-1,rows=reported,
                  counts={k:len(v) for k,v in reported.items()},missing_approved=missing,missing_count=len(missing),
                  notice=t['sensitive_copy']+(' '+t['missing_approved'] if missing else ''))
    return report,result


def run(db,task,source,data,output,*,all_rows=False,waiting_only=False,lang='zh',**options):
    require(not db.in_transaction and db.via!='mcp','local_operator_required')
    intake.source_name(source)
    require(not (all_rows and waiting_only),'invalid_filter')
    t = labels.labels(lang)
    index = tuple(labels.LANGUAGES).index(lang)
    t.update({k:v[index] for k,v in ad_labels.TEXT.items()})
    path = Path(output).expanduser()
    require(path.suffix.lower()=='.xlsx','export_extension')
    require(path.parent.is_dir(),'missing_directory')
    require(not path.is_symlink() and not path.exists(),'export_exists')
    original = []
    batch = leads.Batch(data,db=db,original=original,create_key=False,**options)
    with db:
        db.execute('BEGIN IMMEDIATE')
        core.config(db,task)
        report,rows = _join(db,task,source,batch,original,all_rows,waiting_only,t)
        ledger.log(db,task,'writeback',amount=report['written'],receipt=core.digest([batch.content_id,report]))
        if report['written']:
            _publish(path,sheets.write(rows))
    return report
