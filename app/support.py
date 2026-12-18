"""Import operator-curated, versioned support tickets. No mailbox or platform access."""
import re

import core
import intake
import selection
from core import Problem, require

FIELDS = ('ticket_ref','permission','revision','turn','role','message','region','language','published','url')
SAMPLES = {
    'cases':'1379d2d0d8fec8c88cec813251470fe7a8d213c63c64ee2161d730b435ad3eac',
    'case-updates':'15c6bffdf3980df4a3752fd1360cb6d4892f42fcf57333a3e6d22439d8c3e81d',
    'case-withdrawals':'8c049603b19af2e5cbb2c587312739848bc1006a3f202875809c0b501e3745c9',
}


def sample(name):
    return intake.pinned_csv(name,SAMPLES)


def _number(value, error):
    require(isinstance(value,str) and re.fullmatch('[1-9][0-9]{0,8}',value),error)
    return int(value)


def _group(raw,fmt,mapping):
    require(isinstance(raw,str) and len(raw.encode('utf-8')) <= intake.LIMIT, 'size_limit')
    if mapping is None:
        mapping = {k:k for k in FIELDS}
    require(isinstance(mapping,dict) and {'ticket_ref','permission'} <= set(mapping) <= set(FIELDS),
            'invalid_mapping')
    names = [core.norm(intake._header(v)) for v in mapping.values()]
    require(len(set(names)) == len(names),'invalid_mapping')
    groups = {}
    ignored = 0
    rows = intake._raw_rows(raw.removeprefix('\ufeff'),fmt,limit=len(FIELDS))
    for n,row in enumerate(rows,1):
        require(n <= 500,'expected_1_to_500')
        try:
            keys = intake._keys(list(row),mapping,ref='ticket_ref',limit=len(FIELDS))
            require(all(isinstance(v,str) for v in row.values()),'non_text_cell')
            fields = {keys[k]:v for k,v in row.items()}
            ref = fields['ticket_ref']
            require(re.fullmatch('[a-z0-9][a-z0-9_-]{0,63}',ref),'invalid_reference')
            selection.excerpt(ref,64)
            group = groups.setdefault(ref,dict(lines=[],hold='',unknown=False,customer=[]))
            group['lines'].append(n)
            permission = fields['permission'] or 'unknown'
            require(permission in ('allowed','unknown',*intake.HOLD),'invalid_permission')
            role = fields.get('role','')
            # Explicit ticket-level holds win, including rows without any message.
            if permission in intake.HOLD:
                if not group['hold'] or permission=='withdrawn':
                    group['hold'] = permission
            elif role in ('staff','system'):
                ignored += 1
            elif permission=='unknown' and role in ('customer',''):
                group['unknown'] = True
            else:
                require(role=='customer','invalid_role')
                group['customer'].append((n,fields))
        except Problem as err:
            raise Problem(f'row_{n}:{err}') from None
    require(groups,'expected_1_to_500')
    for group in groups.values():
        if group['hold'] or group['unknown']:
            group['customer'].clear()
    return groups,n,ignored


def _snapshot(group,platform):
    """Validate individual turns first, then use only the newest message for intent."""
    turns = {}
    revision = None
    for n,fields in group['customer']:
        try:
            rev = _number(fields.get('revision'),'invalid_revision')
            require(revision is None or rev==revision,'mixed_revisions')
            revision = rev
            turn = _number(fields.get('turn'),'invalid_turn')
            data = {k:fields[k] for k in ('region','language','published','url') if fields.get(k)}
            data.update(source_id=fields['ticket_ref'],text=fields.get('message',''))
            record = intake._validate(data,platform)
            require(turn not in turns or turns[turn]==record,'turn_conflict')
            turns[turn] = record
        except Problem as err:
            raise Problem(f'row_{n}:{err}') from None
    order = sorted(turns)
    latest = dict(turns[order[-1]])
    for key in ('region','url'):
        values = {r[key] for r in turns.values() if key in r}
        require(len(values)<=1,'mixed_ticket_metadata')
        if values:
            latest[key] = values.pop()
    times = [core.instant(turns[i]['published']) for i in order if 'published' in turns[i]]
    require(times==sorted(times),'turn_time_conflict')
    if len(order)>1:
        context = '\n'.join(turns[i]['text'] for i in order[:-1])
        require(len(context)<=1024,'context_too_long')
        latest['context'] = context
    latest.pop('platform')
    record = intake._validate(latest,platform)
    # Detect edits to any customer message or its provenance. Staff and system
    # messages never form part of the business record or ticket revision identity.
    identity = core.digest([[i,turns[i]] for i in order])
    return revision,order,record,identity


