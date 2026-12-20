"""Local advertising safety checks. Only return the matched instruction."""
from collections import defaultdict
import re
import unicodedata

import core
import ledger
import adkey

_STOP = re.compile(
    r'(?:拒绝|谢绝|要求不再|不再|不同意|不希望|不愿意?|不想|不接受|不允许|不要|不能|不准|不许|甭|莫|不必|不用|无需|不得|禁止|停止|请勿|勿|别)'
    r'(?:再|被|给我|给他|给她|给客户|给本人|给自己|客户|本人|任何|继续|向我|电话|主动|通过电话|打电话|进行|来){0,5}'
    r'(?:联系|联络|回访|拨打|来电|来电话|致电|打扰|骚扰|(?:接[听收]|收到)(?:短信|电话|营销信息)|发(?:送)?(?:消息|信息|短信)|打(?:电话|给我|过来|了|(?=[，。！,!.]|$))(?!折))'
    r'|拉黑勿联|禁止外呼|拒绝外呼|勿扰|免打扰|退订|取消订阅|撤[销回](?:授权|同意)|(?:联系|电话|回访|营销)(?:拒绝|禁止|勿扰)'
    r'|\b(?:(?:do not|don[’\x27]t|dont|not to|never|no further|no more|stop|no|refuses? to receive|asked to stop) '
    r'(?:ever )?(?:contact(?:ing)?|phon(?:e|ing)|call(?:s|ing)?|text(?:s|ing)?|email(?:s|ing)?|disturb|reach out)'
    r'|(?:doesn[’\x27]t|does not|don[’\x27]t|do not) want (?:to be )?(?:contacted|called|calls|contact)'
    r'|(?:remove|take) (?:me|us|them) from (?:your |the )?(?:mailing |call |contact )?list'
    r'|withdrawn? consent|withdrew consent|consent (?:withdrawn|revoked)|unsubscrib(?:e|ed)|opt(?:ed)?[ -]out|dnc)\b'
    r'|(?:전화|연락|문자|메시지|수신|마케팅|광고|상담|동의|구독)(?:을|를|은|는)?'
    r'(?:다시)?(?:하지마|하지말|보내지마|보내지말|금지|사절|거부|거절요청|차단|철회|취소|원(?:하지|치)않|하지않기를)'
    ,re.I)
_EXCEPTION = re.compile(
    r'(?:今天|后来|现在|又|重新).{0,8}(?:主动|问价|同意联系|要求回电)|(?:之前|曾经).{0,8}(?:现在|现已).*同意'
    r'|(?:上午|下午|晚上|周末|暂时|今天|现在|工作时间|\d+点前).{0,3}(?:别|请勿|不要)'
    r'|\b(?:not unsubscribed|opted back in|do not call (?:before|after|until|during|on|at|today))\b'
    r'|(?:오전|오후|야간|주말|오늘).{0,4}(?:전화|연락)|(?:거부|취소)(?:아님|해제|취소)',re.I)


# Only fixed vocabulary is returned. Never copy arbitrary text matched by
# proximity rules into a plan, report or audit event.
_DIRECT = re.compile(
    r'(?:拒绝|不愿意?|不接受|不让|不要|不许|别|请勿|不想|停止|禁止|谢绝|不再|不要再|要求停止|不同意)'
    r'(?:再|接受|接收|接听|任何形式的?|一切|所有|这种|我们的?|给我|向我|营销|推销|广告|销售|商业|电话|的|继续|进行){0,6}'
    r'(?:打来|打过来|打电话|来电|致电|电话|拨号|拨打|回访|联络|联系|推送|发送(?:短信|广告|信息|消息)|接收(?:短信|广告|信息|消息)|短信|外呼|骚扰|打扰)'
    r'|(?:删除|删掉|清除|注销|移除|去掉|抹掉|删去)(?:我|本人|用户|客户|他|她|的|个人|手机|电话|联系){0,4}(?:号码|信息|资料|联系方式|电话|手机号|名单|记录)'
    r'|(?:从|在)(?:联系|电话|客户|营销|你们的?){0,3}名单(?:里|中|上)?(?:删除|移除|去掉|划掉|删掉)'
    r'|(?:投诉|举报)(?:了|我们|你们|电话)?骚扰|(?:营销|推销|骚扰)电话(?:投诉|举报)'
    r'|(?:再|继续|还)(?:给我|给他|给她|来|有|打|发|接到|收到){0,3}(?:打|电话|短信|联系|回访|来电|骚扰)(?:一次|一个|过来|来)?(?:就|会|要|我就|的话就)(?=.{0,8}(?:投诉|报警|举报|起诉|告你|拉黑|追究|\.\.\.))'
    r'|(?:号码|电话|信息|联系方式)(?:请|要求|必须)?(?:删掉|删除|注销)|停止推送|不再接收|(?:勿|别再|请勿|禁止)(?:来电|来信|拨号|电联|打来|回电|再打(?!折))'
    r'|\b(?:never to (?:call|contact|phone|text)|(?:take|taken|remove|removed|strike) (?:me |him |her |us |them )?(?:off|from) (?:your |the |all )?(?:call |mailing |contact |marketing )?lists?'
    r'|(?:delete|erase|remove|purge) (?:my |his |her |their |our |this )?(?:personal |contact |phone |mobile )?(?:details|data|information|number|records?)'
    r'|(?:stop|cease|no further|no more) (?:all |any |sales |marketing |follow-up )?(?:outreach|calls?|messages?|calling|texts?|emails?|communication)'
    r'|(?:do not|don[’\x27]t|never) (?:ring|reach|message)|(?:refused|declined) (?:all |any |further )*(?:contact|calls|messages|communication)'
    r'|(?:threatened|threatening) to (?:report us|sue us|call the police|file a complaint))\b'
    r'|(?:번호|연락처|개인정보|고객정보|명단)(?:을|를|에서)?(?:삭제|지워|제거|빼|제외)'
    r'|(?:전화|연락|문자)(?:를|을|이|가)?(?:하면|하시면|오면|주시면|할경우)(?:경찰에)?(?:신고|고소|민원|항의)'
    r'|(?:전화|연락|문자)(?:를|을|은|는)?(?:다시|더이상|일체|절대)?(?:안받겠|받지않겠|걸지마|걸지말|수신거부|발송중단|그만|사절|하지말|하지마)',re.I)
