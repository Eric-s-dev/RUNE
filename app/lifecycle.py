"""Local-only lifecycle operations. A preview never writes, even on legacy stores."""
from contextlib import contextmanager
import hashlib
import re

import core
from core import require
import ledger


@contextmanager
def _operation(db, expected, *, erase=False):
    require(getattr(db,'via',None)=='cli' and db.operator,'local_operator_required')
    require(not db.in_transaction,'transaction_in_progress')
    require(expected is None or (isinstance(expected,str) and re.fullmatch('[0-9a-f]{64}',expected)),
            'invalid_plan_id')
    if erase and expected is not None:
        require(db.execute('PRAGMA foreign_keys').fetchone()[0]==1,'foreign_keys_required')
        require(db.execute('PRAGMA secure_delete=ON').fetchone()[0]==1,'secure_delete_required')
    with db:
        db.execute('BEGIN' if expected is None else 'BEGIN IMMEDIATE')
        yield


def _plan(db,task,details,scope):
    created = db.execute('SELECT created FROM tasks WHERE name=?',(task,)).fetchone()[0]
    version = (db.execute('SELECT max(id) FROM audit_events WHERE task=?',(task,)).fetchone()[0]
               if ledger.exists(db,'audit_events') else None)
    return core.digest(['rune-lifecycle-v2', db.store_id,task,created,db.operator,version,details,scope])


def _counts(db,task,days):
    if days is None:
        return dict(expired=0,approved_expired=0)
    total,approved = db.execute("""SELECT count(*),count(CASE WHEN status='approved' THEN 1 END)
                                  FROM leads WHERE task=? AND observed<=?""",
                                (task,ledger.boundary(days))).fetchone()
    return dict(expired=total,approved_expired=approved)


@core.consistent_read
def policy(db,task):
    core.config(db,task)
    days = ledger.retention_days(db,task)
    return dict(task=task,days=days,**_counts(db,task,days))


def retention(db,task,*,days,expected=None):
    require(type(days) is int and 1<=days<=3650,'invalid_retention')
    with _operation(db,expected):
        core.config(db,task)
        prior = ledger.retention_days(db,task)
        require(prior is None or days<=prior,'retention_extension')
        report = dict(task=task,previous_days=prior,days=days,**_counts(db,task,days))
        plan = _plan(db,task,report,'retention')
        if expected is None:
            return dict(report,dry_run=True,plan_id=plan)
        require(plan==expected,'plan_changed')
        db.execute("""CREATE TABLE IF NOT EXISTS retention(
            task TEXT PRIMARY KEY REFERENCES tasks(name), days INTEGER NOT NULL CHECK(days BETWEEN 1 AND 3650),
            updated TEXT NOT NULL)""")
        db.execute("""INSERT INTO retention VALUES(?,?,?) ON CONFLICT(task)
                      DO UPDATE SET days=excluded.days, updated=excluded.updated""",(task,days,core.stamp()))
        ledger.log(db,task,'retention',previous=prior,current=days,amount=report['expired'],receipt=plan)
        return dict(report,applied_plan=plan)


def _targets(db,task,mode,ident):
    initialized,registry = core.check_intake_links(db,task)
    joins = """LEFT JOIN intake_keys k ON k.task=l.task AND k.lead=l.id
               LEFT JOIN intake_holds h ON h.task=k.task AND h.ref=k.ref""" if initialized else ''
    fields = 'k.ref AS ref,h.ref AS held' if initialized else 'NULL AS ref,NULL AS held'
    where,params = 'l.task=?',[task]
    require(mode=='id' or ident is None,'invalid_scope')
    if mode=='id':
        require(type(ident) is int and 0<ident<2**63,'invalid_id')
        require(db.execute('SELECT 1 FROM leads WHERE task=? AND id=?',(task,ident)).fetchone(),
                'not_found')
        # Include all versions of an intake reference, even already superseded versions.
        if initialized:
            where += ' AND (l.id=? OR k.ref=(SELECT ref FROM intake_keys WHERE task=? AND lead=?))'
            params.extend([ident,task,ident])
        else:
            where += ' AND l.id=?'
            params.append(ident)
    elif mode=='expired':
        days = ledger.retention_days(db,task)
        require(days is not None,'retention_not_set')
        where += ' AND l.observed<=?'
        params.append(ledger.boundary(days))
    elif mode=='withdrawn':
        withheld = f"(l.origin='{core.BUSINESS_ORIGIN}' AND l.status='withheld')"
        where += f' AND (h.ref IS NOT NULL OR {withheld})' if initialized else ' AND '+withheld
    else:
        require(False,'invalid_scope')
    # The cursor is closed before deleting. Receipt fields never include evidence.
    rows = list(db.execute(f"""SELECT l.id,l.fingerprint,l.status,l.observed,l.origin,{fields}
                                FROM leads l {joins} WHERE {where} ORDER BY l.id LIMIT ?""",
                           params+[-1 if mode=='id' else 501]))
    return rows,registry


