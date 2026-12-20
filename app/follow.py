"""Local sales outcomes attached to a single approved evidence version."""
import assessment
import core
from core import require
import ledger


def _check(db,task,entry):
    require(isinstance(entry,dict) and set(entry)-{'note'}=={'id','status','expected'},
            'invalid_follow')
    require(entry['status'] in core.FOLLOW,'invalid_follow')
    require(type(entry['expected']) is int and 0 <= entry['expected'] < 2**63-1,'invalid_version')
    if entry.get('note','')!='':
        assessment.validate_reason(entry['note'])
    prior = core.get(db,task,entry['id']).get('follow')
    require(prior,'not_approved')
    require(prior['version']==entry['expected'],'stale_follow')
    return prior


def save(db,task,items):
    require(isinstance(items,list) and 1<=len(items)<=100,'invalid_batch')
    require(not db.in_transaction,'transaction_in_progress')
    with db:
        db.execute('BEGIN IMMEDIATE')
        now = core.stamp()
        db.execute("""CREATE TABLE IF NOT EXISTS followups(
            lead INTEGER PRIMARY KEY REFERENCES leads(id) ON DELETE CASCADE,
            status TEXT NOT NULL, note TEXT NOT NULL, version INTEGER NOT NULL, at TEXT NOT NULL)""")
        seen = set()
        for index,entry in enumerate(items,1):
            try:
                prior = _check(db,task,entry)
                require(entry['id'] not in seen,'duplicate_id')
                seen.add(entry['id'])
            except core.Problem as error:
                error.details['row'] = index
                raise
            db.execute("""INSERT INTO followups VALUES(?,?,?,?,?) ON CONFLICT(lead)
                          DO UPDATE SET status=excluded.status,note=excluded.note,
                          version=excluded.version,at=excluded.at""",
                       (entry['id'],entry['status'],entry.get('note',prior['note']),entry['expected']+1,now))
            ledger.log(db,task,'follow',lead=entry['id'],previous=prior['status'],current=entry['status'])
        db.check_store()
    return dict(updated=len(items),at=now)