_CONCERN = re.compile(
    r'拒|投诉|举报|报警|起诉|警告|抗议|告你|报案|撤销|反感|反对|不愿|不许|不同意|不想|不准许|不欢迎|禁|打扰|骚扰|屏蔽|拉黑|勿|不要|别再|不让|停止|暂停|取消|撤|退订|删|清除|去掉|移除|注销|打来|再打就|别给|不准|谢绝|不允|免除|勿扰|禁用|别发|不再|不接收|不接受|移出|清空|清理|清掉|清空|去除|抹|擦除|移走|消除|停发|停用|终止|结束|拉入黑名单|再来'
    r'|\b(?:object\w*|prohibit\w*|delet\w*|quit|ban\w*|sue|legal action|unsubscribe\w*|refus\w*|reject\w*|declin\w*|never|no|stop\w*|complain\w*|report\w*|police|harass\w*|threat\w*|block\w*|delete\w*|eras\w*|remov\w*|cease|withdraw\w*|revok\w*|cancel\w*|don[’\x27]t|not|off)\b'
    r'|거부|거절|신고|민원|항의|차단|취소|철회|삭제|제외|빼|중단|금지|사절|고소|지우|지워|도용|차단|싫|하지|말아|그만|않|안받',re.I)
_CHANNEL = re.compile(
    r'联[络系]|电话|号码|手机|来电|回电|致电|拨|再打|打来|打了|打给|找我|找他|找她|再找|渠道|外呼|回访|消息|信息|短信|名单|推销|推送|资料|档案|个人数据|骚扰|打扰|营销|微信|通知|退订|客户档案'
    r'|\b(?:call\w*|phon\w*|ring\w*|text\w*|contact\w*|messag\w*|email\w*|marketing|outreach|follow.up|communication\w*|list\w*|numbers?|details|data|information|hear from|harassment|promotions?|offers?|records?|sms|whatsapp|mail|personal|outbound)\b'
    r'|전화|연락|문자|번호|휴대폰|메시지|수신|광고|마케팅|명단|정보|상담|구독',re.I)
_REDIRECT = re.compile(
    r'(?:联系|联络|回访|电话)(?:上家|对方|别人|其他公司|别家|前任|同行|原来)|(?:之前|曾经|以前|上次).{0,30}(?:主动|重新|同意|自己又)'
    r'|(?:电话|来电|打了|再打|短信|联系|微信).{0,8}(?:加微信|加微|加我|用微信|微信聊|微信沟通|直接找|改用|发短信|改发|改打|改成|改微信|改短信|只发|晚点|稍后|明天再)'
    r'|(?:改用|只用|只加|请加|先加)微信|(?:未|没有|并非|不是)(?:说|要求)?(?:退订|拒绝|不要|别|禁止|不让)'
    r'|(?:do not|don[’\x27]t|no) (?:email|call|phone|text)\w*[, ]+ *(?:please |just |only |instead |send a |send an )?(?:call|text|email|phone|use|message)\b'
    r'|(?:instead|only)[, ]+(?:do not|don[’\x27]t|no) (?:email|call|phone|text)|(?:电话|联系|短信)(?:请)?(?:改为|换成)|(?:时间|中午|早上|白天|夜里|下班后).{0,4}(?:别|不要|勿)'
    r'|(?:전화|문자|연락)(?:는|은)?(?:대신|말고)|(?:카톡|문자|이메일)(?:으로|로)(?:연락|문의|주세요)|(?:취소|삭제)(?:방법|절차)',re.I)


