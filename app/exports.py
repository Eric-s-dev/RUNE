"""Approved summaries only. Local output is independent of page size and order."""
import csv
import hashlib
import io
import unicodedata

import core
import ledger

SCHEMA = 'local-review.approved.v1'
TEXT_FILTERS = ('follow', 'region', 'platform', 'query', 'alias', 'bio', 'since', 'until',
                'author_ref', 'work_url')
NUMBER_FILTERS = ('after_id', 'minimum')
FILTERS = TEXT_FILTERS + NUMBER_FILTERS
COLUMNS = ('task', 'id', 'status', 'platform', 'source_id', 'url', 'region',
           'language', 'published', 'observed_utc', 'reviewed_utc', 'heat',
           'score', 'topic_points', 'context_points', 'intent_points', 'excerpt',
           'excerpt_truncated', 'evidence_sha256')
COMPANY_COLUMNS = tuple('purchase_intent_score' if key=='score' else key for key in COLUMNS) + (
    'record_type','company_name','credit_code','match_status','match_score','match_excluded','match_version','match_as_of')
COMPANY_SCHEMA = 'local-review.company.approved.v1'
COMPANY_BATCH_SCHEMA = 'local-review.company.batch.v1'
MAX_ROWS = 2000
MAX_BYTES = 4 * 1024 * 1024
AGENT_ROWS = 100
AGENT_BYTES = 64 * 1024


def _summary(task, row):
    # A database with missing review evidence must not silently produce approvals.
    core.require(row['status'] == row['reviewed_state'] == 'approved'
                 and row['reviewed_at'], 'review_evidence_missing')
    evidence = core.review_evidence(core.decode(row['evidence']))
    points = core.decode(row['reasons'])['points']
    core.require(sum(points.values()) == row['score'], 'score_mismatch')
    text = evidence['text']
    if evidence.get('own_ad'):
        text = '[Own ad form] '+(text or '[No message]')
        if evidence.get('staff_note'):
            text += ' [Staff note] '+evidence['staff_note']
    if evidence['platform']==core.IG_INTERACTION:
        # Preserve the existing CSV and JSON schemas and hash the original evidence.
        text = '[Instagram interaction only. No marketing consent.] '+text
    return dict(task=task, id=row['id'], status='approved',
                platform=evidence['platform'], source_id=evidence.get('source_id'),
                url=evidence.get('url'), region=evidence.get('region'),
                language=evidence.get('language'), published=evidence.get('published'),
                observed_utc=row['observed'], reviewed_utc=row['reviewed_at'],
                heat=evidence.get('heat'), score=row['score'],
                topic_points=points['topics'], context_points=points['context'],
                intent_points=points['intent'], excerpt=text[:240],
                excerpt_truncated=len(text) > 240, evidence_sha256=core.digest(evidence))


def _company_item(db,task,item,current):
    import business
    import business_target
    fields = business.fields(db,task,item['id'])
    match = business_target.match(fields,current)
    item.update(record_type='company',company_name=fields['name'],credit_code=fields.get('credit_code'),
                purchase_intent_score=item.pop('score'),match_status='scored' if match else 'unscored',
                match_score=match['score'] if match else None,
                match_excluded=match['excluded'] if match else None,
                match_version=match['version'] if match else None,match_as_of=match['as_of'] if match else None)
    return item


def _columns(report):
    columns = COMPANY_COLUMNS if report['schema'] in (COMPANY_SCHEMA,COMPANY_BATCH_SCHEMA) else COLUMNS
    return columns+(('batch','follow') if 'batch' in report else ())