def _has_registry(db, initialized):
    exists = bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' "
                             "AND name='support_cases'").fetchone())
    if exists:
        require(initialized,'incomplete_intake_schema')
    elif initialized:
        require(not db.execute("SELECT 1 FROM intake_log WHERE source LIKE 'support:%' LIMIT 1").fetchone(),
                'incomplete_intake_schema')
    return exists


def _create_registry(db):
    db.execute("""CREATE TABLE support_cases(
                  task TEXT NOT NULL REFERENCES tasks(name), ref TEXT NOT NULL,
                  revision INTEGER NOT NULL, identity TEXT NOT NULL,
                  turns TEXT NOT NULL, lead INTEGER UNIQUE REFERENCES leads(id),
                  PRIMARY KEY(task,ref))""")


def _current(db,task,key,exists):
    if not exists:
        return None
    row = db.execute("""SELECT c.revision,c.identity,c.lead,l.status,
                        (SELECT max(rowid) FROM history WHERE lead=c.lead) AS review
                        FROM support_cases c LEFT JOIN leads l ON l.id=c.lead AND l.task=c.task
                        WHERE c.task=? AND c.ref=?""",(task,key)).fetchone()
    # The registry and the linked review queue must agree. Dropping a single
    # registry row must never let another revision bypass the replacement gate.
    linked = db.execute("""SELECT k.lead,l.status FROM intake_keys k LEFT JOIN leads l
                           ON l.id=k.lead AND l.task=k.task WHERE k.task=? AND k.ref=?""",
                        (task,key))
    active = [item[0] for item in linked if item[1]!='withheld']
    if row is None:
        require(not db.execute("SELECT 1 FROM intake_keys WHERE task=? AND ref=? LIMIT 1",
                               (task,key)).fetchone(),'source_conflict')
    elif row['lead'] is None:
        require(not active,'source_conflict')
    else:
        require(row['status'] in core.STATES and active==[row['lead']],'source_conflict')
    return dict(row) if row else None


def _store(db,task,changes):
    for key,revision,identity,turns,lead,fingerprint in changes:
        if fingerprint:
            row = db.execute("""SELECT k.lead FROM intake_keys k JOIN leads l ON k.lead=l.id
                                WHERE k.task=? AND k.ref=? AND l.task=k.task AND l.fingerprint=?""",
                             (task,key,fingerprint)).fetchone()
            require(row,'plan_changed')
            lead = row[0]
        db.execute("""INSERT INTO support_cases(task,ref,revision,identity,turns,lead)
                      VALUES(?,?,?,?,?,?) ON CONFLICT(task,ref) DO UPDATE SET
                      revision=excluded.revision,identity=excluded.identity,
                      turns=excluded.turns,lead=excluded.lead""",
                   (task,key,revision,identity,core.dumps(turns),lead))