# A quoted rule, denial, complaint about a third party or conditional
# scheduling request merits review rather than automatic exclusion.
_QUALIFIED = re.compile(
    r'没(?:有)?(?:说|表示|明确|要求|提过|让)|并不|并非|不是|帮忙|协助|代为|别的公司|其他平台|同行|对家'
    r'|功能|政策|怎么|如何|流程|入口|操作方法|按钮|教程|方案|链接|是什么|是什么意思'
    r'|(?:打|联系|回访|来电|短信|拨号).{0,10}(?:改用|改走|改为|微信|邮箱|邮件|明天|下周|有空|稍后|再试|再约)'
    r'|(?:不用|别|勿|不要)(?:再)?(?:接收|打|发|回访|联系).{0,6}(?:之后|之前|期间|时段)'
    r'|\b(?:did not|didn[’\x27]t|has not|had not|does not ask|not asking|never asked|never said|not saying)'
    r'.{0,25}(?:stop|refus|request|tell|ask|say|cancel|declin|report)'
    r'|\b(?:policy|policies|feature|option|button|link|procedure|instructions|how to|how do|how can|other company)\b'
    r'|\b(?:calls?|contact|texts?|emails?|phone|ring)\b.{0,18}\b(?:before|after|while|during|until|today|tonight|on|at|received|missed)\b'
    r'|\b(?:call|text|email|phone|message)\w*\b.{0,20}\b(?:only|instead|use|via|switch to|prefer)\b'
    r'|\b(?:only|instead|use|prefer)\b.{0,20}\b(?:call|text|email|phone|message)\w*\b'
    r'|(?:거부|취소|거절|철회)(?:를|을|는|이|가)?(?:아니|아님|해제|취소|철회|방법|절차|문의)'
    r'|(?:전화|연락|문자).{0,12}(?:말고|대신|나중|다음에|다시연락|연락요청)'
    r'|(?:공휴일|휴일|저녁|점심|새벽|평일|주중|근무시간|회의중).{0,9}(?:전화|연락|문자)',re.I)
_ESCALATION = re.compile(
    r'投诉|举报|报案|警告|报警|起诉|骚扰|威胁|拒绝再|退订|勿扰|谢绝|不要再打|不愿再打|禁止打'
    r'|\b(?:complain\w*|harassment|threaten\w*|deletion|erasure|opt.out|unsubscribe\w*)\b'
    r'|민원|신고|고소|수신거부|철회',re.I)


def classify(note):
    text = ' '.join(unicodedata.normalize('NFKC',note).split())
    text = re.sub(r'(?<=[가-힣一-鿿]) +(?=[가-힣一-鿿])','',text)
    if not text:
        return '',False
    qualified = False
    for pattern in (_STOP,_DIRECT):
        for match in pattern.finditer(text):
            context = text[max(0,match.start()-24):match.end()+36]
            if not (_EXCEPTION.search(context) or _REDIRECT.search(context) or _QUALIFIED.search(context)):
                return match[0],False
            qualified = True
    return '',bool(qualified or _ESCALATION.search(text) or (_CONCERN.search(text) and _CHANNEL.search(text)))


def refusal(note):
    return classify(note)[0]


