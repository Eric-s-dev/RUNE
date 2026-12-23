"""Local sales outcomes attached to a single approved evidence version."""
from datetime import date, timedelta
import assessment
import core
from core import require
import ledger


def validate_date(value):
    if value == '':
        return
    try:
        require(date.fromisoformat(value).isoformat()==value,'invalid_date')
    except (ValueError, TypeError):
        raise core.Problem('invalid_date') from None


def shortcut(name):
    today = date.today()
    offsets = {'tomorrow':1,'three_days':3,'monday':7-today.weekday()}
    require(name in offsets,'invalid_date')
    return (today+timedelta(days=offsets[name])).isoformat()


def _check(db,task,entry):
    require(isinstance(entry,dict) and set(entry)-{'note','next_contact'}=={'id','status','expected'},
            'invalid_follow')
    require(entry['status'] in core.FOLLOW,'invalid_follow')
    require(type(entry['expected']) is int and 0 <= entry['expected'] < 2**63-1,'invalid_version')
    if entry.get('note','')!='':
        assessment.validate_reason(entry['note'])
    validate_date(entry.get('next_contact',''))
    if core.is_company(db,task,entry['id']):
        require(db.via!='mcp','local_operator_required')
        if entry.get('note'):
            import business_input
            business_input.text(entry['note'],240)
    prior = core.get(db,task,entry['id']).get('follow')
    require(prior,'not_approved')
    require(prior['version']==entry['expected'],'stale_follow')
    return prior


def save(db,task,items):
    require(isinstance(items,list) and 1<=len(items)<=100,'invalid_batch')
    require(not db.in_transaction,'transaction_in_progress')
    with db:
        db.execute('BEGIN IMMEDIATE')
        now = write(db,task,items)
        db.check_store()
    return dict(updated=len(items),at=now)


def write(db,task,items,checked=None):
    """Caller holds the write lock. Sheet imports prefetch approved rows in chunks."""
    require(db.in_transaction,'transaction_required')
    now = core.stamp()
    db.execute("""CREATE TABLE IF NOT EXISTS followups(
        lead INTEGER PRIMARY KEY REFERENCES leads(id) ON DELETE CASCADE,
        status TEXT NOT NULL, note TEXT NOT NULL, version INTEGER NOT NULL, at TEXT NOT NULL)""")
    seen = set()
    for index,entry in enumerate(items,1):
        try:
            prior = _check(db,task,entry) if checked is None else checked[entry['id']]
            require(prior['version']==entry['expected'],'stale_follow')
            require(entry['id'] not in seen,'duplicate_id')
            seen.add(entry['id'])
        except core.Problem as error:
            error.details['row'] = index
            raise
        db.execute("""INSERT INTO followups VALUES(?,?,?,?,?) ON CONFLICT(lead)
                      DO UPDATE SET status=excluded.status,note=excluded.note,
                      version=excluded.version,at=excluded.at""",
                   (entry['id'],entry['status'],entry.get('note',prior['note']),entry['expected']+1,now))
        if 'next_contact' in entry:
            db.execute("""CREATE TABLE IF NOT EXISTS follow_dates(
                lead INTEGER PRIMARY KEY REFERENCES followups(lead) ON DELETE CASCADE,
                day TEXT NOT NULL)""")
            if entry['next_contact']:
                db.execute('INSERT OR REPLACE INTO follow_dates VALUES(?,?)',
                           (entry['id'],entry['next_contact']))
            else:
                db.execute('DELETE FROM follow_dates WHERE lead=?',(entry['id'],))
        ledger.log(db,task,'follow',lead=entry['id'],previous=prior['status'],current=entry['status'])
    return now