def _erase(db,task,rows,registry,plan,mode):
    db.execute("""CREATE TABLE IF NOT EXISTS erased_leads(
        id INTEGER PRIMARY KEY, task TEXT NOT NULL REFERENCES tasks(name),
        fingerprint TEXT NOT NULL, UNIQUE(task,fingerprint))""")
    refs = {r['ref'] for r in rows if r['ref'] is not None}
    if mode=='id':
        for ref in refs:
            db.execute("""INSERT INTO intake_holds VALUES(?,?,?,?)
                          ON CONFLICT(task,ref) DO NOTHING""", (task,ref,core.stamp(),'erased'))
    for row in rows:
        ident = row['id']
        if row['origin']==core.BUSINESS_ORIGIN:
            import business
            business.hold(db,task,ident)
        db.execute('INSERT INTO erased_leads VALUES(?,?,?)',(ident,task,row['fingerprint']))
        if row['ref'] is not None:
            # Keep precision aliases only for the non-reimportable reference
            # tombstones. Ordinary expiry removes the entire minute mapping.
            if mode=='expired' and not row['held'] and ledger.exists(db,'ad_minutes'):
                origin,raw = db.execute('SELECT origin,evidence FROM leads WHERE id=?',(ident,)).fetchone()
                db.execute('DELETE FROM ad_minutes WHERE task=? AND source=? AND ref=?',
                           (task,origin[7:],core.decode(raw)['source_id']))
            if registry:
                db.execute("""UPDATE support_cases SET lead=NULL,identity='',turns='[]'
                              WHERE task=? AND lead=?""",(task,ident))
            db.execute('DELETE FROM intake_keys WHERE task=? AND lead=?',(task,ident))
        db.execute('DELETE FROM history WHERE lead=?',(ident,))
        require(db.execute('DELETE FROM leads WHERE task=? AND id=?',(task,ident)).rowcount==1,
                'plan_changed')
        ledger.log(db,task,'erase',lead=ident,previous=row['status'],receipt=plan)
    if registry:
        for ref in refs:
            db.execute("""DELETE FROM support_cases WHERE task=? AND ref=?
                          AND EXISTS(SELECT 1 FROM intake_holds WHERE task=? AND ref=?)
                          AND NOT EXISTS(SELECT 1 FROM intake_keys WHERE task=? AND ref=?)""",
                       (task,ref,task,ref,task,ref))
    core.check_intake_links(db,task)


def purge(db,task,mode,*,ident=None,expected=None,confirm=False):
    require(type(confirm) is bool and (not confirm or expected is not None),'preview_required')
    require(expected is None or confirm,'confirm_erase_required')
    with _operation(db,expected,erase=True):
        core.config(db,task)
        rows,registry = _targets(db,task,mode,ident)
        more = mode!='id' and len(rows)>500
        if more:
            rows = rows[:500]
        report = dict(task=task,mode=mode,selected=ident,ids=[r['id'] for r in rows[:500]],
                      more=more,ids_truncated=len(rows)>500,
                      approved=sum(r['status']=='approved' for r in rows))
        advice = ledger.exists(db,'assessments')
        members = ledger.exists(db,'approval_members')
        outcomes = ledger.exists(db,'followups')
        history = hashlib.sha256()
        tables = [t for t in ('call_versions','follow_dates','ad_people','ad_changes','ad_stops','ad_notes') if ledger.exists(db,t)]
        for row in rows:
            for table in tables:
                for entry in db.execute(f'SELECT * FROM {table} WHERE lead=? ORDER BY rowid',(row['id'],)):
                    history.update(core.dumps([table,*entry]).encode()+b'\n')
            if members:
                for entry in db.execute('SELECT * FROM approval_members WHERE lead=? ORDER BY version',(row['id'],)):
                    history.update(core.dumps(['batch',*entry]).encode()+b'\n')
            if outcomes:
                for entry in db.execute('SELECT * FROM followups WHERE lead=?',(row['id'],)):
                    report['followups'] = report.get('followups',0)+1
                    history.update(core.dumps(['follow',*entry]).encode()+b'\n')
            if advice:
                for entry in db.execute('SELECT * FROM assessments WHERE lead=?',(row['id'],)):
                    history.update(core.dumps(['assessment',*entry]).encode()+b'\n')
            for event in db.execute('SELECT rowid,* FROM history WHERE lead=? ORDER BY rowid',(row['id'],)):
                history.update(core.dumps(tuple(event)).encode()+b'\n')
        plan = _plan(db,task,report,[[dict(r) for r in rows],history.hexdigest()])
        if expected is None:
            return dict(report,dry_run=True,would_erase=len(rows),plan_id=plan)
        require(expected==plan,'plan_changed')
        require(rows,'nothing_to_erase')
        _erase(db,task,rows,registry,plan,mode)
        return dict(report,erased=len(rows),applied_plan=plan)