class Batch:
    """One operator-provided snapshot per ticket, scoped separately from forms."""
    def __init__(self,raw,fmt,mapping=None):
        self.groups,self.count,self.ignored = _group(raw,fmt,mapping)
        self.content_id = core.digest([raw,fmt,mapping])
        self.fmt = fmt
        self.rows = []
        self.refusals = {}
        for ref,group in self.groups.items():
            if group['hold']:
                permission = self.refusals[ref] = group['hold']
            elif group['unknown']:
                permission = 'unknown'
            else:
                permission = 'allowed' if group['customer'] else 'no_customer'
            self.rows.append((permission,dict(source_id=ref)))

    def run(self,db,task,source,basis,*,expected=None,confirm_holds=False,confirm_updates=False,
            preview_rows=None,before_write=None):
        intake._check_plan(db,expected,confirm_holds)
        require(type(confirm_updates) is bool and (not confirm_updates or expected is not None),
                'preview_required')
        intake.source_name(source)
        selection.excerpt(basis,240)
        scope = 'support:'+source
        platform = core.SUPPORT_PREFIX+source
        with db:
            db.execute('BEGIN' if expected is None else 'BEGIN IMMEDIATE')
            cfg = core.config(db,task)
            created = db.execute('SELECT created FROM tasks WHERE name=?',(task,)).fetchone()[0]
            initialized = intake._initialized(db)
            intake._check_namespace(db,task,platform,initialized)
            registry = _has_registry(db,initialized)
            keys,prior,affected,pending,holds = intake._scope(db,task,scope,self.rows,
                                                             self.refusals,initialized)
            last = db.execute('SELECT max(id) FROM intake_log WHERE task=? AND source=?',
                              (task,scope)).fetchone()[0] if initialized else None
            counts = dict(input_rows=self.count,ignored_replies=self.ignored,repeated_turns=0,
                          received=len(self.rows),would_add=0,duplicates=0,filtered={},
                          new_holds=len(pending),would_hide=len(affected),
                          approved_to_hide=sum(status=='approved' for _,status,_ in affected),
                          would_replace=0,approved_to_replace=0)
            outcomes, snippets, prepared, replacements, changes = [], [], [], [], []
            for n,(permission,entry) in enumerate(self.rows,1):
                ref = entry['source_id']
                key = keys[ref]
                group = self.groups[ref]
                outcome = dict(row=n,input_rows=group['lines'])
                snippet = ''
                reason = None
                if ref in prior:
                    group['customer'].clear()
                    reason = 'withheld'
                elif permission!='allowed':
                    reason = permission
                else:
                    revision,turns,record,identity = _snapshot(group,platform)
                    counts['repeated_turns'] += len(group['customer'])-len(turns)
                    outcome.update(revision=revision,customer_turns=turns)
                    current = _current(db,task,key,registry)
                    if current and revision < current['revision']:
                        reason = 'stale_revision'
                    elif current and identity == current['identity']:
                        if current['lead'] is None:
                            # A filtered revision leaves only a digest, never a stored lead.
                            reason = core.score(record,cfg)
                            require(isinstance(reason,str),'source_conflict')
                        else:
                            counts['duplicates'] += 1
                            outcome['outcome'] = 'already_stored'
                        if revision > current['revision']:
                            changes.append((key,revision,identity,turns,current['lead'],None))
                    else:
                        require(not current or revision>current['revision'],'revision_conflict')
                        if current and current['lead'] is not None:
                            approved = current['status']=='approved'
                            counts['would_replace'] += 1
                            counts['approved_to_replace'] += int(approved)
                            outcome['replace'] = dict(revision=current['revision'],approved=approved)
                            replacements.append((current['lead'],current['status'],current['review']))
                        _,score,base = core._assess(cfg,[record],'intake:'+scope,basis)[0]
                        fingerprint = None
                        if isinstance(score,str):
                            reason = score
                        else:
                            # Returning to older wording is a new review, not revival
                            # of an approval for a previous revision.
                            fingerprint = core.digest(['case-v1',base,revision,identity])
                            prepared.append(((record,score,fingerprint),key))
                            counts['would_add'] += 1
                            outcome.update(outcome='would_add',score=score[0],points=score[1]['points'])
                            snippet = record['text'][:160]
                        changes.append((key,revision,identity,turns,None,fingerprint))
                if reason:
                    counts['filtered'][reason] = counts['filtered'].get(reason,0)+1
                    outcome.update(outcome='filtered',reason=reason)
                if n in holds:
                    outcome['new_hold'] = holds[n]
                outcomes.append(outcome)
                if preview_rows is not None:
                    snippets.append(dict(outcome,ref=ref,excerpt=snippet))

            plan = core.digest(['support-v1',task,created,cfg,scope,basis,last,self.content_id,
                                counts,outcomes,affected,pending,replacements,changes])
            if expected is None:
                if preview_rows is not None:
                    preview_rows.extend(snippets)
                return dict(counts,task=task,source=scope,dry_run=True,rows=outcomes,plan_id=plan)
            require(plan==expected,'plan_changed')
            require(not pending or confirm_holds,'confirm_holds_required')
            require(not replacements or confirm_updates,'confirm_updates_required')
            for name in ('add','hide','replace'):
                key = {'add':'added','hide':'hidden','replace':'replaced'}[name]
                counts[key] = counts.pop('would_'+name)
                if name!='add':
                    counts['approved_'+key] = counts.pop('approved_to_'+name)
            summary = dict(counts,format=self.fmt,applied_plan=plan,basis_sha256=core.digest(basis))
            if before_write is not None:
                before_write()
            if not initialized:
                intake._create_tables(db)
            if not registry:
                _create_registry(db)
            intake._hide(db,task,replacements,core.stamp(),'support_revision')
            intake._apply(db,task,scope,basis,prepared,affected,pending,summary)
            _store(db,task,changes)
            return dict(summary,task=task,source=scope)
