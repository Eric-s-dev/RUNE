"""Approved summaries only. Local output is independent of page size and order."""
import csv
import hashlib
import io
import unicodedata

import core

SCHEMA = 'local-review.approved.v1'
TEXT_FILTERS = ('region', 'platform', 'query', 'alias', 'bio', 'since', 'until',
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
def approved(db, task, filters, *, agent=False):
    """One read snapshot. Reject overflow instead of emitting a partial set."""
    core.require(isinstance(filters, dict) and set(filters) <= set(FILTERS)
                 and all(type(v) is (int if k in NUMBER_FILTERS else str) for k,v in filters.items()),
                 'invalid_filter')
    where, values = core.matching(db, task, status='approved', **filters)
    ceiling = AGENT_ROWS if agent else MAX_ROWS
    byte_limit = AGENT_BYTES if agent else MAX_BYTES
    sql = """WITH chosen AS (
             SELECT id, status, score, evidence, reasons, observed""" + where + """
             ORDER BY id LIMIT ?)
             SELECT chosen.*, h.current AS reviewed_state, h.at AS reviewed_at
             FROM chosen LEFT JOIN history h ON h.rowid=(
             SELECT max(rowid) FROM history WHERE lead=chosen.id)
             ORDER BY chosen.id"""
    records = []
    used = 0
    cursor = db.execute(sql, values+[ceiling+1])
    try:
        for row in cursor:
            core.require(len(records) < ceiling, 'export_too_large')
            item = _summary(task, row)
            used += len(core.dumps(item).encode('utf-8'))
            core.require(used < byte_limit, 'export_too_large')
            records.append(item)
    finally:
        cursor.close()
    # Keep each parameter list well below SQLite's historical parameter limit.
    for start in range(0,len(records),500):
        core.check_intake_links(db,task,[item['id'] for item in records[start:start+500]])
    report = dict(schema=SCHEMA, task=task, status='approved', total=len(records),
                  items=records, items_sha256=core.digest(records))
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
    writer.writerow(COLUMNS)
    for item in report['items']:
        writer.writerow(_cell(item[key]) for key in COLUMNS)
    data = text.getvalue().encode('utf-8')
    core.require(len(data) <= MAX_BYTES, 'export_too_large')
    return data


def receipt(report, fmt, data):
    return dict(task=report['task'], status='approved', total=report['total'],
                format=fmt, bytes=len(data), sha256=hashlib.sha256(data).hexdigest(),
                items_sha256=report['items_sha256'])
