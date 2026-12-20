"""Permission-aware intake of minimal, operator-provided form exports. No remote I/O."""
import hashlib
import io
import re
from pathlib import Path

import core
import selection
import ledger
from core import Problem, require

FIELDS = ('source_id', 'permission', 'text', 'context', 'region', 'language', 'published', 'url')
DEFAULT = {k:k for k in FIELDS}
DEFAULT.update(source_id='submission_ref', text='service_request')
LIMIT = 1024 * 1024
MAX_ROWS = core.MAX_INPUT_ROWS
HOLD = ('declined', 'withdrawn')
SAMPLES = {
    'inquiries':'40629d4decf7963cb71108d67a991fd4e90e93a1cf53193b9b2dca365b2a9af7',
    'withdrawals':'6ef6546d51c2bb164dade39e6842be1c5d4909dbe0768791a8fd84eee706b73c',
}


def sample(name):
    return pinned_csv(name, SAMPLES)


def pinned_csv(name, samples):
    require(name in samples and re.fullmatch('[a-z-]+',name), 'invalid_sample')
    path = Path(__file__).resolve().parents[1]/'examples'/(name+'.csv')
    require(path.resolve() == path and path.is_file() and path.stat().st_size <= 16384, 'sample_changed')
    raw = path.read_bytes().replace(b'\r\n', b'\n')
    require(hashlib.sha256(raw).hexdigest() == samples[name], 'sample_changed')
    return raw.decode('utf-8')


def source_name(source):
    require(len(core.tag(source)) <= 30, 'invalid_source')
    selection.excerpt(source, 30)
    return core.INTAKE_PREFIX + source


def _header(value):
    clean = selection.excerpt(value, 64)
    require(clean == clean.strip() and clean.isprintable(), 'invalid_header')
    return clean


def _keys(header, mapping, *, ref='source_id', limit=len(FIELDS)):
    require(0 < len(header) <= limit, 'invalid_header')
    require(len({core.norm(_header(k)) for k in header}) == len(header), 'invalid_header')
    lookup = {v:k for k,v in mapping.items()}
    require(set(header) <= set(lookup), 'unexpected_column')
    require({mapping[ref], mapping['permission']} <= set(header), 'missing_column')
    return lookup


def _raw_rows(raw, fmt, *, limit=len(FIELDS)):
    if fmt == 'json':
        items = core.decode(raw)
        if isinstance(items, dict):
            items = [items]
        core.check_batch(items)
        for item in items:
            yield item
        return
    require(fmt in ('csv', 'tsv'), 'invalid_format')
    stream = io.StringIO(raw,newline='')
    reader = core.csv_records(stream,fmt)
    names = next(reader, [])
    require(names and len(names) <= limit and len(set(names)) == len(names), 'invalid_header')
    for n,fields in enumerate(reader,1):
        if n>MAX_ROWS:
            core.check_row_count(n+sum(1 for _ in reader))
        yield dict(zip(names, fields)) if len(fields)==len(names) else Problem('invalid_csv')


def _mapped(item,mapping,ref,limit):
    with core.validating('columns','unique mapped text columns including reference and permission'):
        if isinstance(item,Problem):
            raise item
        require(isinstance(item,dict),'invalid_form')
        lookup = _keys(list(item),mapping,ref=ref,limit=limit)
    fields = {}
    for key,value in item.items():
        with core.validating(core.column_name(key),'text cell'):
            require(isinstance(value,str),'non_text_cell')
        fields[lookup[key]] = value
    with core.validating(core.column_name(mapping[ref]),'[a-z0-9][a-z0-9_-]{0,63}'):
        require(re.fullmatch('[a-z0-9][a-z0-9_-]{0,63}',fields[ref]),'invalid_reference')
    with core.validating(core.column_name(mapping['permission']),'allowed, unknown, declined, withdrawn or blank'):
        require(fields['permission'] in ('','allowed','unknown',*HOLD),'invalid_permission')
    return fields


def _issue(n,err,mapping):
    issue = core.row_problem(n,err)
    key = issue['field']
    if key in mapping:
        issue['field'] = core.column_name(mapping[key])
    return issue


def _prepare(raw, fmt, mapping):
    require(isinstance(raw, str) and len(raw.encode('utf-8')) <= LIMIT, 'size_limit')
    if mapping is None:
        mapping = DEFAULT
    require(isinstance(mapping, dict) and {'source_id', 'permission'} <= set(mapping) <= set(FIELDS),
            'invalid_mapping')
    names = [core.norm(_header(v)) for v in mapping.values()]
    require(len(set(names)) == len(names), 'invalid_mapping')
    return _collect(_raw_rows(raw.removeprefix('\ufeff'),fmt),mapping,
                    lambda item:_mapped(item,mapping,'source_id',len(FIELDS)))


