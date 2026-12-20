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
    errors = []
    for n,row in enumerate(rows,1):
        require(n <= intake.MAX_ROWS,'expected_1_to_500')
        try:
            fields = intake._mapped(row,mapping,'ticket_ref',len(FIELDS))
            ref = fields['ticket_ref']
            group = groups.setdefault(ref,dict(lines=[],hold='',unknown=False,customer=[]))
            group['lines'].append(n)
            permission = fields['permission'] or 'unknown'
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
                with core.validating('role','customer, staff or system'):
                    require(role=='customer','invalid_role')
                group['customer'].append((n,fields))
        except Problem as err:
            errors.append(core.row_problem(n,err))
    if errors:
        for group in groups.values():
            if group['customer'] and not group['hold'] and not group['unknown']:
                _snapshot(group,core.SUPPORT_PREFIX+'check',errors,mapping)
        core.reject_rows(errors)
    require(groups,'expected_1_to_500')
    for group in groups.values():
        if group['hold'] or group['unknown']:
            group['customer'].clear()
    return groups,n,ignored


def _snapshot(group,platform,errors,mapping):
    """Validate every eligible turn before deriving a complete customer history."""
    turns,lines = {},{}
    revision = None
    before = len(errors)
    for n,fields in group['customer']:
        try:
            with core.validating('revision','one common positive integer up to 9 digits'):
                rev = _number(fields.get('revision'),'invalid_revision')
                require(revision is None or rev==revision,'mixed_revisions')
                revision = rev
            with core.validating('turn','positive integer up to 9 digits'):
                turn = _number(fields.get('turn'),'invalid_turn')
            data = {k:fields[k] for k in ('region','language','published','url') if fields.get(k)}
            data.update(source_id=fields['ticket_ref'],text=fields.get('message',''))
            record = intake._validate(data,platform,customer=True)
            with core.validating('turn','unique turn number or identical duplicate'):
                require(turn not in turns or turns[turn]==record,'turn_conflict')
            turns[turn] = record
            lines[turn] = n
        except Problem as err:
            if err.details.get('field')=='text':
                err.details['field']='message'
            errors.append(intake._issue(n,err,mapping))
    order = sorted(turns)
    metadata = {}
    previous = ''
    for turn in order:
        row = turns[turn]
        for key in ('region','url'):
            if key in row and row[key]!=metadata.setdefault(key,row[key]):
                errors.append(core.row_problem(lines[turn],Problem('mixed_ticket_metadata'),
                              key,'one common value per ticket'))
        if 'published' in row:
            instant = core.instant(row['published'])
            if instant < previous:
                errors.append(core.row_problem(lines[turn],Problem('turn_time_conflict'),
                              'published','nondecreasing timestamps in turn order'))
            previous = max(previous,instant)
    if len(errors)!=before:
        return None
    latest = dict(turns[order[-1]],**metadata)
    if len(order)>1:
        context = '\n'.join(turns[i]['text'] for i in order[:-1])
        latest['context'] = context
    # Every turn was validated separately. The combined history is for matching only.
    # Detect edits to any customer message or its provenance. Staff and system
    # messages never form part of the business record or ticket revision identity.
    identity = core.digest([[i,turns[i]] for i in order])
    return revision,order,latest,identity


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
        self.mapping = mapping or {}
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
            initialized,registry = core.check_intake_links(db,task)
            intake._check_namespace(db,task,platform,initialized)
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
            errors = []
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
                    snapshot = _snapshot(group,platform,errors,self.mapping)
                    if snapshot is None:
                        continue
                    revision,turns,record,identity = snapshot
                    for line,fields in group['customer']:
                        if core.chat_contact(fields['message']):
                            counts.setdefault('possible_contact_rows',[]).append(line)
                    counts['repeated_turns'] += len(group['customer'])-len(turns)
                    outcome.update(revision=revision,customer_turns=turns)
                    current = _current(db,task,key,registry)
                    if current and (revision < current['revision'] or
                                    (revision==current['revision'] and current['identity']=='')):
                        # An expired current revision retains just a watermark against replay.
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
                        if current and revision<=current['revision']:
                            errors.extend(core.row_problem(line,Problem('revision_conflict'),
                                          'revision','higher revision for changed content')
                                          for line,_ in group['customer'])
                            continue
                        if current and current['lead'] is not None:
                            approved = current['status']=='approved'
                            counts['would_replace'] += 1
                            counts['approved_to_replace'] += int(approved)
                            outcome['replace'] = dict(revision=current['revision'],approved=approved)
                            replacements.append((current['lead'],current['status'],current['review']))
                        score = core.score(record,cfg)
                        fingerprint = None
                        if isinstance(score,str):
                            reason = score
                        else:
                            # Returning to older wording is a new review, not revival
                            # of an approval for a previous revision.
                            base = core.fingerprint(record)
                            fingerprint = core.digest(['case-v1',base,revision,identity])
                            if len(record.get('context','')) > 1024:
                                record = dict(record,context=record['context'][-1024:],context_truncated=True)
                                outcome['context_truncated'] = True
                            prepared.append(((record,score,fingerprint),key))
                            counts['would_add'] += 1
                            core.preview_add(outcome,score,counts)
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

            core.reject_rows(errors)
            plan = core.digest(['support-v2', db.store_id,task,created,cfg,scope,basis,last,self.content_id,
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
