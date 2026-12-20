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
           'lead_number','scoring_basis','check_copy','customer_link')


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


def _warnings(graph,batch,t):
    # Keep at most two distinct references per customer. A peer is advisory
    # even when the only evidence is a different row in today's upload.
    possible = batch.pending_refs | {graph.keys[-n] for n in batch.possible}
    peers = {}
    for node,key in graph.keys.items():
        if key in possible:
            group = peers.setdefault(graph.root(node),{})
            if len(group)<2 and key not in group:
                group[key] = (t['possible_peer'].format(id=node) if node>0 else
                              t['possible_row'].format(n=batch.sheet['header_row']-node))
    return possible,peers


def _remember(db,task,ident,batch,n):
    # Make a previously unseen warning actionable without importing evidence.
    # Clear wording in a different copy never cancels an unresolved warning.
    import calls,adkey
    for field,token,decision in batch.note_changes.get(n,()):
        if decision=='possible' and token:
            if not ledger.exists(db,'ad_notes'):
                adkey.bind(db,batch.key_check)
                calls.schema(db)
                calls.note_schema(db)
            db.execute("INSERT OR REPLACE INTO ad_notes VALUES(?,?,?,?,'possible')",
                       (task,ident,field,token))


def _join(db,task,source,batch,original,all_rows,waiting_only,t,include_possible):
    import calls, outcomes
    calls.resolve(db,task,source,batch)
    header = original[0]
    result = [_headers(header,t)+['RUNE '+t['call_note'],'RUNE '+t['next_contact'],'RUNE v2']]
    bindings = []
    reported = {}
    for skip in batch.skipped:
        reported.setdefault(skip['reason'],[]).append(skip['sheet_row'])
    initialized,_ = core.intake_schema(db)
    kinds = {core.decode(r[0]).get('kind') for r in db.execute(
        'SELECT summary FROM intake_log WHERE task=? AND source=?',(task,source))} if initialized else set()
    known = 'leads' in kinds
    ad_only = kinds-{'calls_guard'}=={'leads'}
    graph = calls.Customers(db,task,source,batch)
    possible,peers = _warnings(graph,batch,t)
    contacted,output_rows,annotations = {},{},[]
    for ident,info in graph.info.items():
        if info.get('follow') not in (None,'waiting'):
            contacted[graph.root(ident)] = info
    checked = []
    advice_rows = ledger.exists(db,'assessments')
    held = {r[0] for r in db.execute('SELECT ref FROM intake_holds WHERE task=?',(task,))} if known else set()
    counts = Counter(row['source_id'] for _,row in batch.rows)
    scope,params = ledger.visible(db,task)
    for n,(state,row),cells in zip(batch.numbers,batch.rows,original[1:]):
        number = n+batch.sheet['header_row']
        ref = row['source_id']
        key = core.digest([task,source,ref])
        reason = None
        if not known:
            reason = 'wrong_source'
        elif state in intake.HOLD or ref in batch.refusals or key in held:
            reason = 'withheld'
        elif n in batch.stops:
            reason = 'staff_refusal'
        elif graph.root(-n) in graph.blocks:
            reason = 'customer_refusal'
        elif state!='allowed' or ref in batch.undecided:
            reason = 'unknown'
        elif counts[ref]!=1:
            reason = 'duplicate'
        else:
            matches = db.execute("""SELECT l.id,l.evidence,l.status,l.score FROM intake_keys k JOIN leads l
                                    ON k.task=l.task AND k.lead=l.id WHERE k.task=? AND k.ref=?
                                    AND l.origin=? AND l.status!='withheld'"""+scope,
                                 [task,key,'intake:'+source]+params).fetchall()
            chosen = calls.preferred(matches)
            if not matches:
                reason = 'unmatched'
            elif not chosen:
                reason = 'duplicate'
            elif chosen['status']=='rejected':
                reason = 'rejected'
            else:
                ident,raw,status,score = chosen
                evidence = core.decode(raw)
                seal = evidence.get('_seal',evidence.get('_blocked_seal'))
                if not seal and not ad_only:
                    reason = 'wrong_source'
                elif status!='approved' and not all_rows:
                    reason = 'not_approved'
                else:
                    current = batch.extras[n].get('_seal')
                    if not isinstance(seal,dict) or not current:
                        reason = 'unverified'
                    elif seal==batch.previous.get(n):
                        pass
                    elif (any(seal['fields'].get(k)!=v for k,v in current['fields'].items() if v)
                          if 'fields' in seal else seal['contact']!=current['contact']):
                        reason = 'contact_changed'
                    elif seal['other']!=current['other']:
                        reason = 'changed'
                    check = t.get(reason,'')
                    checked.append(ident)
                    if key in possible:
                        _remember(db,task,ident,batch,n)
                        if not include_possible:
                            reported.setdefault('possible_refusal',[]).append(number)
                            continue
                        check = ' · '.join(filter(None,[t['possible_refusal'],check]))
                    follow = None
                    previous = dict(version=-1,note='')
                    revision = 0
                    if status=='approved':
                        history = db.execute('SELECT current,rowid FROM history WHERE lead=? ORDER BY rowid DESC LIMIT 1',(ident,)).fetchone()
                        require(history and history[0]=='approved','review_evidence_missing')
                        revision = history[1]
                        item = dict(id=ident,status=status)
                        core._follow(db,[item])
                        previous = item['follow']
                        follow = previous['status']
                    if waiting_only and follow!='waiting':
                        reported.setdefault('not_waiting',[]).append(number)
                        continue
                    group = graph.root(-n)
                    prior = contacted.get(group)
                    if prior and prior['id']==ident:
                        prior = next((graph.info[x] for x in graph.groups[group] if x>0 and x!=ident
                                      and graph.info[x].get('follow') not in (None,'waiting')),None)
                    if waiting_only and prior:
                        reported.setdefault('customer_contacted',[]).append(number)
                        continue
                    if key in possible:
                        reported.setdefault('included_possible',[]).append(number)
                    peer = next((msg for other,msg in peers.get(group,{}).items() if other!=key),'')
                    check = ' · '.join(filter(None,[check,peer]))
                    entry = db.execute('SELECT category,reason FROM assessments WHERE lead=?',(ident,)).fetchone() if advice_rows else None
                    advice = dict(entry) if entry else {}
                    output_rows.setdefault(group,[]).append(len(result)+1)
                    bindings.append((ident,revision,previous))
                    annotations.append((group,prior,n))
                    basis = ['own_ad'] if evidence.get('own_ad') else ['keywords']
                    if evidence.get('no_message'):
                        basis.append('no_message')
                    if evidence.get('staff_note'):
                        basis.append('staff_note')
                    result.append(cells+[t[status],score,t.get(follow,''),
                                         t.get(advice.get('category'),''),advice.get('reason',''),ref,
                                         ' · '.join(t[key] for key in basis),check])
        if reason:
            reported.setdefault(reason,[]).append(number)
    for start in range(0,len(checked),400):
        core.check_intake_links(db,task,checked[start:start+400])
    for index,(group,prior,n) in enumerate(annotations,1):
        positions = output_rows[group]
        label = ''
        if prior:
            label = t['seen_customer'].format(id=prior['id'],status=t[prior['follow']])
        elif len(positions)>1:
            label = t['same_row'].format(n=positions[0] if positions[0]!=index+1 else positions[1])
        elif len(graph.groups[group])>2:
            other = next((x for x in graph.groups[group] if x>0 and graph.keys[x]!=graph.keys[-n]),None)
            if other:
                label = t['same_lead'].format(id=other)
        if not label and any(len(graph.shared[v])>2 for v in graph.weak[-n]):
            label = t['possible_customer']
        result[index].append(label)
    if bindings:
        outcomes.sign(db,task,source,result,bindings,batch.mapping)
    missing = []
    if known:
        approved = db.execute('''SELECT l.evidence,l.id FROM leads l JOIN intake_keys k
            ON k.task=l.task AND k.lead=l.id WHERE l.task=? AND l.origin=? AND l.status='approved'
            AND NOT EXISTS (SELECT 1 FROM intake_holds h WHERE h.task=k.task AND h.ref=k.ref)'''
            +scope+' ORDER BY l.id',[task,'intake:'+source]+params)
        for raw,ident in approved:
            if ident in graph.parent and graph.root(ident) in graph.blocks:
                continue
            record = core.decode(raw)
            if (ad_only or record.get('_seal')) and record['source_id'] not in counts:
                missing.append(record['source_id'])
    report = dict(received=len(batch.rows)+len(batch.skipped),written=len(result)-1,rows=reported,
                  counts={k:len(v) for k,v in reported.items()},missing_approved=missing,missing_count=len(missing),
                  notice=t['sensitive_copy']+(' '+t['missing_approved'] if missing else ''))
    if 'possible_refusal' in reported:
        positions = reported['possible_refusal']
        report['notice'] = (t['possible_skipped'].format(n=len(positions))+' '+
                            t['sheet_positions'].format(positions=', '.join(map(str,positions)))+' '+report['notice'])
    return report,result


def run(db,task,source,data,output,*,all_rows=False,waiting_only=False,include_possible=False,lang='zh',check_source=None,**options):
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
    if not batch.key_check and any(maybe for signals in batch.signals.values() for _,_,_,maybe in signals):
        # Older explicit-ID stores may not have a key for note decisions yet.
        original = []
        batch = leads.Batch(data,db=db,original=original,create_key=True,**options)
    with db:
        db.execute('BEGIN IMMEDIATE')
        core.config(db,task)
        if check_source:
            other = check_source(batch)
            if other:
                raise core.Problem('other_source',source=other)
        report,rows = _join(db,task,source,batch,original,all_rows,waiting_only,t,include_possible)
        ledger.log(db,task,'writeback',amount=report['written'],receipt=core.digest([batch.content_id,report]))
        if report['written']:
            _publish(path,sheets.write(rows,dropdown=(len(rows[0])-9,[t[k] for k in core.FOLLOW])))
    return report