def _collect(items,mapping,convert,numbers=None):
    rows = []
    refusals = {}
    undecided = set()
    errors, lines = [], []
    for n, item in enumerate(items,1):
        require(numbers is not None or n <= MAX_ROWS, 'expected_1_to_500')
        if numbers is not None:
            n = numbers[n-1]
        try:
            r = convert(item)
            ref = r['source_id']
            permission = r.pop('permission') or 'unknown'
            if permission in HOLD:
                # A refusal takes priority over all permitted versions, irrespective of order.
                if ref not in refusals or permission == 'withdrawn':
                    refusals[ref] = permission
            elif permission == 'unknown':
                undecided.add(ref)
            rows.append((permission, r if permission == 'allowed' else {'source_id':ref}))
            lines.append(n)
        except Problem as exc:
            errors.append(core.row_problem(n,exc))
    if errors:
        # Rows with explicit sheet positions have not been redacted or
        # time-normalized yet. Do not run strict form checks on those cells.
        if numbers is not None:
            core.reject_rows(errors)
        for n,(permission,row) in zip(lines,rows):
            if permission=='allowed' and row['source_id'] not in refusals.keys() | undecided:
                try:
                    _validate(row,core.INTAKE_PREFIX+'check',customer=True)
                except Problem as exc:
                    errors.append(_issue(n,exc,mapping))
        core.reject_rows(errors)
    require(rows, 'expected_1_to_500')
    for permission, row in rows:
        ref = row['source_id']
        if ref in refusals or ref in undecided:
            row.clear()
            row['source_id'] = ref
    return rows, refusals, undecided


def _validate(row, platform, *, customer=False, sheet=False):
    with core.validating('text','nonblank customer message up to 4000 characters'):
        require(sheet or row.get('text'), 'missing_text')
    for key, value in row.items():
        if value == '' or key in ('published','source_id'):
            continue
        if key in ('text','context'):
            size = 4000 if key=='text' else 1024
            with core.validating(key,f'plain text up to {size} characters, without contacts, secrets or markup'):
                selection.excerpt(core.input_lines({key:value})[key],size,check_digits=not sheet)
                if not customer:
                    # Non-form consumers retain the existing page safeguards.
                    reason = selection.barrier(value)
                    if reason:
                        raise Problem(reason)
                    core.safe_prefix(value)
            continue
        if key == 'url':
            with core.validating(key,core.URL_FORMAT):
                selection.url(value)
                selection.excerpt(value,1024,check_digits=False)
            continue
        with core.validating(key,'printable label up to 64 characters without surrounding spaces or formula prefix'):
            require(value.isprintable() and value.strip()==value and len(value)<=64, 'invalid_label')
            selection.excerpt(value,64)
            core.safe_prefix(value)
    return core.record(dict(row, platform=platform),warn_only=sheet,allow_empty=sheet)


def _initialized(db):
    return core.intake_schema(db)[0]


def _create_tables(db):
    # Keep DDL inside the same transaction as the first confirmed batch. No executescript.
    db.execute("""CREATE TABLE intake_keys(lead INTEGER PRIMARY KEY REFERENCES leads(id),
                  task TEXT NOT NULL REFERENCES tasks(name), ref TEXT NOT NULL)""")
    db.execute("CREATE INDEX intake_by_key ON intake_keys(task,ref)")
    db.execute("""CREATE TABLE intake_holds(task TEXT NOT NULL REFERENCES tasks(name),
                  ref TEXT NOT NULL, at TEXT NOT NULL, reason TEXT NOT NULL, PRIMARY KEY(task,ref))""")
    db.execute("""CREATE TABLE intake_log(id INTEGER PRIMARY KEY, task TEXT NOT NULL REFERENCES tasks(name),
                  at TEXT NOT NULL, source TEXT NOT NULL, summary TEXT NOT NULL)""")


@core.consistent_read
def log(db, task, *, source=None, kind='form'):
    core.config(db, task)
    if not _initialized(db):
        return []
    sql = 'SELECT id,at,source,summary FROM intake_log WHERE task=?'
    params = [task]
    if source is not None:
        source_name(source)
        sql += ' AND source=?'
        require(kind in ('form','support'), 'invalid_intake_kind')
        params.append('support:'+source if kind=='support' else source)
    return [dict(id=row[0], at=row[1], source=row[2], **core.decode(row[3]))
            for row in db.execute(sql+' ORDER BY id DESC LIMIT 100', params)]


