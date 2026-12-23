"""Company dossiers and their original, permitted source rows."""
from collections import defaultdict
from contextlib import contextmanager
import hashlib
import re
import secrets

import business_input
import core
import intake
import ledger
import rescore
from core import require


OUTCOMES = ('new','duplicate','update','conflict','invalid')
EMPTY_SIGNALS = dict(points=dict(topics=0,context=0,intent=0),topics=[],context=[],intent=[])


@contextmanager
def operation(db, task, expected, confirm):
    require(db.via in ('cli','desk'),'local_operator_required')
    require(not db.in_transaction,'transaction_in_progress')
    require(type(confirm) is bool and (expected is None) == (not confirm),'confirm_business_required')
    require(expected is None or (isinstance(expected,str) and re.fullmatch('[0-9a-f]{64}',expected)),
            'invalid_plan_id')
    with db:
        db.execute('BEGIN' if expected is None else 'BEGIN IMMEDIATE')
        core.config(db,task)
        yield
        db.check_store()


def plan(db, task, scope):
    return core.digest(['business-v1',db.store_id,db.operator,rescore._revision(db,task),scope])


def _schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS business_companies(
               lead INTEGER PRIMARY KEY REFERENCES leads(id) ON DELETE CASCADE,
               task TEXT NOT NULL REFERENCES tasks(name), code TEXT, name TEXT NOT NULL,
               fields TEXT NOT NULL, UNIQUE(task,code))""")
    db.execute("""CREATE TABLE IF NOT EXISTS business_refs(
               task TEXT NOT NULL REFERENCES tasks(name), source TEXT NOT NULL, ref TEXT NOT NULL,
               lead INTEGER NOT NULL REFERENCES business_companies(lead) ON DELETE CASCADE,
               PRIMARY KEY(task,source,ref))""")
    db.execute('CREATE INDEX IF NOT EXISTS business_refs_lead ON business_refs(lead)')
    db.execute("""CREATE TABLE IF NOT EXISTS business_sources(
               id INTEGER PRIMARY KEY, task TEXT NOT NULL REFERENCES tasks(name),
               source TEXT NOT NULL, ref TEXT NOT NULL, source_id TEXT NOT NULL, row INTEGER NOT NULL,
               format TEXT NOT NULL, basis TEXT NOT NULL, fields TEXT NOT NULL, issue TEXT NOT NULL,
               receipt TEXT NOT NULL, observed TEXT NOT NULL, UNIQUE(task,source,ref,receipt),
               FOREIGN KEY(task,source,ref) REFERENCES business_refs(task,source,ref) ON DELETE CASCADE)""")


def _public_evidence(fields):
    evidence = dict(platform='company',text=fields['name'])
    if fields.get('region'):
        evidence['region'] = fields['region']
    # The original source fields remain in the company dossier.
    return core.dumps(evidence)


def _anchor(db, task, fields, basis):
    fingerprint = core.digest(['company',secrets.token_hex(16)])
    core._insert(db,task,[(core.decode(_public_evidence(fields)),(0,EMPTY_SIGNALS),fingerprint)],
                 core.BUSINESS_ORIGIN,basis,initial='pending')
    ident = db.execute('SELECT id FROM leads WHERE task=? AND fingerprint=?',(task,fingerprint)).fetchone()[0]
    db.execute('INSERT INTO business_companies VALUES(?,?,?,?,?)',
               (ident,task,fields.get('credit_code'),core.norm(fields['name']),core.dumps(fields)))
    return ident


def _hold_key(kind, *identity):
    return core.digest(['business-hold',kind,*identity])


class Intake:
    def __init__(self, db, task, source, basis, fmt):
        self.source,self.basis,self.fmt = source,basis,fmt
        self.companies,self.codes,self.refs = {},{},{}
        self.names = defaultdict(set)
        self.inactive = set()
        self.holds = set()
        self.receipts = set()
        self.writes = []
        if ledger.exists(db,'business_holds'):
            self.holds.update(r[0] for r in db.execute('SELECT token FROM business_holds WHERE task=?',(task,)))
        if not ledger.exists(db,'business_companies'):
            return
        days = ledger.retention_days(db,task)
        boundary = ledger.boundary(days) if days else ''
        for ident,fields,status,observed in db.execute("""SELECT c.lead,c.fields,l.status,l.observed
                FROM business_companies c JOIN leads l ON l.id=c.lead AND l.task=c.task
                WHERE c.task=?""",(task,)):
            self.add(ident,core.decode(fields))
            if status=='withheld' or observed<=boundary:
                self.inactive.add(ident)
        self.refs.update(db.execute('SELECT ref,lead FROM business_refs WHERE task=? AND source=?',(task,source)))
        self.receipts.update(tuple(row) for row in db.execute(
            'SELECT ref,receipt FROM business_sources WHERE task=? AND source=?',(task,source)))

    def add(self, ident, fields):
        self.companies[ident] = fields
        self.names[core.norm(fields['name'])].add(ident)
        if fields.get('credit_code'):
            self.codes[fields['credit_code']] = ident

    def project(self, row):
        if 'reason' in row:
            return dict(row,outcome='invalid')
        n,fields = row['row'],row['fields'].copy()
        source_id = fields.pop('source_id',None) or 'row-'+core.digest(fields)
        ref = core.norm(source_id)
        code,name = fields.get('credit_code'),core.norm(fields['name'])
        source_owner,code_owner = self.refs.get(ref),self.codes.get(code)
        ident = source_owner if source_owner is not None else code_owner
        candidates = self.names.get(name,set())
        known = sorted(i for i in candidates if i>0 and i not in self.inactive)
        result = dict(row=n,fields=fields,source_id=source_id)
        if ident is not None and ident>0 and ident not in self.inactive:
            result['id'] = ident
        if known:
            result['candidates'] = known
        if (source_owner in self.inactive or code_owner in self.inactive
                or _hold_key('ref',self.source,ref) in self.holds or _hold_key('code',code) in self.holds):
            return dict(result,outcome='conflict',reason='unavailable_company')
        if source_owner is not None and code_owner is not None and source_owner!=code_owner:
            return dict(result,outcome='conflict',reason='source_id_and_code_disagree')
        receipt = core.digest([fields,self.basis])
        if (ref,receipt) in self.receipts:
            return dict(result,outcome='duplicate',reason='same_source_evidence')
        if ident is None:
            if candidates and (not code or any(not self.companies[i].get('credit_code') for i in candidates)):
                return dict(result,outcome='conflict',reason='possible_duplicate')
            ident = -n
            if candidates:
                result['reason'] = 'different_code_same_name'
            result['outcome'] = 'new'
            current,issue = fields,''
        else:
            current = self.companies[ident]
            existing_code = current.get('credit_code')
            if existing_code and code and existing_code!=code:
                return dict(result,outcome='conflict',reason='source_id_different_code')
            same_name = core.norm(current['name'])==name
            if not same_name and code_owner!=ident:
                return dict(result,outcome='conflict',reason='source_id_different_name')
            mismatches = sorted(k for k in fields.keys() & current.keys()
                                if core.norm(fields[k])!=core.norm(current[k]))
            issue = ('same_code_different_name' if not same_name else 'different_fields' if mismatches else '')
            if same_name:
                merged = dict(fields,**current)
            else:
                merged = current
            result['outcome'] = 'conflict' if issue else 'update' if merged!=current else 'duplicate'
            result['reason'] = issue or ('filled_missing_fields' if merged!=current else 'additional_evidence')
            if mismatches:
                result['conflicts'] = mismatches
            current = merged
        self.add(ident,current)
        self.refs[ref] = ident
        self.receipts.add((ref,receipt))
        self.writes.append((ident,n,ref,source_id,fields,current,issue,receipt))
        return dict(result,stores_evidence=True)

    def apply(self, db, task):
        if not self.writes:
            return
        _schema(db)
        identifiers = {}
        for ident,n,ref,source_id,fields,current,issue,receipt in self.writes:
            if ident<0 and ident not in identifiers:
                identifiers[ident] = _anchor(db,task,current,self.basis)
                lead = identifiers[ident]
            else:
                lead = identifiers.get(ident,ident)
                db.execute('UPDATE business_companies SET code=?,fields=? WHERE lead=?',
                           (current.get('credit_code'),core.dumps(current),lead))
                db.execute('UPDATE leads SET evidence=? WHERE id=?',(_public_evidence(current),lead))
            db.execute('INSERT OR IGNORE INTO business_refs VALUES(?,?,?,?)',(task,self.source,ref,lead))
            db.execute("""INSERT INTO business_sources(task,source,ref,source_id,row,format,basis,fields,issue,receipt,observed)
                          VALUES(?,?,?,?,?,?,?,?,?,?,?)""",
                       (task,self.source,ref,source_id,n,self.fmt,self.basis,core.dumps(fields),issue,receipt,core.stamp()))
        ledger.log(db,task,'business_import',current=self.source,amount=len(self.writes))


def process(db, task, source, basis, raw, fmt, *, expected=None, confirm=False):
    intake.source_name(source)
    business_input.text(source,30)
    basis = business_input.text(basis,240)
    rows,ignored = business_input.parse(raw,fmt)
    with operation(db,task,expected,confirm):
        batch = Intake(db,task,source,basis,fmt)
        results = [batch.project(row) for row in rows]
        counts = dict.fromkeys(OUTCOMES,0)
        for result in results:
            counts[result['outcome']] += 1
        report = dict(task=task,source=source,basis=basis,counts=counts,ignored_columns=ignored,rows=results,
                      evidence_rows=len(batch.writes))
        ident = plan(db,task,['import',fmt,basis,hashlib.sha256(raw).hexdigest(),report])
        if expected is None:
            return dict(report,plan_id=ident,dry_run=True)
        require(ident==expected,'plan_changed')
        batch.apply(db,task)
        return dict(report,applied=True)


def _available(db, task):
    scope,params = ledger.visible(db,task)
    return (""" FROM business_companies c JOIN leads l ON l.id=c.lead AND l.task=c.task
                WHERE c.task=? AND l.status!='withheld'"""+scope, [task]+params)


@core.consistent_read
def list_companies(db, task, *, query='', status='', limit=20, offset=0, order='recent',
                   minimum=None, eligibility=''):
    core.config(db,task)
    require(status in ('',*core.STATES) and core.in_range('limit',limit) and core.in_range('offset',offset),
            'invalid_filter')
    require(order in ('recent','match') and eligibility in ('','eligible','excluded')
            and (minimum is None or core.in_range('minimum',minimum)), 'invalid_filter')
    import business_target
    current = business_target.show(db,task)
    code,needle = business_input.lookup(query)
    if not ledger.exists(db,'business_companies'):
        return dict(task=task,total=0,items=[],offset=offset)
    sql,params = _available(db,task)
    if status:
        sql += ' AND l.status=?'
        params.append(status)
    if code:
        sql += ' AND c.code=?'
        params.append(code)
    if needle:
        sql += """ AND (instr(c.name,?) OR EXISTS (
                    SELECT 1 FROM business_refs r WHERE r.lead=c.lead AND r.ref=?))"""
        params.extend([needle]*2)
    if minimum is not None or eligibility or order=='match':
        def score(raw):
            result = business_target.match(core.decode(raw),current)
            return result['score'] if result else None
        def excluded(raw):
            result = business_target.match(core.decode(raw),current)
            return int(result['excluded']) if result else None
        db.create_function('company_match_score',1,score,deterministic=True)
        db.create_function('company_match_excluded',1,excluded,deterministic=True)
    if minimum is not None:
        sql += ' AND company_match_score(c.fields)>=?'
        params.append(minimum)
    if eligibility:
        sql += ' AND company_match_excluded(c.fields)=?'
        params.append(int(eligibility=='excluded'))
    total = db.execute('SELECT count(*)'+sql,params).fetchone()[0]
    sort = 'company_match_score(c.fields) DESC, ' if order=='match' else ''
    rows = db.execute('SELECT c.lead,l.status,c.fields'+sql+' ORDER BY '+sort+'c.lead DESC LIMIT ? OFFSET ?',
                      params+[limit,offset])
    items = [dict(id=i,status=state,fields=core.decode(fields)) for i,state,fields in rows]
    for item in items:
        match = business_target.match(item['fields'],current)
        if match:
            item.update(match_score=match['score'],match_excluded=match['excluded'])
    return dict(task=task,total=total,items=items,offset=offset,
                target_version=current['version'] if current else None)


def fields(db, task, ident):
    require(ledger.exists(db,'business_companies'),'not_found')
    row = db.execute('SELECT fields FROM business_companies WHERE task=? AND lead=?',(task,ident)).fetchone()
    require(row,'not_found')
    return core.decode(row[0])


@core.consistent_read
def show(db, task, ident, *, limit=20, offset=0):
    require(core.in_range('limit',limit) and core.in_range('offset',offset),'invalid_range')
    item = core.get(db,task,ident)
    require(item['origin']==core.BUSINESS_ORIGIN,'not_found')
    profile = fields(db,task,ident)
    sql = """ FROM business_sources s JOIN business_refs r
              ON r.task=s.task AND r.source=s.source AND r.ref=s.ref WHERE r.task=? AND r.lead=?"""
    total = db.execute('SELECT count(*)'+sql,(task,ident)).fetchone()[0]
    entries = db.execute('SELECT s.source,s.source_id,s.row,s.format,s.basis,s.fields,s.issue,s.observed'+sql+
                         ' ORDER BY s.id LIMIT ? OFFSET ?',(task,ident,limit,offset))
    sources = [dict(entry,fields=core.decode(entry['fields'])) for entry in entries]
    import business_target
    return dict(task=task,id=ident,fields=profile,status=item['status'],
                match=business_target.match(profile,business_target.show(db,task)),
                follow=item.get('follow'),sources=sources,source_total=total,offset=offset)


def hold(db, task, ident):
    """Preserve only identity tombstones after expiry, withdrawal or erasure."""
    if not ledger.exists(db,'business_companies'):
        return
    row = db.execute('SELECT code FROM business_companies WHERE task=? AND lead=?',(task,ident)).fetchone()
    if not row:
        return
    db.execute("""CREATE TABLE IF NOT EXISTS business_holds(task TEXT REFERENCES tasks(name),
               token TEXT NOT NULL, PRIMARY KEY(task,token))""")
    keys = [_hold_key('ref',source,ref) for source,ref in
            db.execute('SELECT source,ref FROM business_refs WHERE task=? AND lead=?',(task,ident))]
    if row[0]:
        keys.append(_hold_key('code',row[0]))
    db.executemany('INSERT OR IGNORE INTO business_holds VALUES(?,?)',[(task,key) for key in keys])


def withdraw(db, task, ident, *, expected=None, confirm=False):
    with operation(db,task,expected,confirm):
        item = core.get(db,task,ident)
        require(item['origin']==core.BUSINESS_ORIGIN,'not_found')
        token = plan(db,task,['withdraw',ident])
        if expected is None:
            return dict(task=task,id=ident,plan_id=token,dry_run=True)
        require(token==expected,'plan_changed')
        hold(db,task,ident)
        first = item['status']
        db.execute("UPDATE leads SET status='withheld' WHERE id=?",(ident,))
        db.execute('INSERT INTO history VALUES(?,?,?,?,?)',(ident,first,'withheld',core.stamp(),'business_withdraw'))
        ledger.log(db,task,'business_withdraw',lead=ident,previous=first,current='withheld')
        return dict(task=task,id=ident,withdrawn=True)
