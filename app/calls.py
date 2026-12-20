"""Local advertising safety checks. Only return the matched instruction."""
import re
import unicodedata

_STOP = re.compile(
    r'(?:拒绝|谢绝|不同意|不希望|不愿意?|不想|不接受|不允许|不要|不必|不用|无需|不得|禁止|停止|请勿|勿|别)'
    r'(?:再|被|给我|给他|给她|给客户|给本人|任何|继续|向我|电话|主动|通过电话|打电话|进行|来){0,5}'
    r'(?:联系|联络|回访|拨打|来电|致电|打扰|骚扰|(?:接[听收]|收到)(?:短信|电话|营销信息)|发(?:送)?(?:消息|信息|短信)|打(?:电话|给我|过来|了|$)(?!折))'
    r'|免?打扰模式|勿扰|免打扰|退订|取消订阅|撤[销回](?:授权|同意)|(?:联系|电话|回访|营销)(?:拒绝|禁止|勿扰)'
    r'|\b(?:(?:do not|don.t|dont|not to|never|no more|stop|no|refuses? to receive|asked to stop) '
    r'(?:ever )?(?:contact(?:ing)?|phon(?:e|ing)|call(?:s|ing)?|text(?:s|ing)?|email(?:s|ing)?|disturb|reach out)'
    r'|(?:doesn.t|does not|don.t|do not) want (?:to be )?(?:contacted|called|calls|contact)'
    r'|remove (?:me|us|them) from (?:your |the )?(?:mailing |call |contact )?list'
    r'|withdrawn? consent|consent withdrawn|unsubscrib(?:e|ed)|opt(?:ed)?[ -]out|dnc)\b'
    r'|(?:전화|연락|문자|메시지|수신|마케팅|광고|상담|동의|구독)(?:을|를|은|는)?'
    r'(?:다시)?(?:하지마|하지말|보내지마|보내지말|금지|사절|거부|거절요청|차단|철회|취소|원(?:하지|치)않|하지않기를)'
    ,re.I)
_EXCEPTION = re.compile(
    r'(?:今天|后来|现在|又|重新).{0,8}(?:主动|问价|同意联系|要求回电)|(?:之前|曾经).{0,8}(?:现在|现已).*同意'
    r'|(?:上午|下午|晚上|周末|暂时|今天|现在|工作时间|\d+点前).{0,3}(?:别|请勿|不要)'
    r'|\b(?:not unsubscribed|opted back in|do not call (?:before|after|until|during|on|at|today))\b'
    r'|(?:오전|오후|야간|주말|오늘).{0,4}(?:전화|연락)|(?:거부|취소)(?:아님|해제|취소)',re.I)


def refusal(note):
    text = ' '.join(unicodedata.normalize('NFKC',note).split())
    text = re.sub(r'(?<=[가-힣一-鿿]) +(?=[가-힣一-鿿])','',text)
    if not _EXCEPTION.search(text):
        match = _STOP.search(text)
        if match:
            return match[0]
    return ''


# The original ad ID hashes :00 for minute-only exports. Keep the first ID as
# the stable join key, recording precision independently, including explicit :00.
from collections import defaultdict
import core
import ledger
import adkey


def clock(secret,group,value,stamp,precise,legacy):
    def encode(second):
        return 'ad-'+adkey.digest(secret,'identity',group,value,stamp[:17]+second+stamp[19:])[:24]
    bucket = encode('00')
    candidates = tuple(encode(f'{s:02}') for s in range(60)) if legacy and not precise else ()
    return bucket,precise,candidates