# The original ad ID hashes :00 for minute-only exports. Keep the first ID as
# the stable join key, recording precision independently, including explicit :00.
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
    # Compare both recipes against stored references before creating any
    # new minute aliases. An older hold has the same priority as an old lead.
    def matches(entry):
        bucket,precise,candidates,raw = entry
        entries = existing[bucket]
        found = {ref for ref,exact in entries.items() if not precise or not exact or exact==raw}
        for ref in candidates or (bucket,raw):
            if ref not in entries and core.digest([task,source,ref]) in known:
                found.add(ref)
        return found
    times = batch.times.copy()
    for n,old in batch.legacy.items():
        earlier = matches(old)
        if earlier:
            current = matches(times[n])
            if current and current!=earlier:
                raise core.Problem('ambiguous_identity',rows=[dict(sheet_row=n+batch.sheet['header_row'],
                                   row=n,reason='ambiguous_identity')])
            times[n] = old
    groups = defaultdict(list)
    for n,entry in times.items():
        groups[entry[0]].append(n)
    mapping = {}
    batch.resolved = {}
    for bucket,positions in groups.items():
        prior = existing[bucket]
        incoming = set()
        coarse = False
        for n in positions:
            _,precise,candidates,raw = times[n]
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
            _,precise,_,raw = times[n]
            second = raw if precise else next(iter(exact),None)
            ref = exact.get(second) or (unknown[0] if unknown else raw)
            if ref in prior and prior[ref] and second!=prior[ref]:
                # A coarse first upload was subsequently disambiguated. Its
                # original :00 identifier is already in use.
                ref = 'ad-'+core.digest(['exact',bucket,second])[:24]
            original = batch.times[n][-1]
            if mapping.get(original,ref)!=ref:
                raise core.Problem("ambiguous_identity",rows=[dict(sheet_row=n+batch.sheet["header_row"],row=n,reason="ambiguous_identity")])
            mapping[original] = ref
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
        self.excerpts = {}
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
        outcome.update(lead_id=ident,previous_status=prior['status'])
        self.excerpts[n] = (old.get('text') or old.get('staff_note') or '')[:160]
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
        compare = self.batch.has_contacts and n not in self.batch.blank_contacts
        changed = False
        if isinstance(seal,dict) and fresh:
            # Only replace the legacy binding when both parts of the
            # original row still match under the old column definitions.
            if seal==self.batch.previous.get(n):
                self.bindings.append((core.dumps(dict(old,**{
                    '_blocked_seal' if '_blocked_seal' in old else '_seal':fresh})),ident))
                seal = fresh
            if 'fields' in seal:
                previous = seal['fields']
                blanks = sum(not v and bool(previous.get(k)) for k,v in fresh['fields'].items())
                supplied = {k:v for k,v in fresh['fields'].items() if v}
                changed = any(previous.get(k)!=v for k,v in supplied.items())
                fresh = dict(fresh,fields={**previous,**supplied})
            else:
                blanks = int(n in self.batch.blank_contacts and seal['contact']!=fresh['contact'])
                changed = compare and seal['contact']!=fresh['contact']
            if blanks:
                self.counts['ignored_blanks'] = self.counts.get('ignored_blanks',0)+blanks
        if changed:
            outcome['contact_changed'] = True
            self.counts.setdefault('contact_changed_rows',[]).append(n+self.batch.sheet['header_row'])
        if fresh:
            if not compare and isinstance(seal,dict):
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
    if items and ledger.exists(db,'ad_notes'):
        lookup = {i['id']:i for i in items}
        slots = ','.join('?' for _ in items)
        for (ident,) in db.execute(f"SELECT lead FROM ad_notes WHERE decision='possible' AND lead IN ({slots})",list(lookup)):
            lookup[ident]['possible_refusal'] = True
    if items and ledger.exists(db,'ad_changes'):
        lookup = {i['id']:i for i in items}
        slots = ','.join('?' for _ in items)
        for ident,at,reviewed in db.execute(f'SELECT lead,at,reviewed FROM ad_changes WHERE lead IN ({slots})',list(lookup)):
            item = lookup[ident]
            if reviewed:
                item['updated_after_review'] = True
            if item['assessment'] and item['assessment']['at']<at:
                item['assessment']['before_update'] = True


def placeholder(value):
    return (value in ('','无','暂无','未填写','无微信','未提供','--','无效','nil','空','未知','none','null','n/a','na','unknown','없음','미상')
            or re.search(r'[*•●…×]|x{3,}|^[-_.—]+$',value) or not any(c.isalnum() for c in value)
            or (value.isdigit() and len(set(value))==1 and (value=='0' or len(value)>5)))


# Match an entire cell. Never fish a plausible substring out of prose.
_WECHAT_LABEL = r'(?:微信(?:号|id)?|we\s?chat(?:\s?id)?|weixin|wx|위챗|qq(?:号)?)'
_WECHAT_VALUE = re.compile(rf'(?:{_WECHAT_LABEL}\s*:\s*(.+)|(.+?)\s*\(\s*{_WECHAT_LABEL}\s*\))')
_WECHAT = re.compile('[a-z][a-z0-9_-]{5,19}')
_QQ = re.compile('(?!(?:400|800)[0-9]{7}$)[1-9][0-9]{4,9}')
# Platform IDs include numerical IDs, mixed handles and opaque OpenIDs.
_PLATFORM = re.compile(r'(?=[a-z0-9_.-]*[0-9_-])[a-z0-9_-][a-z0-9_.-]{3,62}[a-z0-9_-]')
_PHONE = re.compile(r'\+?[0-9(][0-9 ().-]*[0-9]')


def _phone(value):
    if not _PHONE.fullmatch(value):
        return
    value = re.sub(r'[ +().-]','',value)
    value = re.sub(r'^(?:00)?86(?=1[0-9]{10}$)','',value)
    value = re.sub(r'^(?:00)?82(?=10[0-9]{7,8}$)','0',value)
    if re.fullmatch('[0-9]{7,15}',value) and not placeholder(value):
        return value


def _mobile(value):
    return value and re.fullmatch(r'1[3-9][0-9]{9}|010[0-9]{7,8}',value)


def identity(secret,role,raw,*,repairs=None,private_values=None):
    value = core.norm(raw).lstrip("'").strip()
    if placeholder(value):
        return
    if role==1:
        number = _phone(value)
        if number:
            kind = 1 if _mobile(number) else 3
            return kind,adkey.digest(secret,'customer',kind,number)
        return
    result = None
    normalized = value
    if role==2:
        label = _WECHAT_VALUE.fullmatch(value)
        if label:
            normalized = label[1] or label[2]
        number = _phone(normalized)
        if _mobile(number):
            # Role 4 reuses the mobile digest, with WeChat as its source.
            result = 4,adkey.digest(secret,'customer',1,number)
        elif (_WECHAT.fullmatch(normalized) or _QQ.fullmatch(normalized)) and not placeholder(normalized):
            result = 2,adkey.digest(secret,'customer',2,normalized)
        if label and result and private_values is not None:
            private_values.append(normalized)
    elif role==0 and _PLATFORM.fullmatch(value):
        result = 0,adkey.digest(secret,'customer',0,value)
    if repairs is not None and (not result or result[0]!=role or normalized!=value):
        # Recover only the exact old digest that this column used to produce.
        repairs[adkey.digest(secret,'customer',role,value)] = result
    return result