@core.consistent_read
def approved(db, task, filters, *, agent=False, limit=None, include_context=False, include_notes=False):
    """One read snapshot. Reject overflow instead of emitting a partial set."""
    core.require(isinstance(filters, dict) and set(filters) <= set(FILTERS)
                 and all(type(v) is (int if k in NUMBER_FILTERS else str) for k,v in filters.items()),
                 'invalid_filter')
    company = filters.get('platform')=='company'
    if company:
        import business_target
        current = business_target.show(db,task)
    where, values = core.matching(db, task, status='approved', **filters)
    ceiling = AGENT_ROWS if agent else MAX_ROWS
    byte_limit = AGENT_BYTES if agent else MAX_BYTES
    core.require(not (agent and include_notes) and type(include_notes) is bool
                 and type(include_context) is bool,'invalid_filter')
    if limit is not None:
        with core.validating('limit',f'1..{ceiling}'):
            core.require(type(limit) is int and 1 <= limit <= ceiling,'invalid_range')
        ceiling = limit
    sql = """WITH chosen AS (
             SELECT id, status, score, evidence, reasons, observed""" + where + """
             ORDER BY id LIMIT ?)
             SELECT chosen.*, h.current AS reviewed_state, h.at AS reviewed_at, h.note AS note
             FROM chosen LEFT JOIN history h ON h.rowid=(
             SELECT max(rowid) FROM history WHERE lead=chosen.id)
             ORDER BY chosen.id"""
    records = []
    report = dict(schema=COMPANY_SCHEMA if company else SCHEMA, task=task, status='approved', total=0,
                  items=records, items_sha256='0'*64)
    if include_context:
        report['include_context'] = True
    if include_notes:
        report['include_notes'] = True
    if limit is not None:
        report['next_after_id'] = None
    # Reserve space for the longest possible cursor and count. Account for
    # the exact UTF-8 size of each record and the separator in json.dumps.
    used = len(json_bytes(report)) + len(str(ceiling))-1 + (15 if limit is not None else 0)
    cursor = db.execute(sql, values+[ceiling+1])
    try:
        for row in cursor:
            if len(records) == ceiling:
                core.require(limit is not None, 'export_too_large')
                report['next_after_id'] = records[-1]['id']
                break
            item = _summary(task, row)
            if company:
                _company_item(db,task,item,current)
            if include_context:
                evidence = core.decode(row['evidence'])
                item.update(context=evidence.get('context'),context_truncated=evidence.get('context_truncated',False))
            if include_notes:
                item['note'] = row['note']
            used += len(core.dumps(item).encode('utf-8')) + (2 if records else 0)
            if used > byte_limit:
                core.require(limit is not None,'export_too_large')
                core.require(records,'export_item_too_large')
                report['next_after_id'] = records[-1]['id']
                break
            records.append(item)
    finally:
        cursor.close()
    # Keep each parameter list well below SQLite's historical parameter limit.
    for start in range(0,len(records),500):
        core.check_intake_links(db,task,[item['id'] for item in records[start:start+500]])
    report.update(total=len(records),items_sha256=core.digest(records))
    core.require(len(json_bytes(report)) <= byte_limit, 'export_too_large')
    return report


def json_bytes(report):
    return (core.dumps(report) + '\n').encode('utf-8')


def _cell(value):
    if value is None:
        return ''
    if type(value) is bool:
        return 'true' if value else 'false'
    if isinstance(value, str):
        # Defend against common formula prefixes, including width variants and
        # prefixes hidden after formatting marks. CSV is still for trusted viewers.
        for ch in unicodedata.normalize('NFKC', value):
            if ch in '\r\n\t=+-@':
                return "'" + value
            if not ch.isspace() and unicodedata.category(ch) != 'Cf':
                break
    return value


def serialize(report, fmt):
    core.require(fmt in ('json', 'csv'), 'unknown_format')
    if fmt == 'json':
        return json_bytes(report)
    text = io.StringIO(newline='')
    writer = csv.writer(text, quoting=csv.QUOTE_ALL, lineterminator='\r\n')
    columns = _columns(report)
    if report.get('include_context'):
        columns += ('context','context_truncated')
    if report.get('include_notes'):
        columns += ('note',)
    writer.writerow(columns)
    for item in report['items']:
        writer.writerow(_cell(item[key]) for key in columns)
    data = text.getvalue().encode('utf-8')
    core.require(len(data) <= MAX_BYTES, 'export_too_large')
    return data


def receipt(report, fmt, data):
    cursor = {k:report[k] for k in ('next_after_id','batch','remaining','skipped') if k in report}
    return dict(**cursor, task=report['task'], status='approved', total=report['total'],
                format=fmt, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                items_sha256=report['items_sha256'])


def _batch_tables(db):
    db.execute("""CREATE TABLE IF NOT EXISTS approval_batches(
                  batch INTEGER PRIMARY KEY, task TEXT NOT NULL REFERENCES tasks(name),
                  at TEXT NOT NULL, total INTEGER NOT NULL)""")
    # Use local history length as the version. Global history rowids order
    # current events but can change after a VACUUM or be reused after purge.
    db.execute("""CREATE TABLE IF NOT EXISTS approval_members(
                  lead INTEGER REFERENCES leads(id) ON DELETE CASCADE,
                  version INTEGER NOT NULL, batch INTEGER NOT NULL REFERENCES approval_batches(batch),
                  PRIMARY KEY(lead,version))""")
    db.execute("CREATE INDEX IF NOT EXISTS by_batch ON approval_members(batch)")


def _eligible(db,task,batch=None,*,company=False):
    scope,params = ledger.visible(db,task)
    membership = 'NOT EXISTS' if batch is None else 'EXISTS'
    extra = '' if batch is None else ' AND m.batch=?'
    platform = 'company' if company else ''
    sql = f""" FROM leads l
              LEFT JOIN history h ON h.rowid=(SELECT max(rowid) FROM history WHERE lead=l.id)
              WHERE l.task=? AND l.status='approved'{scope}{core.company_scope(platform,column='l.origin')}
              AND {membership} (SELECT 1 FROM approval_members m WHERE m.lead=l.id
              AND m.version=(SELECT count(*) FROM history WHERE lead=l.id){extra})"""
    return sql,[task]+params+([] if batch is None else [batch])


