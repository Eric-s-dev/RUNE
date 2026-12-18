"""Instagram Login. No commenter identity fields, replies or mutation routes."""
from base64 import b32encode

import core
from core import require
from adapters.common import array, iso, numeric_id, obj, token
from adapters.meta import graph_error
import intake
import ledger
import selection

VERSION='/v27.0/'
SOURCE='instagram_interaction'
BASIS='owned-media-interaction-review-only'
MEDIA_FIELDS='id,media_type,timestamp,owner'
COMMENT_FIELDS='id,text,timestamp'
PAGE_SIZE=20
PAGES=2


def account(get):
    data=obj(get(VERSION+'me',fields='user_id'))
    graph_error(data)
    if set(data)=={'data'}:
        rows=array(data['data'],1)
        require(rows,'missing_account')
        data=obj(rows[0])
    require('user_id' in data and set(data)<={'user_id','id'},'invalid_account')
    # Instagram Login can provide both a node ID and a professional user ID.
    return numeric_id(data['user_id']),numeric_id(data.get('id',data['user_id']))


def pages(get, node, edge, fields):
    route=VERSION+numeric_id(node)+'/'+edge
    params=dict(fields=fields,limit=PAGE_SIZE)
    seen=set()
    for index in range(PAGES):
        payload=obj(get(route,**params))
        graph_error(payload)
        require(set(payload)<={'data','paging'},'unexpected_fields')
        for item in array(payload.get('data'),PAGE_SIZE):
            yield obj(item)
        paging=obj(payload.get('paging',{}))
        if 'next' not in paging or index+1==PAGES:
            return
        after=token(obj(paging.get('cursors')).get('after'))
        require(after not in seen,'invalid_pagination')
        seen.add(after)
        params['after']=after


def catalog(get):
    user,node=account(get)
    media={}
    for item in pages(get,user,'media',MEDIA_FIELDS):
        require(set(item)==set(MEDIA_FIELDS.split(',')),'missing_owner_or_fields')
        owner=obj(item['owner'])
        require(set(owner)=={'id'} and numeric_id(owner['id']) in (user,node),'owner_mismatch')
        ident=numeric_id(item['id'])
        choice=core.digest(['media',user,node,ident])
        require(choice not in media,'duplicate_media')
        require(item['media_type'] in ('IMAGE','VIDEO','CAROUSEL_ALBUM'),'invalid_media')
        media[choice]=(ident,dict(media=choice,kind=item['media_type'],published=iso(item['timestamp'])))
    return media


def read(get, choice):
    owned=catalog(get)
    if choice is None:
        return dict(media=[display for _,display in owned.values()])
    require(choice in owned,'media_not_owned_or_out_of_window')
    ident=owned[choice][0]
    rows=[]
    blocked=0
    seen=set()
    for item in pages(get,ident,'comments',COMMENT_FIELDS):
        require(set(item)==set(COMMENT_FIELDS.split(',')),'unexpected_comment_fields')
        key=numeric_id(item['id'])
        require(key not in seen,'duplicate_comment')
        seen.add(key)
        published=iso(item['timestamp'])
        text=core.clean(item['text'],4000)
        barrier=selection.barrier(text)
        require(not barrier,barrier)
        if selection.RISK.search(core.norm(text)) or '@' in core.norm(text):
            blocked+=1
            continue
        # Opaque reference stable across edits for withdrawal. No native IDs in the task.
        ref=b32encode(bytes.fromhex(core.digest([choice,key]))).decode().rstrip('=').lower()
        # 'allowed' covers only the operator-confirmed local review purpose.
        rows.append(dict(submission_ref='ig-'+ref,permission='allowed',
                         service_request=text,published=published))
    return dict(rows=rows,blocked=blocked)


def retention(db,task):
    core.config(db,task)
    days=ledger.retention_days(db,task)
    require(days and days<=30,'set_retention_first')
    return days


def review(db, task, result, approve):
    retention(db,task)
    if not result['rows']:
        return dict(added=0,blocked=result['blocked'])
    batch=intake.Batch(core.dumps(result['rows']),'json')
    preview=[]
    plan=batch.run(db,task,SOURCE,BASIS,preview_rows=preview)
    # Review every potentially stored character. Never expose a held row.
    for entry in preview:
        if entry['outcome']=='would_add':
            entry['excerpt']=batch.rows[entry['row']-1][1]['text']
    plan.update(blocked=result['blocked'],purpose=BASIS,preview=preview)
    if not approve(plan):
        return dict(cancelled=True,added=0)
    return batch.run(db,task,SOURCE,BASIS,expected=plan['plan_id'],
                     before_write=lambda: retention(db,task))
