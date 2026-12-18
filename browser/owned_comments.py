"""Instagram Login. No commenter identity fields, replies or mutation routes."""
from base64 import b32encode
from collections import Counter

import core
from core import require
from adapters.common import array, iso, numeric_id, obj, token
import intake
import ledger

VERSION='/v27.0/'
SOURCE='instagram_interaction'
BASIS='owned-media-interaction-review-only'
MEDIA_FIELDS='id,media_type,timestamp,owner'
COMMENT_FIELDS='id,text,timestamp'
PAGE_SIZE=20
PAGES=2


# Keys are untrusted too. Only literal schema names may be printed, never an
# arbitrary identifier even if it happens to look like a well-formed field.
FIELD_NAMES=frozenset('id user_id username name owner media_type media_product_type timestamp '
                      'data paging summary from text replies parent_id user hidden like_count '
                      'caption permalink comments extra account_type media_url fields'.split())


def value_type(value):
    return {dict:'object',list:'array',str:'string',int:'integer',float:'number',
            bool:'boolean',type(None):'null'}.get(type(value),'other')


class ShapeError(core.Problem):
    def __init__(self,kind,record,missing=(),extra=(),invalid=()):
        super().__init__(kind)
        if not isinstance(record,dict):
            self.diagnostic=dict(received_type=value_type(record))
            return
        known=sorted(FIELD_NAMES.intersection(extra))
        self.diagnostic=dict(missing=sorted(missing),
                             extra={key:value_type(record[key]) for key in known},
                             invalid={key:value_type(record[key]) for key in invalid})
        if len(extra)>len(known):
            self.diagnostic['redacted_keys']=len(extra)-len(known)


def check(record,kind,required,optional=None):
    if not isinstance(record,dict):
        raise ShapeError(kind,record)
    schema={**required,**(optional or {})}
    missing=required.keys()-record.keys()
    extra=record.keys()-schema.keys()
    invalid=[k for k,t in schema.items() if k in record and not isinstance(record[k],t)]
    if missing or extra or invalid:
        raise ShapeError(kind,record,missing,extra,invalid)


def field(record,key,parse,kind):
    try:
        return parse(record[key])
    except core.Problem:
        raise ShapeError(kind,record,invalid=[key]) from None


def account(get):
    data=get(VERSION+'me',fields='user_id')
    if isinstance(data,dict) and set(data)=={'data'}:
        if not isinstance(data['data'],list) or len(data['data'])!=1:
            raise ShapeError('invalid_account',data,invalid=['data'])
        data=data['data'][0]
    check(data,'invalid_account',dict(user_id=str),dict(id=str))
    # Instagram Login can provide both a node ID and a professional user ID.
    user=field(data,'user_id',numeric_id,'invalid_account')
    return user,field(data,'id',numeric_id,'invalid_account') if 'id' in data else user


def pages(get, node, edge, fields):
    route=VERSION+numeric_id(node)+'/'+edge
    params=dict(fields=fields,limit=PAGE_SIZE)
    seen=set()
    for index in range(PAGES):
        payload=get(route,**params)
        check(payload,'unexpected_fields',dict(data=list),dict(paging=dict))
        yield from array(payload['data'],PAGE_SIZE)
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
        check(item,'missing_owner_or_fields',dict(id=str,media_type=str,timestamp=str,owner=object))
        owner=item['owner']
        if not isinstance(owner,dict):
            raise ShapeError('owner_mismatch',item,invalid=['owner'])
        check(owner,'owner_mismatch',dict(id=str))
        if field(owner,'id',numeric_id,'owner_mismatch') not in (user,node):
            raise ShapeError('owner_mismatch',owner,invalid=['id'])
        ident=field(item,'id',numeric_id,'missing_owner_or_fields')
        choice=core.digest(['media',user,node,ident])
        require(choice not in media,'duplicate_media')
        if item['media_type'] not in ('IMAGE','VIDEO','CAROUSEL_ALBUM'):
            raise ShapeError('invalid_media',item,invalid=['media_type'])
        published=field(item,'timestamp',iso,'invalid_time')
        media[choice]=(ident,dict(media=choice,kind=item['media_type'],published=published))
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
    skipped=Counter()
    for item in pages(get,ident,'comments',COMMENT_FIELDS):
        # Check identity and other unexpected fields even on non-text comments.
        check(item,'unexpected_comment_fields',dict(id=str,timestamp=str),
              dict(text=(str,type(None))))
        key=field(item,'id',numeric_id,'unexpected_comment_fields')
        require(key not in seen,'duplicate_comment')
        seen.add(key)
        published=field(item,'timestamp',iso,'invalid_time')
        text=item.get('text')
        if text is None:
            skipped['missing_text']+=1
            continue
        if not text.strip():
            skipped['empty_text']+=1
            continue
        # Opaque reference stable across edits for withdrawal. No native IDs in the task.
        ref=b32encode(bytes.fromhex(core.digest([choice,key]))).decode().rstrip('=').lower()
        # Reuse the actual intake checks one row at a time. A visitor's words
        # are never an access decision, even if a web heuristic matches.
        if '@' in text or '＠' in text:
            blocked+=1
            continue
        try:
            row=intake._validate(dict(source_id='ig-'+ref,text=text,published=published),
                                 core.IG_INTERACTION)
        except core.Problem as error:
            if str(error)=='sensitive_or_markup':
                blocked+=1
            elif str(error) in ('login_required','challenge','access_denied','rate_limited'):
                skipped['barrier_text']+=1
            else:
                skipped['unsafe_text']+=1
            continue
        # 'allowed' covers only the operator-confirmed local review purpose.
        rows.append(dict(submission_ref=row['source_id'],permission='allowed',
                         service_request=row['text'],published=published))
    return dict(rows=rows,blocked=blocked,skipped=dict(skipped))


def retention(db,task):
    core.config(db,task)
    days=ledger.retention_days(db,task)
    require(days and days<=30,'set_retention_first')
    return days


def review(db, task, result, approve):
    retention(db,task)
    counts=dict(blocked=result['blocked'],skipped=result['skipped'])
    if not result['rows']:
        return dict(added=0,**counts)
    batch=intake.Batch(core.dumps(result['rows']),'json')
    preview=[]
    plan=batch.run(db,task,SOURCE,BASIS,preview_rows=preview)
    # Review every potentially stored character. Never expose a held row.
    for entry in preview:
        if entry['outcome']=='would_add':
            entry['excerpt']=batch.rows[entry['row']-1][1]['text']
    plan.update(**counts,purpose=BASIS,preview=preview)
    if not approve(plan):
        return dict(cancelled=True,added=0,**counts)
    applied=batch.run(db,task,SOURCE,BASIS,expected=plan['plan_id'],
                      before_write=lambda: retention(db,task))
    return dict(applied,**counts)