def _assemble(db,task,batch,where,params,count,limit,original=None,*,company=False):
    if company:
        import business_target
        current = business_target.show(db,task)
    state = ("coalesce((SELECT f.status FROM followups f WHERE lead=l.id),'waiting')"
             if ledger.exists(db,'followups') else "'waiting'")
    sql = f"""SELECT l.id,l.status,l.observed,l.evidence,l.score,l.reasons,
              h.at AS reviewed_at,h.current AS reviewed_state,{state} AS follow,
              (SELECT count(*) FROM history WHERE lead=l.id) AS version""" + where
    records,members = [],[]
    report = dict(schema=COMPANY_BATCH_SCHEMA if company else 'local-review.batch.v1',task=task,batch=batch,status='approved',
                  total=0,remaining=0,skipped=0,items=records,items_sha256='0'*64)
    # Reserve enough space to replay in either format after a follow-up edit.
    used = len(json_bytes(report)) + 3*len(str(original or count))
    csv_size = len(serialize(report,'csv'))
    columns = _columns(report)
    longest = max(core.FOLLOW,key=len)
    buf = io.StringIO(newline='')
    writer = csv.writer(buf,quoting=csv.QUOTE_ALL,lineterminator='\r\n')
    for row in db.execute(sql+' ORDER BY h.rowid LIMIT ?',params+[limit]):
        item = dict(_summary(task,row),batch=batch,follow=longest)
        if company:
            _company_item(db,task,item,current)
        used += len(core.dumps(item).encode()) + (2 if records else 0)
        buf.seek(0)
        buf.truncate()
        writer.writerow(_cell(item[key]) for key in columns)
        csv_size += len(buf.getvalue().encode())
        if max(used,csv_size)>MAX_BYTES:
            core.require(original is None and records,'export_item_too_large')
            break
        item['follow'] = row['follow']
        records.append(item)
        members.append((item['id'],row['version'],batch))
    for start in range(0,len(records),500):
        core.check_intake_links(db,task,[i['id'] for i in records[start:start+500]])
    report.update(total=len(records),items_sha256=core.digest(records),
                  remaining=count-len(records) if original is None else 0,
                  skipped=0 if original is None else original-len(records))
    return report,members


def new_batch(db,task,*,limit=None,company=False):
    ceiling = MAX_ROWS if limit is None else limit
    core.require(type(ceiling) is int and 1<=ceiling<=MAX_ROWS,'invalid_range')
    core.require(not db.in_transaction,'transaction_in_progress')
    with db:
        db.execute('BEGIN IMMEDIATE')
        core.config(db,task)
        _batch_tables(db)
        where,params = _eligible(db,task,company=company)
        count = db.execute('SELECT count(*)'+where,params).fetchone()[0]
        if not count:
            db.rollback()
            return None
        batch = db.execute('INSERT INTO approval_batches(task,at,total) VALUES(?,?,0)',
                           (task,core.stamp())).lastrowid
        if company:
            db.execute("""CREATE TABLE IF NOT EXISTS approval_company_batches(
                       batch INTEGER PRIMARY KEY REFERENCES approval_batches(batch) ON DELETE CASCADE)""")
            db.execute('INSERT INTO approval_company_batches VALUES(?)',(batch,))
        report,members = _assemble(db,task,batch,where,params,count,ceiling,company=company)
        db.executemany('INSERT INTO approval_members VALUES(?,?,?)',members)
        db.execute('UPDATE approval_batches SET total=? WHERE batch=?',(len(members),batch))
        ledger.log(db,task,'batch',amount=len(members),receipt=str(batch))
        db.check_store()
    return report


@core.consistent_read
def batches(db,task,*,before=None,company=False):
    core.config(db,task)
    core.require(before is None or core.in_range('id',before),'invalid_cursor')
    if not ledger.exists(db,'approval_batches'):
        return []
    if ledger.exists(db,'approval_company_batches'):
        restriction = ' AND batch '+('IN' if company else 'NOT IN')+' (SELECT batch FROM approval_company_batches)'
    elif company:
        return []
    else:
        restriction = ''
    return [dict(row) for row in db.execute("SELECT batch,at,total FROM approval_batches "
            "WHERE task=? AND (? IS NULL OR batch<?)"+restriction+" ORDER BY batch DESC LIMIT 20",
            (task,before,before))]


@core.consistent_read
def replay(db,task,batch,*,company=False):
    core.config(db,task)
    core.require(core.in_range('id',batch) and ledger.exists(db,'approval_batches'),'not_found')
    row = db.execute('SELECT total FROM approval_batches WHERE task=? AND batch=?',(task,batch)).fetchone()
    core.require(row,'not_found')
    is_company = ledger.exists(db,'approval_company_batches') and bool(db.execute(
        'SELECT 1 FROM approval_company_batches WHERE batch=?',(batch,)).fetchone())
    core.require(is_company==company,'not_found')
    where,params = _eligible(db,task,batch,company=company)
    report,_ = _assemble(db,task,batch,where,params,row[0],row[0],original=row[0],company=company)
    return report
