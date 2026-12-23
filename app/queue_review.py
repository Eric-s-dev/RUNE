"""Page-scoped desk reviews and single-session, compare-before-undo receipts."""
import secrets

import core
from core import require
import ledger


def _revision(db,task,ids):
    # A changed and then restored status still leaves a distinct history.
    slots = ','.join('?' for _ in ids)
    scope,params = ledger.visible(db,task)
    rows = list(db.execute(f"""SELECT *, (SELECT count(*) FROM history WHERE lead=id)
                          FROM leads WHERE task=? AND id IN ({slots})
                          AND status!='withheld'"""+scope+' ORDER BY id',[task]+ids+params))
    require(len(rows)==len(ids),'stale_page')
    state = [tuple(r) for r in rows]
    for table in ('followups','assessments','ad_notes'):
        if ledger.exists(db,table):
            state.extend(tuple(r) for r in db.execute(
                f'SELECT * FROM {table} WHERE lead IN ({slots}) ORDER BY lead',ids))
    return core.digest(state)


def snapshot(db,task,args,page):
    ids = [row['id'] for row in page['items']]
    revision = [args,ids,page['total'],_revision(db,task,ids)]
    if args.get('platform')=='company':
        import business
        import business_target
        revision.append(business_target.show(db,task))
        revision.append([business.fields(db,task,i) for i in ids])
    return core.digest(revision)


def targets(db,task,args,version,status,ids=None,expected=None):
    require(status in core.STATES,'invalid_transition')
    page = core.search(db,task,desk_search=True,**args)
    require(version==snapshot(db,task,args,page),'stale_page')
    items = {r['id']:r for r in page['items']}
    if ids is None:
        require(status!='pending' and expected is None,'invalid_transition')
        ids = [i for i,row in items.items() if row['status']!=status]
    else:
        require(len(set(ids))==len(ids) and all(i in items for i in ids),'stale_page')
        require(expected in core.REVIEW_FROM and expected!=status,'invalid_transition')
        require(all(items[i]['status']==expected for i in ids),'stale_page')
    require(1<=len(ids)<=100,'invalid_ids')
    return [items[i] for i in ids]


def change(db,task,args,version,status,ids=None,expected=None,note='',advance=False):
    core.clean(note,300,True)
    require(not db.in_transaction,'transaction_in_progress')
    with db:
        db.execute('BEGIN IMMEDIATE')
        rows = targets(db,task,args,version,status,ids,expected)
        changes = [(r['id'],r['status'],status) for r in rows]
        ids = [i for i,_,_ in changes]
        next_id = None
        if advance:
            require(len(ids)==1,'invalid_ids')
            before = core.search(db,task,desk_search=True,**args)
            pos = [r['id'] for r in before['items']].index(ids[0])
            next_page = dict(args,offset=args['offset']+pos+1,limit=1)
            after = core.search(db,task,desk_search=True,**next_page)['items']
            if after:
                next_id = after[0]['id']
        confirmed = []
        if advance and status=='approved' and rows[0].get('possible_refusal'):
            require(db.via!='mcp','local_operator_required')
            confirmed = [r[0] for r in db.execute(
                "SELECT field FROM ad_notes WHERE lead=? AND decision='possible'",ids)]
            db.execute("UPDATE ad_notes SET decision='allow' WHERE lead=? AND decision='possible'",ids)
            ledger.log(db,task,'note_allow',lead=ids[0])
        core.review_changes(db,task,changes,note)
        return dict(args=args,changes=changes,confirmed=confirmed,revision=_revision(db,task,ids),
                    token=secrets.token_hex(20),next_id=next_id)


def restore(db,task,undo):
    require(not db.in_transaction,'transaction_in_progress')
    with db:
        db.execute('BEGIN IMMEDIATE')
        core.config(db,task)
        changes = [(i,new,old) for i,old,new in undo['changes']]
        require(undo['revision']==_revision(db,task,[i for i,_,_ in changes]),'stale_page')
        core.review_changes(db,task,changes)
        if undo['confirmed']:
            ident = changes[0][0]
            db.executemany("UPDATE ad_notes SET decision='possible' WHERE lead=? AND field=?",
                           [(ident,field) for field in undo['confirmed']])
            ledger.log(db,task,'note_undo',lead=ident)