def deletion_hold_count(report):
    return sum(report.get(key,0) for key in ('holds','erased','contact_stops','company_holds'))


def delete_task(db,task,*,expected=None,confirm=False,confirm_holds=False):
    """Erase an entire local task, including the tombstones that prevent re-import."""
    import rescore
    require(db.via in ('cli','desk') and (db.operator or db.via=='desk'),'local_operator_required')
    require(not db.in_transaction,'transaction_in_progress')
    require(expected is not None or not (confirm or confirm_holds),'preview_required')
    require(expected is None or confirm is True,'confirm_erase_required')
    if expected is not None:
        require(db.execute('PRAGMA foreign_keys').fetchone()[0]==1,'foreign_keys_required')
        require(db.execute('PRAGMA secure_delete=ON').fetchone()[0]==1,'secure_delete_required')
        wal = db.execute('PRAGMA journal_mode').fetchone()[0]=='wal'
        if wal:
            require(not db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0],'close_readers')
    with db:
        db.execute('BEGIN' if expected is None else 'BEGIN IMMEDIATE')
        core.config(db,task)
        def count(table,where='task=?'):
            if not ledger.exists(db,table):
                return 0
            return db.execute(f'SELECT count(*) FROM {table} WHERE {where}',(task,)).fetchone()[0]
        linked = 'lead IN (SELECT id FROM leads WHERE task=?)'
        counts = dict(leads=count('leads'),holds=count('intake_holds'),erased=count('erased_leads'),
                      reviews=count('history',linked),assessments=count('assessments',linked),
                      followups=count('followups',linked),imports=count('intake_log'),
                      batches=count('approval_batches'),runs=count('browser_runs'),events=count('audit_events'))
        if count('ad_stops'):
            counts['contact_stops'] = count('ad_stops')
        for table,key in (('business_companies','companies'),('business_sources','company_sources'),
                          ('business_holds','company_holds'),('business_targets','company_targets')):
            amount = count(table)
            if amount:
                counts[key] = amount
        restricted = deletion_hold_count(counts)>0
        plan = core.digest(['delete_task',db.store_id,task,db.operator,counts,rescore._revision(db,task)])
        if expected is None:
            warning = ('Deleting refusals, withdrawals or erasure holds allows re-import without those restrictions. '
                       'Also pass --confirm-holds.' if restricted else '')
            return dict(counts,task=task,plan_id=plan,warning=warning,dry_run=True)
        require(expected==plan,'plan_changed')
        if restricted and confirm_holds is not True:
            raise core.Problem('confirm_holds_required',
                               hint='Deletion lifts re-import restrictions. Review before adding --confirm-holds.')
        # Retain only a global allocator floor, never a mapping to a deleted task.
        db.execute('CREATE TABLE IF NOT EXISTS lead_sequence (last INTEGER NOT NULL)')
        last = db.execute('SELECT coalesce(max(last),0) FROM lead_sequence').fetchone()[0]
        for table in ('leads','erased_leads'):
            if ledger.exists(db,table):
                last = max(last,db.execute(f'SELECT coalesce(max(id),0) FROM {table}').fetchone()[0])
        db.execute('DELETE FROM lead_sequence')
        db.execute('INSERT INTO lead_sequence VALUES(?)',(last,))
        for table in ('history','followups','assessments','approval_members'):
            if ledger.exists(db,table):
                db.execute(f'DELETE FROM {table} WHERE '+linked,(task,))
        if ledger.exists(db,'browser_events'):
            db.execute('DELETE FROM browser_events WHERE run IN (SELECT run FROM browser_runs WHERE task=?)',(task,))
        for table in ('business_sources','business_refs','business_companies','business_holds','business_targets',
                      'ad_notes','ad_stops','ad_people','ad_changes','ad_minutes','support_cases','intake_keys','intake_holds','intake_log','approval_batches',
                      'retention','erased_leads','selections','browser_runs','audit_events','leads'):
            if ledger.exists(db,table):
                db.execute(f'DELETE FROM {table} WHERE task=?',(task,))
        require(db.execute('DELETE FROM tasks WHERE name=?',(task,)).rowcount==1,'plan_changed')
        db.execute('CREATE TABLE IF NOT EXISTS deletion_counts (counts TEXT NOT NULL)')
        db.execute('INSERT INTO deletion_counts VALUES(?)',(core.dumps(counts),))
        db.check_store()
    if wal and db.execute('PRAGMA wal_checkpoint(TRUNCATE)').fetchone()[0]:
        raise core.Problem('deleted_close_readers_checkpoint_required')
    return dict(counts,deleted=True)
