"""Approved summaries only. Local output is independent of page size and order."""
import csv
import hashlib
import io
import unicodedata

import core

SCHEMA = 'local-review.approved.v1'
TEXT_FILTERS = ('follow', 'region', 'platform', 'query', 'alias', 'bio', 'since', 'until',
                'author_ref', 'work_url')
NUMBER_FILTERS = ('after_id', 'minimum')
FILTERS = TEXT_FILTERS + NUMBER_FILTERS
COLUMNS = ('task', 'id', 'status', 'platform', 'source_id', 'url', 'region',
           'language', 'published', 'observed_utc', 'reviewed_utc', 'heat',
           'score', 'topic_points', 'context_points', 'intent_points', 'excerpt',
           'excerpt_truncated', 'evidence_sha256')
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


@core.consistent_read
def approved(db, task, filters, *, agent=False, limit=None, include_context=False, include_notes=False):
    """One read snapshot. Reject overflow instead of emitting a partial set."""
    core.require(isinstance(filters, dict) and set(filters) <= set(FILTERS)
                 and all(type(v) is (int if k in NUMBER_FILTERS else str) for k,v in filters.items()),
                 'invalid_filter')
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
    report = dict(schema=SCHEMA, task=task, status='approved', total=0,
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
    columns = COLUMNS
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
    cursor = {k:report[k] for k in ('next_after_id',) if k in report}
    return dict(**cursor, task=report['task'], status='approved', total=report['total'],
                format=fmt, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                items_sha256=report['items_sha256'])