def resolve(db,task,source,batch):
    if not batch.times:
        return
    existing = defaultdict(dict)
    if ledger.exists(db,'ad_minutes'):
        for bucket,ref,exact in db.execute('SELECT bucket,ref,exact FROM ad_minutes WHERE task=? AND source=?',
                                           (task,source)):
            existing[bucket][ref] = exact
    known = set()
    if ledger.exists(db,'intake_keys'):
        known = {r[0] for r in db.execute('SELECT ref FROM intake_keys WHERE task=? UNION SELECT ref FROM intake_holds WHERE task=?',(task,task))}
    groups = defaultdict(list)
    for n,entry in batch.times.items():
        groups[entry[0]].append(n)
    mapping = {}
    batch.resolved = {}
    for bucket,positions in groups.items():
        prior = existing[bucket]
        incoming = set()
        coarse = False
        for n in positions:
            _,precise,candidates,raw = batch.times[n]
            for ref in candidates or (bucket,raw):
                if ref not in prior and core.digest([task,source,ref]) in known:
                    prior[ref] = None if ref==bucket else ref
            if precise:
                incoming.add(raw)
            else:
                coarse = True
        exact = {v:k for k,v in prior.items() if v}
        unknown = [k for k,v in prior.items() if not v]
        if ((coarse or unknown) and (len(set(exact)|incoming)>1 or len(prior)>1)
                or (coarse and len(positions)>1)):
            raise core.Problem('ambiguous_minute',rows=[dict(sheet_row=n+batch.sheet['header_row'],
                               row=n,reason='ambiguous_minute') for n in positions])
        for n in positions:
            _,precise,_,raw = batch.times[n]
            second = raw if precise else next(iter(exact),None)
            ref = exact.get(second) or (unknown[0] if unknown else raw)
            if ref in prior and prior[ref] and second!=prior[ref]:
                # A coarse first upload was subsequently disambiguated. Its
                # original :00 identifier is already in use.
                ref = 'ad-'+core.digest(['exact',bucket,second])[:24]
            mapping[raw] = ref
            batch.resolved[n] = (bucket,ref,second)
    batch.refusals = {mapping.get(k,k):v for k,v in batch.raw_refusals.items()}
    batch.undecided = {mapping.get(k,k) for k in batch.raw_unknown}
    for n,(_,row) in zip(batch.numbers,batch.rows):
        if n in batch.resolved:
            row['source_id'] = batch.resolved[n][1]


def save_times(db,task,source,batch):
    if not batch.times:
        return
    db.execute("""CREATE TABLE IF NOT EXISTS ad_minutes(task TEXT,source TEXT,bucket TEXT,
                  ref TEXT,exact TEXT,PRIMARY KEY(task,source,ref))""")
    db.executemany('''INSERT OR REPLACE INTO ad_minutes VALUES(?,?,?,?,?)''',
                   [(task,source,*batch.resolved[n]) for n,(state,_) in zip(batch.numbers,batch.rows)
                    if n in batch.resolved and state in ('allowed','withdrawn','declined')])


FIELDS = ('text','context','campaign','creative','remark','tag')


def staff(record):
    note = '\n'.join(record[k] for k in ('remark','tag') if record.get(k))
    if note:
        record['staff_note'] = note
    if record.get('text'):
        record.pop('no_message',None)


def preferred(rows):
    # Never combine two people's decisions. A unique approval wins over
    # pending copies, but conflicting human reviews require reconciliation.
    decisions = [r for r in rows if r['status'] in ('approved','rejected')]
    return (decisions or rows)[0] if len(decisions or rows)==1 else None