def _check_namespace(db, task, platform, initialized):
    # Older generic imports could name an arbitrary platform, including the
    # now reserved prefix. A hold cannot cover those untracked records. Fail
    # before either preview or apply, without trying to guess their permission.
    sql = 'SELECT l.evidence FROM leads l WHERE l.task=? AND instr(l.evidence,?)>0'
    if initialized:
        sql += ' AND NOT EXISTS (SELECT 1 FROM intake_keys k WHERE k.lead=l.id AND k.task=l.task)'
    for row in db.execute(sql,(task,core.dumps(platform))):
        stored = core.decode(row[0])
        require(isinstance(stored,dict) and stored.get('platform') != platform, 'source_conflict')


def _scope(db, task, source, rows, refusals, initialized, numbers=None):
    keys = {r['source_id']:core.digest([task,source,r['source_id']]) for _,r in rows}
    prior, affected, impact = set(), [], {}
    if initialized:
        for ref, digest in keys.items():
            if db.execute('SELECT 1 FROM intake_holds WHERE task=? AND ref=?',
                          (task,digest)).fetchone():
                prior.add(ref)
            elif ref in refusals:
                versions = [tuple(row) for row in db.execute(
                    """SELECT l.id,l.status,(SELECT max(rowid) FROM history WHERE lead=l.id)
                       FROM intake_keys k JOIN leads l ON l.id=k.lead AND l.task=k.task
                       WHERE k.task=? AND k.ref=? AND l.status!='withheld' ORDER BY l.id""", (task,digest))]
                affected.extend(versions)
                impact[ref] = versions
    pending = [(keys[ref],reason) for ref,reason in refusals.items() if ref not in prior]
    # Assign the impact to the first row carrying the effective (strongest) refusal.
    # Only row numbers and counts leave the CLI. Never echo an input reference there.
    changes = {}
    for n,(permission,item) in (enumerate(rows,1) if numbers is None else zip(numbers,rows)):
        ref = item['source_id']
        if ref in prior or permission != refusals.get(ref) or ref in changes:
            continue
        versions = impact.get(ref,())
        changes[ref] = dict(row=n, would_hide=len(versions),
                            approved_to_hide=sum(status=='approved' for _,status,_ in versions))
    return keys, prior, affected, pending, {c['row']:c for c in changes.values()}


def _hide(db, task, affected, when, reason):
    for ident,status,_ in affected:
        require(db.execute("UPDATE leads SET status='withheld' WHERE id=? AND task=? AND status=?",
                          (ident,task,status)).rowcount == 1, 'plan_changed')
        db.execute("INSERT INTO history VALUES(?,?,?,?,?)",
                   (ident,status,'withheld',when,reason))
        ledger.log(db,task,reason,lead=ident,previous=status,current='withheld')


def _apply(db, task, source, basis, prepared, affected, pending, summary):
    when = core.stamp()
    if 'confirmation' in summary:
        summary['confirmation']['at'] = when
    for digest,reason in pending:
        db.execute('INSERT INTO intake_holds VALUES(?,?,?,?)', (task,digest,when,reason))
    _hide(db,task,affected,when,'intake_hold')
    for assessed,ref in prepared:
        outcome = core._insert(db,task,[assessed],'intake:'+source,basis)
        require(outcome['added'] == 1, 'plan_changed')
        linked = db.execute("""INSERT INTO intake_keys(lead,task,ref)
                            SELECT id,task,? FROM leads WHERE task=? AND fingerprint=?""",
                            (ref,task,assessed[2]))
        require(linked.rowcount == 1, 'plan_changed')
    db.execute('INSERT INTO intake_log(task,at,source,summary) VALUES(?,?,?,?)',
               (task,when,source,core.dumps(summary)))
    ledger.log(db,task,'intake',amount=summary['received'],receipt=summary['applied_plan'])


def process(db, task, source, basis, raw, fmt='csv', mapping=None, *, expected=None,
            confirm_holds=False, preview_rows=None):
    """Default to read-only planning. Bind the batch, mapping, rules and current review state."""
    batch = Batch(raw, fmt, mapping)
    return batch.run(db, task, source, basis, expected=expected,
                     confirm_holds=confirm_holds, preview_rows=preview_rows)


class Batch:
    """Parsed once in memory. Exclude raw uploads and refused text from the pending preview."""
    sheet = None
    numbers = None

    def __init__(self, raw, fmt, mapping=None):
        self.rows, self.refusals, self.undecided = _prepare(raw, fmt, mapping)
        self.content_id = core.digest([raw, fmt, mapping])
        self.fmt = fmt
        self.mapping = mapping or DEFAULT

    def run(self, db, task, source, basis, *, expected=None, confirm_holds=False, preview_rows=None,
            before_write=None, confirm_batch=False):
        return _process(db, task, source, basis, self, expected, confirm_holds, preview_rows, before_write, confirm_batch)