def stop_token(token):
    return core.digest(['refusal',token])


def schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS ad_people(task TEXT,lead INTEGER REFERENCES leads(id)
        ON DELETE CASCADE,role INTEGER,token TEXT,PRIMARY KEY(lead,token))""")
    db.execute('CREATE INDEX IF NOT EXISTS ad_match ON ad_people(task,token)')
    db.execute("""CREATE TABLE IF NOT EXISTS ad_stops(task TEXT,ref TEXT,lead INTEGER REFERENCES leads(id)
        ON DELETE SET NULL,token TEXT,reason TEXT,PRIMARY KEY(task,ref,token))""")
    db.execute('CREATE INDEX IF NOT EXISTS ad_stop_lead ON ad_stops(lead)')


def note_schema(db):
    db.execute("""CREATE TABLE IF NOT EXISTS ad_notes(task TEXT,lead INTEGER REFERENCES leads(id)
        ON DELETE CASCADE,field TEXT,token TEXT,decision TEXT,PRIMARY KEY(lead,field))""")


def note_checks(db,task,source,batch):
    # A local override applies only to this reference, field and exact value.
    decisions = {}
    pending = defaultdict(set)
    known = set()
    if ledger.exists(db,'ad_notes'):
        for ref,field,token,decision in db.execute("""SELECT k.ref,n.field,n.token,n.decision
                FROM ad_notes n JOIN intake_keys k ON k.lead=n.lead WHERE n.task=?""",(task,)):
            known.add((ref,field))
            decisions[ref,field,token] = decision
            if decision=='possible':
                pending[ref].add(field)
    batch.stops,batch.possible,batch.note_changes,batch.stop_fields = {},set(),{},{}
    for n,(state,row) in zip(batch.numbers,batch.rows):
        if state!='allowed':
            continue
        ref = core.digest([task,source,row['source_id']])
        missing = pending.get(ref,set()).copy()
        for field,token,hit,maybe in batch.signals[n]:
            missing.discard(field)
            saved = decisions.get((ref,field,token)) if token else None
            if saved=='allow' or (saved=='stop' and maybe):
                continue
            if hit:
                batch.stops[n] = hit
                batch.stop_fields[n] = field
            elif maybe:
                batch.possible.add(n)
            elif (ref,field) not in known:
                continue
            decision = 'stop' if hit else 'possible' if maybe else ''
            batch.note_changes.setdefault(n,[]).append((field,token,decision))
        if missing:
            batch.possible.add(n)
        if n in batch.stops:
            batch.possible.discard(n)


def note_version(db,task,ident):
    # The form carries only an audit sequence, never a note digest.
    return str(db.execute('SELECT max(id) FROM audit_events WHERE task=?',(task,)).fetchone()[0])


def decide(db,task,ident,version,decision):
    core.require(db.via!='mcp' and not db.in_transaction,'local_operator_required')
    core.require(decision in ('stop','allow'),'invalid_transition')
    with db:
        db.execute('BEGIN IMMEDIATE')
        core.config(db,task)
        core.require(ledger.exists(db,'ad_notes') and version==note_version(db,task,ident),'stale_page')
        scope,params = ledger.visible(db,task)
        row = db.execute("""SELECT l.status,k.ref FROM leads l JOIN intake_keys k ON k.lead=l.id
            WHERE l.task=? AND l.id=? AND l.status!='withheld'"""+scope,[task,ident]+params).fetchone()
        core.require(row and db.execute("""UPDATE ad_notes SET decision=? WHERE lead=? AND task=?
                     AND decision='possible'""",(decision,ident,task)).rowcount,'stale_page')
        if decision=='stop':
            previous,key = row
            if previous!='rejected':
                core.review_changes(db,task,[(ident,previous,'rejected')],'staff_refusal')
            tokens = [stop_token(r[0]) for r in db.execute(
                'SELECT token FROM ad_people WHERE lead=? AND role!=3',(ident,))]
            db.executemany("INSERT OR IGNORE INTO ad_stops VALUES(?,?,?,?,'staff')",
                           [(task,key,ident,t) for t in ['']+tokens])
            guard(db,task)
        ledger.log(db,task,'note_'+decision,lead=ident)
    return dict(updated=1)


def restricted(db,ident):
    return ledger.exists(db,'ad_stops') and db.execute(
        "SELECT 1 FROM ad_stops WHERE lead=? AND reason='staff'",(ident,)).fetchone()


def release(db,task,changes):
    if ledger.exists(db,'ad_changes'):
        db.executemany('UPDATE ad_changes SET reviewed=0 WHERE lead=?',[(i,) for i,_,_ in changes])
    if not ledger.exists(db,'ad_stops'):
        return
    reset = False
    for ident,previous,current in changes:
        if previous=='rejected' and restricted(db,ident):
            core.require(db.via!='mcp','local_operator_required')
            db.execute("DELETE FROM ad_stops WHERE lead=? AND reason='staff'",(ident,))
            note_schema(db)
            if not db.execute("UPDATE ad_notes SET decision='allow' WHERE lead=? AND decision='stop'",(ident,)).rowcount:
                # A pre-upgrade stop may have only redacted evidence.
                record = core.decode(db.execute('SELECT evidence FROM leads WHERE id=?',(ident,)).fetchone()[0])
                secret = adkey.get(db,create=False)
                for field in ('remark','tag'):
                    note = record.get(field,'').strip()
                    if note and secret and any(classify(note)):
                        db.execute("INSERT OR REPLACE INTO ad_notes VALUES(?,?,?,?,'allow')",
                                   (task,ident,field,adkey.digest(secret,'note',field,note)))
            reset = True
    if reset:
        guard(db,task)


def repair_accounts(db,task,repairs):
    # Old digests cannot be decoded. A re-upload supplies exact old-to-new
    # pairs. Never remove a reference hold or another type of contact key.
    if not repairs:
        return
    stops = {stop_token(old):new for old,new in repairs.items()}
    for ref,token in db.execute('SELECT ref,token FROM ad_stops WHERE task=?',(task,)).fetchall():
        if token not in stops:
            continue
        new = stops[token]
        if new:
            db.execute('UPDATE OR IGNORE ad_stops SET token=? WHERE task=? AND ref=? AND token=?',
                       (stop_token(new[1]),task,ref,token))
        db.execute('DELETE FROM ad_stops WHERE task=? AND ref=? AND token=?',(task,ref,token))
    # Use the token index for task-local repairs, even with large histories.
    for old,new in repairs.items():
        if new:
            db.execute('UPDATE OR IGNORE ad_people SET role=?,token=? WHERE task=? AND token=?',
                       (*new,task,old))
    db.executemany('DELETE FROM ad_people WHERE task=? AND token=?',[(task,old) for old in repairs])


class Customers:
    """Connect stored leads and temporary negative row numbers in one snapshot."""
    def __init__(self,db,task,source=None,batch=None,subset=None):
        self.db,self.task,self.source,self.batch = db,task,source,batch
        self.parent,self.info,self.keys,self.owners = {},{}, {},defaultdict(list)
        self.links,self.shared,self.denied = defaultdict(set),defaultdict(set),{}
        self.weak = defaultdict(set)
        self.nodes = {}
        self.stopped = {}
        repairs = batch.repairs if batch else {}
        old_stops = {stop_token(k):stop_token(v[1]) if v else None for k,v in repairs.items()}
        scope,params = ledger.visible(db,task)
        if ledger.exists(db,'ad_people'):
            for ref,lead,token,reason in db.execute('SELECT ref,lead,token,reason FROM ad_stops WHERE task=?',(task,)):
                origin = reason if reason.startswith('hold:') else lead or 0
                self.denied[ref] = origin
                token = old_stops.get(token,token)
                if token:
                    self.stopped[token] = origin
            # Follow indexed token edges for small list pages. Imports and
            # copies need the whole task, including links via other accounts.
            selected = ''
            args = [task]+params
            if batch and len(batch.rows)<=800 and not any(repairs.values()):
                subset = set()
                for table,column,values in [
                    ('intake_keys','ref',[core.digest([task,source,r['source_id']]) for _,r in batch.rows]),
                    ('ad_people','token',[v for tokens in batch.people.values() for _,v in tokens])]:
                    for i in range(0,len(values),400):
                        group = values[i:i+400]
                        slots = ','.join('?' for _ in group)
                        subset.update(r[0] for r in db.execute(
                            f'SELECT lead FROM {table} WHERE task=? AND {column} IN ({slots})',[task]+group))
            if subset is not None:
                seen = set()
                todo = set(subset)
                while todo:
                    ids = list(todo)[:400]
                    seen.update(ids)
                    todo.difference_update(ids)
                    slots = ','.join('?' for _ in ids)
                    peers = db.execute(f"""SELECT DISTINCT b.lead FROM ad_people a INDEXED BY sqlite_autoindex_ad_people_1 CROSS JOIN ad_people b
                        ON b.task=a.task AND b.token=a.token WHERE a.task=? AND a.lead IN ({slots})""",[task]+ids)
                    todo.update(r[0] for r in peers if r[0] not in seen)
                    if len(seen)+len(todo)>900:
                        seen.clear()
                        break
                if not subset:
                    selected = ' AND 0'
                if seen:
                    selected = ' AND k.lead IN ('+','.join('?' for _ in seen)+')'
                    args.extend(seen)
            follow = ledger.exists(db,'followups')
            join = ' LEFT JOIN followups f ON f.lead=l.id ' if follow else ''
            field = 'f.status' if follow else 'NULL'
            rows = db.execute(f"""SELECT l.id,k.ref,l.status,{field},p.role,p.token
                FROM intake_keys k NOT INDEXED CROSS JOIN leads l ON k.lead=l.id
                LEFT JOIN ad_people p ON p.lead=l.id {join}
                WHERE k.task=? AND l.status!='withheld'"""+scope+selected,args)
            for ident,key,status,outcome,role,token in rows:
                if ident not in self.info:
                    info = self.info[ident] = dict(id=ident,status=status)
                    if status=='approved':
                        info['follow'] = outcome or 'waiting'
                    self.add(ident,key)
                if token:
                    account = repairs.get(token,(role,token))
                    if account:
                        self.link(ident,*account)
        if batch:
            note_checks(db,task,source,batch)
            for n,(state,row) in zip(batch.numbers,batch.rows):
                key = core.digest([task,source,row['source_id']])
                self.add(-n,key)
                if state!='unknown':
                    for role,token in batch.people[n]:
                        self.link(-n,role,token)
                if state in ('declined','withdrawn') or n in batch.stops:
                    self.denied[key] = -n
        self.groups,self.blocks = defaultdict(list),{}
        self.summaries = {}
        for node,key in self.keys.items():
            group = self.root(node)
            self.groups[group].append(node)
            if key in self.denied:
                self.blocks[group] = self.denied[key]
            for token in self.links[node]:
                if self.stopped and stop_token(token) in self.stopped:
                    self.blocks[group] = self.stopped[stop_token(token)]

    def root(self,node):
        while node!=self.parent[node]:
            self.parent[node] = self.parent[self.parent[node]]
            node = self.parent[node]
        return node

    def add(self,node,key):
        self.keys[node] = key
        self.parent[node] = self.root(self.owners[key][0]) if self.owners[key] else node
        self.owners[key].append(node)

    def link(self,node,role,token):
        if role==3:
            self.weak[node].add(token)
            self.shared[token].add(node)
        else:
            self.links[node].add(token)
            if token in self.nodes:
                self.parent[self.root(node)] = self.root(self.nodes[token])
            self.nodes[token] = node

    def describe(self,node,item):
        if node not in self.parent:
            return
        group = self.root(node)
        if group in self.blocks:
            trigger = self.blocks[group]
            if isinstance(trigger,str):
                _,source,pos = trigger.split(':')
                item['refusal_source'] = dict(source=source,sheet_row=int(pos))
            elif trigger<0:
                item['refusal_row'] = -trigger+self.batch.sheet['header_row']
            else:
                item['refusal_lead'] = trigger
        if group not in self.summaries:
            members = self.groups[group]
            seen = set()
            related,positions = [],[]
            for x in sorted(members,key=lambda x:(x<0,abs(x))):
                if self.keys[x] in seen:
                    continue
                seen.add(self.keys[x])
                (related if x>0 else positions).append(x)
            self.summaries[group] = related[:31],positions[:31],len(seen)
        related,positions,count = self.summaries[group]
        others = [self.info[x] for x in related if self.keys[x]!=self.keys[node]]
        if others:
            item['related'] = others[:30]
        if node<0:
            numbers = [self.batch.sheet['header_row']-x for x in positions if self.keys[x]!=self.keys[node]]
            if numbers:
                item['related_rows'] = numbers[:30]
        if count>1:
            item['customer_count'] = count
        if any(any(self.root(x)!=group for x in self.shared[token]) for token in self.weak[node]):
            item['possible_customer'] = True

    def preview(self,outcomes,snippets,counts):
        previews = {r['row']:r for r in snippets}
        affected = set()
        for row in outcomes:
            n = row['row']
            if n in self.batch.stops:
                row['staff_refusal'] = self.batch.stops[n]
                row['refusal_field'] = self.batch.stop_fields[n].split('-')[0]
                counts.setdefault('staff_refusal_rows',[]).append(row['sheet_row'])
                key = self.keys[-n]
                if key not in affected and row.get('reason')!='withheld':
                    affected.add(key)
                    prior = [self.info[x]['status'] for x in self.owners[key] if x>0]
                    changes = sum(s!='rejected' for s in prior) if prior else int(row['outcome']!='filtered')
                    counts['note_excluded'] = counts.get('note_excluded',0)+changes
                    counts['note_approved'] = counts.get('note_approved',0)+prior.count('approved')
            if n in self.batch.possible:
                row['possible_refusal'] = True
            self.describe(-n,row)
            if n in previews:
                previews[n].update(row)

    def save(self,outcomes,apply):
        db,task = self.db,self.task
        schema(db)
        repair_accounts(db,task,self.batch.repairs)
        if self.batch.note_changes:
            note_schema(db)
        records = {r['row']:r for r in outcomes}
        owners = defaultdict(list)
        for ident,key in db.execute('SELECT lead,ref FROM intake_keys WHERE task=?',(task,)):
            owners[key].append(ident)
        for n,(state,_) in zip(self.batch.numbers,self.batch.rows):
            key = self.keys[-n]
            row = records[n]
            ids = owners[key]
            hard = state in ('withdrawn','declined')
            soft = n in self.batch.stops and state=='allowed' and ids and row.get('reason')!='withheld'
            if ids and state=='allowed' and row.get('reason')!='withheld':
                for field,token,decision in self.batch.note_changes.get(n,()):
                    if not decision:
                        if apply:
                            db.execute("DELETE FROM ad_notes WHERE lead=? AND field=? AND decision!='stop'",(ids[0],field))
                        continue
                    db.execute("INSERT OR REPLACE INTO ad_notes VALUES(?,?,?,?,?)",(task,ids[0],field,token,decision))
            if hard or soft:
                lead = ids[0] if ids else None
                tokens = set(self.links[-n])
                for ident in ids:
                    tokens.update(self.links[ident])
                reason = f"hold:{self.source}:{row['sheet_row']}" if hard else 'staff'
                if hard:
                    db.execute('UPDATE ad_stops SET reason=? WHERE task=? AND ref=?',(reason,task,key))
                db.executemany('INSERT OR REPLACE INTO ad_stops VALUES(?,?,?,?,?)',
                    [(task,key,lead,token,reason)
                     for token in ['']+[stop_token(t) for t in tokens]])
                if soft:
                    for ident in ids:
                        previous = db.execute('SELECT status FROM leads WHERE id=?',(ident,)).fetchone()[0]
                        if previous=='withheld':
                            continue
                        db.execute("UPDATE leads SET status='rejected' WHERE id=?",(ident,))
                        db.execute("INSERT INTO history VALUES(?,?,'rejected',?,'staff_refusal')",
                                   (ident,previous,core.stamp()))
                        ledger.log(db,task,'staff_refusal',lead=ident,previous=previous,current='rejected')
            if state!='allowed' or len(ids)!=1 or row['outcome'] in ('filtered','duplicate_in_batch'):
                continue
            if row.get('contact_changed') and not apply:
                continue
            ident = ids[0]
            if row.get('contact_changed'):
                roles = self.batch.supplied_roles[n]
                for role in roles:
                    db.execute('DELETE FROM ad_people WHERE lead=? AND role=?',(ident,role))
            db.executemany('INSERT OR IGNORE INTO ad_people VALUES(?,?,?,?)',
                           [(task,ident,role,t) for role,t in self.batch.people[n]])
        if self.stopped or self.denied:
            guard(db,task)


def withdraw(db,task,affected):
    # An explicit withdrawal can arrive through the strict form path too.
    if not affected or not ledger.exists(db,'ad_people'):
        return
    changed = False
    for ident,_,_ in affected:
        tokens = [stop_token(r[0]) for r in db.execute(
            'SELECT token FROM ad_people WHERE lead=? AND role!=3',(ident,))]
        if tokens or restricted(db,ident):
            ref = db.execute('SELECT ref FROM intake_keys WHERE lead=?',(ident,)).fetchone()[0]
            db.execute("UPDATE ad_stops SET reason='hold' WHERE task=? AND ref=? AND reason='staff'",(task,ref))
            db.executemany("INSERT OR IGNORE INTO ad_stops VALUES(?,?,?,?,'hold')",
                           [(task,ref,ident,t) for t in ['']+tokens])
            changed = True
        if ledger.exists(db,'ad_notes'):
            db.execute('DELETE FROM ad_notes WHERE lead=?',(ident,))
        db.execute('DELETE FROM ad_people WHERE lead=?',(ident,))
        if ledger.exists(db,'ad_changes'):
            db.execute('DELETE FROM ad_changes WHERE lead=?',(ident,))
    if changed:
        guard(db,task)


def related(db,task,items):
    if items and ledger.exists(db,'ad_people'):
        graph = Customers(db,task,subset=[r['id'] for r in items])
        for row in items:
            graph.describe(row['id'],row)
            # Do not expose the number of a withdrawn or expired record.
            if row.get('refusal_lead') and row['refusal_lead'] not in graph.info:
                row['refusal_lead'] = 0


def guard(db,task):
    # Older readers skip unsealed rows from mixed sources. Keep the original
    # seal private under a different name until a human releases the stop.
    graph = Customers(db,task)
    guarded = set()
    for ident,origin,raw in db.execute("SELECT id,origin,evidence FROM leads WHERE task=? AND origin GLOB 'intake:*'",(task,)):
        blocked = ident in graph.parent and graph.root(ident) in graph.blocks
        if not blocked and '"_blocked_seal"' not in raw:
            continue
        record = core.decode(raw)
        if blocked:
            guarded.add(origin[7:])
            if '_seal' not in record:
                continue
            record['_blocked_seal'] = record.pop('_seal')
        else:
            record['_seal'] = record.pop('_blocked_seal')
        db.execute('UPDATE leads SET evidence=? WHERE id=?',(core.dumps(record),ident))
    for source in guarded:
        marker = core.dumps(dict(kind='calls_guard',added=0,duplicates=0,hidden=0))
        if not db.execute('SELECT 1 FROM intake_log WHERE task=? AND source=? AND summary=?',
                          (task,source,marker)).fetchone():
            db.execute('INSERT INTO intake_log(task,at,source,summary) VALUES(?,?,?,?)',
                       (task,core.stamp(),source,marker))
