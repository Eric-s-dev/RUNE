"""Current review and sales outcomes for visible form submissions."""
import csv
import io
import json

import core
import exports
import ledger

THRESHOLD = 30
COUNTS = ('leads','own_ad','pending','unmatched','approved','rejected',*core.FOLLOW)
COLUMNS = ('source','campaign','missing_campaign',*COUNTS,'reviewed','approval_rate','win_rate',
           'approval_small_sample','win_small_sample','small_sample')


@core.consistent_read
def summary(db, task, *, group_by='campaign', since='', until='', limit=None, offset=0):
    core.config(db,task)
    core.require(group_by in ('source','campaign'),'invalid_filter')
    core.require(core.in_range('offset',offset) and (limit is None or core.in_range('limit',limit)),
                 'invalid_range')
    core.check_intake_links(db,task)
    scope,params = ledger.visible(db,task)
    start,end = [core.instant(value) if value!='' else '' for value in (since,until)]
    core.require(not start or not end or start<end,'invalid_range')
    for op,value in (('>=',start),('<',end)):
        if value:
            scope += f' AND coalesce(published_utc,observed){op}?'
            params.append(value)
    outcome = ("(SELECT status FROM followups WHERE lead=id)" if ledger.exists(db,'followups') else 'NULL')
    rows = db.execute(f"""SELECT substr(origin,8),evidence,status,{outcome} FROM leads
                          WHERE task=? AND origin LIKE 'intake:%' AND origin NOT LIKE 'intake:support:%'
                          AND status!='withheld'"""+scope,[task]+params)
    groups = {}
    total = 0
    for source,raw,status,follow in rows:
        record = json.loads(raw)
        campaign = (record.get('campaign') or '') if group_by=='campaign' else ''
        key = (source,campaign)
        if key not in groups:
            groups[key] = dict.fromkeys(COUNTS,0)
        group = groups[key]
        total += 1
        group['leads'] += 1
        group['own_ad'] += bool(record.get('own_ad'))
        group[status] += 1
        if status=='approved':
            group[follow or 'waiting'] += 1
    items = []
    for source,name in sorted(groups)[offset:None if limit is None else offset+limit]:
        row = groups[source,name]
        n = row['leads']
        reviewed = row['approved'] + row['rejected']
        missing = group_by=='campaign' and not name
        items.append(dict(row,source=source,campaign='未记录' if missing else name,missing_campaign=missing,
                          reviewed=reviewed,approval_rate=row['approved']/reviewed if reviewed else None,
                          win_rate=row['won']/n,approval_small_sample=reviewed<THRESHOLD,
                          win_small_sample=n<THRESHOLD,small_sample=reviewed<THRESHOLD or n<THRESHOLD))
    return dict(task=task,group_by=group_by,since=since,until=until,total=total,groups=len(groups),
                offset=offset,items=items,small_sample_below=THRESHOLD,
                denominators=dict(approval_rate='approved + rejected',win_rate='leads'),
                warning='Fewer than 30 reviewed for approval or 30 leads for wins. Compare only unflagged rates.' if any(r['small_sample'] for r in items) else '')


def csv_bytes(report):
    text = io.StringIO(newline='')
    writer = csv.writer(text,quoting=csv.QUOTE_ALL)
    writer.writerow((*COLUMNS,'warning'))
    for row in report['items']:
        warnings = []
        if row['approval_small_sample']:
            warnings.append('Not reviewed' if not row['reviewed'] else 'Approval: fewer than 30 reviewed')
        if row['win_small_sample']:
            warnings.append('Wins: fewer than 30 leads')
        writer.writerow([exports._cell(row[k]) for k in COLUMNS]+[' / '.join(warnings)])
    return text.getvalue().encode()