def _check_plan(db, expected, confirm_holds):
    require(not db.in_transaction, 'transaction_in_progress')
    require(expected is None or (isinstance(expected, str) and
            re.fullmatch('[0-9a-f]{64}', expected)), 'invalid_plan_id')
    require(type(confirm_holds) is bool and (not confirm_holds or expected is not None),
            'preview_required')


def _process(db, task, source, basis, batch, expected, confirm_holds, preview_rows, before_write, confirm_batch):
    _check_plan(db,expected,confirm_holds)
    statement = batch.sheet.get('statement') if batch.sheet else None
    require(type(confirm_batch) is bool and (not confirm_batch or (statement and expected is not None)),
            'row_permission' if expected is not None else 'preview_required')
    platform = source_name(source)
    selection.excerpt(basis, 240)
    rows, refusals, undecided = batch.rows, batch.refusals, batch.undecided
    with db:
        db.execute('BEGIN' if expected is None else 'BEGIN IMMEDIATE')
        cfg = core.config(db, task)
        created = db.execute("SELECT created FROM tasks WHERE name=?", (task,)).fetchone()[0]
        initialized,_ = core.check_intake_links(db,task)
        _check_namespace(db,task,platform,initialized)
        if batch.sheet:
            import calls
            calls.resolve(db,task,source,batch)
            refusals,undecided = batch.refusals,batch.undecided
        keys, prior, affected, pending, changes = _scope(db,task,source,rows,refusals,initialized,batch.numbers)
        revision = db.execute("SELECT max(id) FROM intake_log WHERE task=? AND source=?",
                              (task,source)).fetchone()[0] if initialized else None
        counts = dict(received=len(rows), would_add=0, duplicates=0, filtered={},
                      new_holds=len(pending), would_hide=len(affected),
                      approved_to_hide=sum(status=='approved' for _,status,_ in affected))
        outcomes, prepared, first, snippets = [], [], {}, []
        bindings = {}
        if batch.sheet and initialized and batch.key_check:
            from collections import Counter
            occurrences = Counter(r['source_id'] for _,r in rows)
            logs = db.execute('SELECT summary FROM intake_log WHERE task=? AND source=?',(task,source))
            ad_only = all(core.decode(r[0]).get('kind')=='leads' for r in logs)
        errors = []
        numbered = enumerate(rows,1) if batch.numbers is None else zip(batch.numbers,rows)
        for n,(permission,input_row) in numbered:
            ref = input_row['source_id']
            outcome = dict(row=n)
            snippet = ''
            reason = None
            if permission != 'allowed':
                reason = permission
            elif ref in prior or ref in refusals:
                # Never cache the content of a previously blocked reference in a desk preview.
                input_row.clear()
                if batch.sheet:
                    batch.extras[n].clear()
                input_row['source_id'] = ref
                reason = 'withheld'
            elif ref in undecided:
                reason = 'unknown'
            else:
                try:
                    record = _validate(input_row,platform,customer=True,sheet=bool(batch.sheet))
                except Problem as err:
                    errors.append(_issue(n,err,batch.mapping))
                    continue
                if batch.sheet:
                    # Already projected and checked above. The strict number gate
                    # would reject preserved business identifiers such as PO numbers.
                    for field,value in batch.extras[n].items():
                        if field!='_seal':
                            with core.validating(field,'plain text up to 1024 characters'):
                                selection.excerpt(core.input_lines({'context':value})['context'],1024,check_digits=False)
                    record.update(batch.extras[n])
                    if batch.sheet['mode']=='own_ad':
                        record['own_ad'] = True
                        if not record['text']:
                            record['no_message'] = True
                    assessed = record,core.score(record,cfg),core.fingerprint(record)
                else:
                    if any(core.chat_contact(record.get(k,'')) for k in ('text','context')):
                        counts.setdefault('possible_contact_rows',[]).append(n)
                    assessed = core._assess(cfg,[record],'intake:'+source,basis)[0]
                _, score, fingerprint = assessed
                if isinstance(score, str):
                    reason = score
                elif ledger.erased(db,task,fingerprint):
                    reason = 'erased'
                elif fingerprint in first:
                    counts['duplicates'] += 1
                    outcome.update(outcome='duplicate_in_batch', first_row=first[fingerprint])
                elif db.execute("SELECT 1 FROM leads WHERE task=? AND fingerprint=?",
                                (task,fingerprint)).fetchone():
                    require(initialized and db.execute(
                        """SELECT 1 FROM intake_keys k JOIN leads l ON l.id=k.lead AND l.task=k.task
                           WHERE k.task=? AND k.ref=? AND l.fingerprint=?""",
                        (task, keys[ref], fingerprint)).fetchone(), 'source_conflict')
                    counts['duplicates'] += 1
                    outcome.update(outcome='already_stored')
                    # An older version could not bind a contact sheet. Only the operator's
                    # first confirmed, unique re-upload can establish this baseline.
                    if batch.sheet and batch.key_check and ad_only and occurrences[ref]==1:
                        scope,params = ledger.visible(db,task)
                        found = db.execute('SELECT id,evidence FROM leads WHERE task=? AND fingerprint=? '
                                           "AND status IN ('approved','pending','unmatched')"+scope,
                                           [task,fingerprint]+params).fetchone()
                        if found:
                            old = core.decode(found[1])
                            if '_seal' not in old:
                                old['_seal'] = record['_seal']
                                bindings[found[0]] = core.dumps(old)
                                counts.setdefault('bind_original_rows',[]).append(n)
                else:
                    first[fingerprint] = n
                    counts['would_add'] += 1
                    core.preview_add(outcome,score,counts)
                    prepared.append((assessed,keys[ref]))
                    snippet = record['text'][:160]
                    if record.get('staff_note'):
                        outcome['staff_note'] = True
                        snippet = record['staff_note'][:160]
            if reason:
                counts['filtered'][reason] = counts['filtered'].get(reason,0)+1
                outcome.update(outcome='filtered',reason=reason)
            if n in changes:
                outcome['new_hold'] = changes[n]
            if batch.sheet:
                header = batch.sheet['header_row']
                outcome['sheet_row'] = n+header
                if 'first_row' in outcome:
                    outcome['first_sheet_row'] = outcome['first_row']+header
                if 'new_hold' in outcome:
                    outcome['new_hold']['sheet_row'] = n+header
            outcomes.append(outcome)
            if preview_rows is not None:
                snippets.append(dict(outcome, ref=ref, excerpt=snippet))
        if batch.sheet:
            for error in errors:
                error['sheet_row'] = error['row']+batch.sheet['header_row']
            if batch.skipped:
                counts.update(received=len(rows)+len(batch.skipped),skipped_count=len(batch.skipped),
                              skipped_rows=batch.skipped)
                for skip in batch.skipped:
                    reason = skip['reason']
                    counts['filtered'][reason] = counts['filtered'].get(reason,0)+1
                    outcomes.append(dict(skip,outcome='filtered'))
                outcomes.sort(key=lambda r:r['row'])
        core.reject_rows(errors)
        if batch.sheet:
            counts['sheet'] = batch.sheet
            counts['redacted'] = len(batch.sheet['redacted_rows'])
        plan = core.digest(['rune-intake-v2', db.store_id, task,created,cfg,source,basis,revision,
                            batch.content_id,counts,outcomes,affected,pending])
        if expected is None:
            if preview_rows is not None:
                preview_rows.extend(snippets)
            return dict(counts, task=task,source=source,dry_run=True,rows=outcomes,plan_id=plan)
        require(expected == plan, 'plan_changed')
        require(not pending or confirm_holds, 'confirm_holds_required')
        require(not statement or confirm_batch,'confirm_batch_required')
        counts.pop('sheet',None)
        counts['added'] = counts.pop('would_add')
        counts['hidden'] = counts.pop('would_hide')
        counts['approved_hidden'] = counts.pop('approved_to_hide')
        summary = dict(counts, format=batch.fmt, applied_plan=plan, basis_sha256=core.digest(basis))
        if batch.sheet:
            summary.update(kind='leads',encoding=batch.sheet['encoding'],permission='per_row')
            if batch.sheet['not_permission']:
                summary['not_permission'] = batch.sheet['not_permission']
            if statement:
                summary.update(permission='confirmed',confirmation=dict(statement=statement))
        # The lock may have taken time. Recheck the desk ticket on this connection
        # after BEGIN IMMEDIATE and plan evaluation, before any DDL or mutation.
        if before_write is not None:
            before_write()
        if batch.sheet and batch.key_check:
            import adkey
            adkey.bind(db,batch.key_check)
            db.executemany('UPDATE leads SET evidence=? WHERE id=?',[(v,k) for k,v in bindings.items()])
        if not initialized:
            _create_tables(db)
        _apply(db, task, source, basis, prepared, affected, pending, summary)
        if batch.sheet:
            calls.save_times(db,task,source,batch)
        return dict(summary, task=task, source=source)