class Updates:
    def __init__(self,db,task,source,batch,initialized,cfg,counts):
        self.db,self.task,self.batch,self.cfg,self.counts = db,task,batch,cfg,counts
        self.first,self.changes,self.bindings = {},[],[]
        self.by_ref = defaultdict(list)
        self.version = db.execute('SELECT max(id) FROM audit_events WHERE task=?',(task,)).fetchone()[0] if ledger.exists(db,'audit_events') else None
        if not initialized:
            return
        logs = db.execute('SELECT summary FROM intake_log WHERE task=? AND source=?',(task,source))
        ad_only = all(core.decode(r[0]).get('kind') in ('leads','calls_guard') for r in logs)
        scope,params = ledger.visible(db,task)
        for row in db.execute("""SELECT l.id,l.status,l.evidence,k.ref FROM intake_keys k JOIN leads l
            ON k.lead=l.id WHERE k.task=? AND l.origin=? AND l.status!='withheld'"""+scope,
            [task,'intake:'+source]+params):
            if ad_only or '"_seal"' in row['evidence'] or '"_blocked_seal"' in row['evidence']:
                self.by_ref[row['ref']].append(row)

    def existing(self,n,record,outcome,key):
        ref = record['source_id']
        if ref in self.first:
            self.counts['duplicates'] += 1
            outcome.update(outcome='duplicate_in_batch',first_row=self.first[ref])
            return True
        rows = self.by_ref.get(key)
        if not rows:
            return False
        self.first[ref] = n
        outcome.update(outcome='already_stored')
        prior = preferred(rows)
        if len(rows)>1:
            outcome['legacy_ids'] = sorted(r['id'] for r in rows)
        if not prior:
            self.counts['duplicates'] += 1
            return True
        old = core.decode(prior['evidence'])
        ident = prior['id']
        seal = old.get('_seal',old.get('_blocked_seal'))
        fresh = record.get('_seal')
        new = old.copy()
        if 'staff_note' in old and not ('remark' in old or 'tag' in old):
            new['remark'] = old['staff_note']
            if old['staff_note']==record.get('staff_note'):
                new.update({k:record.get(k,'') for k in ('remark','tag')})
        diff = {}
        for k in FIELDS:
            before,after = new.get(k,''),record.get(k,'')
            if not after:
                if before and k in self.batch.mapping:
                    self.counts['ignored_blanks'] = self.counts.get('ignored_blanks',0)+1
            elif before!=after:
                new[k] = after
                diff[k] = dict(before=before,after=after)
        staff(new)
        if diff:
            outcome['changes'] = diff
        changed = (isinstance(seal,dict) and fresh and self.batch.has_contacts
                   and seal['contact']!=fresh['contact'])
        if changed:
            outcome['contact_changed'] = True
            self.counts.setdefault('contact_changed_rows',[]).append(n+self.batch.sheet['header_row'])
        if fresh:
            if not self.batch.has_contacts and isinstance(seal,dict):
                fresh = dict(fresh,contact=seal['contact'])
            new['_blocked_seal' if '_blocked_seal' in old else '_seal'] = fresh
        if not seal and fresh:
            self.counts.setdefault('bind_original_rows',[]).append(n)
            self.bindings.append((core.dumps(dict(old,_seal=fresh)),ident))
        if changed or diff:
            score = core.score(new,self.cfg,retained=True)
            if isinstance(score,str):
                self.counts['duplicates'] += 1
                return True
            self.changes.append((prior,new,score))
            self.counts['would_update'] = len(self.changes)
        else:
            self.counts['duplicates'] += 1
        return True

    def confirm(self,apply):
        db = self.db
        db.executemany('UPDATE leads SET evidence=? WHERE id=?',self.bindings)
        if not self.changes:
            return
        self.counts['updated' if apply else 'skipped_updates'] = self.counts.pop('would_update')
        if not apply:
            return
        db.execute("""CREATE TABLE IF NOT EXISTS ad_changes(task TEXT,lead INTEGER PRIMARY KEY
                      REFERENCES leads(id) ON DELETE CASCADE,at TEXT,reviewed INTEGER)""")
        for row,new,(score,why) in self.changes:
            ident,status = row['id'],row['status']
            reviewed = status in ('approved','rejected')
            state = status if reviewed else core.initial_status(why)
            # Stable creation fingerprint preserves legacy evidence and avoids
            # collisions with a second historical version of this reference.
            db.execute('UPDATE leads SET evidence=?,score=?,reasons=?,status=? WHERE id=?',
                       (core.dumps(new),score,core.dumps(why),state,ident))
            db.execute('INSERT OR REPLACE INTO ad_changes VALUES(?,?,?,?)',
                       (self.task,ident,core.stamp(),reviewed))
            ledger.log(db,self.task,'ad_update',lead=ident,previous=status,current=state)


def flags(db,items):
    if items and ledger.exists(db,'ad_changes'):
        lookup = {i['id']:i for i in items}
        slots = ','.join('?' for _ in items)
        for ident,at,reviewed in db.execute(f'SELECT lead,at,reviewed FROM ad_changes WHERE lead IN ({slots})',list(lookup)):
            item = lookup[ident]
            if reviewed:
                item['updated_after_review'] = True
            if item['assessment'] and item['assessment']['at']<at:
                item['assessment']['before_update'] = True
