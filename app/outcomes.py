"""Local call-sheet round trip. Keep original cells only during verification."""
from collections import Counter, defaultdict
import csv
import hmac
import io
import re
import secrets

import adkey
import assessment
import calls
import core
from core import require
import follow
import intake
import labels
import leads
import ledger
import sheets

ALIASES = {
    'waiting': '没接通|未接通|没人接|无人接听|没接|未接|未联系|电话未接通|未打通|no answer|unanswered|not contacted|부재중|연락 안 됨|미연결',
    'contacted': '已打电话|打过电话|已打|打了电话|已致电|打过了|加微信了|已加微信|加了微信|已加好友|已沟通|联系过|已接通|called|reached|added wechat|통화 완료|전화 완료|연락함|위챗 추가',
    'interested': '意向|高意向|有兴趣|感兴趣|有意向了|interested|관심|관심있음',
    'won': '已成交|签了|签单|签约|已签约|已签|已签单|成单|已付款|已下单|closed won|sold|signed|계약|계약 체결|성사',
    'invalid_lead': '空号|无效号码|号码错误|错号|停机|无效线索|wrong number|invalid number|disconnected|결번|번호 오류|없는 번호',
}
STATES = {core.norm(s):k for k,words in ALIASES.items()
          for s in [k,*labels.TEXT[k],*words.split('|')]}


# Full cells only. Completion must apply to the action, never a substring
# of a question, a negation, a forecast or a different outcome.
PHRASES = {
    'waiting': (
        r'(?:电话|对方|客户|打了|暂时|一直|多次|拨打)?(?:没人接听?|无人(?:接听?|应答|回复)|没(?:有)?(?:人接|接听?|接通|打通|联系上|回复)|未(?:能)?(?:接通?|打通|接听|联系上|回复)|无法(?:接通|联系)|打不通|联系不上)|明天再打',
        r'(?:no (?:reply|response|answer|pickup)|not reached|missed call|unreachable|(?:did not|didn[’\x27]t) (?:answer|pick up)|(?:could not|couldn[’\x27]t) reach(?: client)?)(?: yet)?',
        r'(?:통화|연결|연락)(?:실패|불가|안됨|못함)|(?:전화)?(?:부재중|미응답|무응답|응답없음|안받음|받지않음)(?:입니다)?'),
    'contacted': (
        r'(?:已经?|刚刚?|刚才)?(?:跟客户|和客户|客户)?(?:打(?:过|了)?电话|电话打|致电|拨打|联系|聊(?:天)?|沟通|通话|接通|(?:添加|加)(?:了|过)?(?:微信|好友|微信好友)|(?:微信|好友)(?:已)?加)(?:过|好|完|上|成功|完成|过了|完了|好了|上了|了|完毕)?',
        r'(?:already )?(?:called|contacted|reached|spoke (?:to|with) (?:the )?(?:client|customer|them)|added (?:on )?wechat|talked|connected)(?: today| by phone)?',
        r'(?:전화|통화|연락|상담|위챗(?:친구)?추가|친구추가)(?:함|완료|했어요|했습니다|했음|됨|성공|드림|드렸습니다)'),
    'won': (
        r'(?:已经?|成功)?(?:签(?:了|好)?(?:合同|单|约)|成交|成单|收款|收钱|收[到]?款项|付款|支付|下单|回款|到账|付清)(?:成功|完成|完毕|了)?|(?:货款|尾款|全款|款项?|定金)(?:已)?(?:付|收|到账|结清|付清|付了|收到)(?:了)?',
        r'(?:deal closed|signed contract|contract signed|closed (?:the )?deal|paid|payment received|order (?:placed|confirmed)|sale (?:closed|made)|converted|won)',
        r'(?:수주|계약|결제|입금|판매|구매|주문)(?:성사|완료|체결|함|했음|됨|했습니다|했어요|성공)'),
    'invalid_lead': (
        r'(?:电话|手机)?(?:号码?|号)(?:不对|错误|有误|无效|不存在|错了|错)|(?:已(?:经)?)?(?:停机|销号|空号)|打错(?:电话|号码|号)?了?|(?:并)?(?:不是|非)(?:客户)?本人',
        r'(?:wrong (?:contact|person|phone number)|bad number|disconnected number|(?:number )?(?:disconnected|invalid|out of service|not in service|not in use))',
        r'(?:잘못된|틀린|없는|사용하지않는)(?:전화)?번호|(?:전화)?번호(?:가)?(?:틀림|오류|없음)|본인아님|결번(?:입니다)?'),
    'interested': (
        r'(?:客户)?(?:有(?:点|些|一定|较强|强烈)?(?:兴趣|意愿|意向)|(?:意向|意愿|兴趣)(?:比较|较|很|一般|非常)?(?:强烈?|高|大|低|弱|一般|浓厚)|(?:想要?|需要|要|要求|索要|咨询|让发|请发)(?:报价单?|价格表?)|询价)',
        r'(?:(?:very|highly|somewhat) interested|(?:some|high|low|strong) interest|(?:wants?|asked for|requested) (?:a )?(?:price|pricing|quote|quotation))',
        r'(?:관심|흥미)(?:이)?(?:있음|있어요|보임|많음|높음|낮음)|견적(?:서)?(?:요청|문의|원함)'),
}
PATTERNS = {key:[re.compile(p) for p in patterns] for key,patterns in PHRASES.items()}


def classify(value):
    word = core.norm(value).strip('。.!！')
    if word in STATES:
        return STATES[word]
    if len(word)<=80:
        compact = re.sub(r'(?<=[가-힣一-鿿]) +(?=[가-힣一-鿿])','',word)
        for status,patterns in PATTERNS.items():
            if any(p.fullmatch(compact) for p in patterns):
                if status=='contacted' and re.fullmatch(r'(?:跟客户|和客户|客户)?[一-鿿]+',compact) and not re.search(
                        r'已|刚|了|过|完|好$|上$|成功|接通',compact):
                    continue
                if compact in ('付款','收款','支付','下单','回款','签合同','收钱','打错','收款项'):
                    continue
                return status
    hit,maybe = calls.classify(value)
    if word in leads.REFUSALS or hit:
        return 'stop'
    return 'possible' if maybe else 'unknown'


def _scope(secret,task,source):
    return adkey.digest(secret,'calls-v1',task.identity,task,source)[:32]


def _baseline(secret,values):
    return adkey.digest(secret,'original',*values)[:32]


def sign(db,task,source,rows,bindings):
    secret = adkey.get(db)
    adkey.bind(db,adkey.checksum(secret))
    scope = _scope(secret,core.SessionTask(db,task),source)
    batch = secrets.token_hex(12)
    # Keep the original row count independently, even when every row was deleted.
    manifest = f'RUNE v1.{scope}.{batch}.{len(bindings)}'
    rows[0][-1] = manifest+'.'+adkey.digest(secret,'manifest',manifest)
    for n,(ident,revision,prior) in enumerate(bindings,2):
        row = rows[n-1]
        row.extend([prior['note'],prior.get('next_contact','')])
        base = _baseline(secret,[row[-9],*row[-2:]])
        meta = '.'.join(map(str,[scope,batch,len(bindings),n,ident,revision,prior['version'],base]))
        row.append(meta+'.'+_seal(secret,meta,rows[0],row))


def _seal(secret,meta,header,row):
    return adkey.digest(secret,'row',meta,header,[str(x) for x in row[:-9]+row[-8:-2]])


def _date(raw):
    return re.sub(r'[ T]00:00:00(?:\.0+)?$','',raw.strip()).replace('/','-')


class Batch:
    def __init__(self,db,task,source,data):
        require(db.via!='mcp','local_operator_required')
        intake.source_name(source)
        self.task = core.SessionTask(db,task)
        self.source = source
        self.rows = []
        self.issues = defaultdict(list)
        self.missing = []
        raw,_,_ = sheets.read(data)
        reader = csv.reader(io.StringIO(raw,newline=''))
        header = next(reader)
        require(len(header)>12 and re.fullmatch(
            r'RUNE v1\.[a-f0-9]{32}\.[a-f0-9]{24}\.[0-9]{1,4}\.[a-f0-9]{64}',header[-1]),'return_sheet')
        secret = adkey.get(db,create=False)
        require(secret,'missing_ad_key')
        scope = _scope(secret,self.task,source)
        positions = set()
        _,owner,copy_id,size,proof = header[-1].split('.')
        self.copy_id = copy_id
        if owner!=scope:
            self.issues['wrong_source'].append(1)
            self.content = adkey.digest(secret,'scope',header[-1])
            return
        require(hmac.compare_digest(proof,adkey.digest(secret,'manifest',header[-1].rsplit('.',1)[0])),
                'return_sheet')
        private = [i for i,name in enumerate(header[:-12]) if leads.private(name)]
        # Index private values only while parsing. A pasted handle may belong to
        # a different row. Search bounded notes by length, never echo a match.
        sensitive = defaultdict(set)
        records = []
        for n,cells in enumerate(reader,2):
            if not any(cells):
                continue
            for i in private:
                value = core.norm(cells[i]).lstrip("'")
                if 2<=len(value)<=assessment.REASON:
                    sensitive[len(value)].add(value)
            token = cells[-1]
            if not re.fullmatch(r'[a-f0-9]{32}\.[a-f0-9]{24}\.\d{1,4}\.\d{1,4}\.\d{1,19}\.\d{1,19}\.-?\d{1,19}\.[a-f0-9]{32}\.[a-f0-9]{64}',token):
                self.issues['changed_id'].append(n)
                continue
            bound,batch,total,pos,ident,rev,version,base,mac = token.split('.')
            if bound!=scope:
                self.issues['wrong_source'].append(n)
                continue
            if not hmac.compare_digest(mac,_seal(secret,token.rsplit('.',1)[0],header,cells[:-1])):
                self.issues['changed_id'].append(n)
                continue
            require(batch==copy_id and size==total,'mixed_copies')
            positions.add(int(pos))
            records.append((n,int(ident),int(rev),int(version),base,cells))
        self.missing = sorted(set(range(2,int(size)+2))-positions)
        counts = Counter(r[1] for r in records)
        for n,ident,rev,version,base,cells in records:
            if counts[ident]>1:
                self.issues['duplicate'].append(n)
                continue
            if version<0:
                self.issues['not_approved'].append(n)
                continue
            state,note,day = cells[-10],cells[-3],_date(cells[-2])
            if base==_baseline(secret,[state,note,day]):
                continue
            invalid = False
            try:
                if note:
                    assessment.validate_reason(note)
                    text = core.norm(note)
                    require(not any(text[i:i+size] in values for size,values in sensitive.items()
                                    for i in range(len(text)-size+1)),'invalid_note')
            except core.Problem:
                self.issues['invalid_note'].append(n)
                invalid = True
            try:
                follow.validate_date(day)
            except core.Problem:
                self.issues['invalid_date'].append(n)
                invalid = True
            status = classify(state)
            signals = []
            for field,value in [('call_status',state),('call_note',note)]:
                decision = classify(value)
                if decision in ('stop','possible'):
                    signals.append((field,adkey.digest(secret,'note',field,value.strip()),decision))
            if status=='unknown':
                self.issues['unknown_status'].append(n)
                invalid = True
            if invalid:
                # Invalid edits must not suppress a refusal in the other cell.
                if not signals:
                    continue
                status,note,day = None,None,None
            self.rows.append((n,ident,rev,version,status,note,day,signals))
        self.content = adkey.digest(secret,'input',self.rows,self.missing,self.issues)

    def run(self,db,task,source,*,expected=None,accept=()):
        require(db.via!='mcp' and not db.in_transaction,'local_operator_required')
        require((task,source)==(self.task,self.source),'wrong_source')
        require(expected is not None or not accept,'invalid_form')
        with db:
            db.execute('BEGIN IMMEDIATE' if expected is not None else 'BEGIN')
            core.config(db,self.task)
            scope,params = ledger.visible(db,task)
            current = {}
            history = {}
            ids = [row[1] for row in self.rows]
            for start in range(0,len(ids),400):
                group = ids[start:start+400]
                core.check_intake_links(db,task,group)
                slots = ','.join('?' for i in group)
                items = []
                for ident,revision in db.execute(f"""SELECT id,(SELECT max(rowid) FROM history WHERE lead=id)
                    FROM leads WHERE status='approved' AND task=? AND origin=? AND id IN ({slots})"""+scope,
                    [task,'intake:'+source]+group+params):
                    items.append(dict(id=ident,status='approved'))
                    history[ident] = revision
                core._follow(db,items)
                current.update((item['id'],item['follow']) for item in items)
            own = {}
            if ledger.exists(db,'call_versions'):
                own = dict(db.execute('SELECT lead,version FROM call_versions WHERE copy=?',(self.copy_id,)))
            decisions = {}
            if ledger.exists(db,'ad_notes'):
                decisions = {(i,f,t):d for i,f,t,d in db.execute(
                    'SELECT lead,field,token,decision FROM ad_notes WHERE task=?',(task,))}
            issues = {k:list(v) for k,v in self.issues.items()}
            preview,conflicts,updates,warnings,stops = [],[],[],[],[]
            chosen = set(accept)
            for n,i,rev,v,state,note,day,signals in self.rows:
                if i not in current:
                    issues.setdefault('not_approved',[]).append(n)
                    continue
                prior = current[i]
                active = [(task,i,f,t,d) for f,t,d in signals if (i,f,t) not in decisions]
                stop = any(row[-1]=='stop' for row in active)
                status = state if state in core.FOLLOW else prior['status']
                before = dict(status=prior['status'],note=prior['note'],next_contact=prior.get('next_contact',''))
                after = before if state is None else dict(status=status,note=note,next_contact=day)
                if before==after and not active:
                    continue
                conflict = prior['version'] not in (v,own.get(i)) or rev!=history[i]
                preview.append(dict(row=n,id=i,before=before,after=after,conflict=conflict,
                                    refusal='stop' if stop else 'possible' if active else ''))
                if conflict:
                    conflicts.append(n)
                    if n not in chosen:
                        continue
                warnings.extend(active)
                if stop:
                    stops.append((i,'approved','rejected'))
                if before!=after:
                    updates.append(dict(id=i,expected=prior['version'],**after))
            report = dict(changes=len(preview),rows=preview,issues=issues,missing=self.missing,conflicts=conflicts)
            version = calls.note_version(db,task,0)
            plan = core.digest([db.store_id,self.content,task,source,version,report,history])
            if expected is None:
                return dict(report,plan_id=plan)
            require(expected==plan,'plan_changed')
            require(chosen<=set(conflicts),'invalid_form')
            if updates:
                follow.write(db,task,updates,current)
                # Only the last copy that actually wrote this exact version can
                # continue editing it. Ordinary follow writes advance the version.
                db.execute("""CREATE TABLE IF NOT EXISTS call_versions(
                    lead INTEGER PRIMARY KEY REFERENCES followups(lead) ON DELETE CASCADE,
                    copy TEXT NOT NULL, version INTEGER NOT NULL)""")
                db.executemany('INSERT OR REPLACE INTO call_versions VALUES(?,?,?)',
                               [(item['id'],self.copy_id,item['expected']+1) for item in updates])
            if warnings:
                calls.schema(db)
                calls.note_schema(db)
                db.executemany('INSERT OR REPLACE INTO ad_notes VALUES(?,?,?,?,?)',warnings)
                for _,ident,_,_,decision in warnings:
                    ledger.log(db,task,'staff_refusal' if decision=='stop' else 'possible_refusal',lead=ident)
            if stops:
                for start in range(0,len(stops),400):
                    core.review_changes(db,task,stops[start:start+400],'staff_refusal')
                for ident,_,_ in stops:
                    key = db.execute('SELECT ref FROM intake_keys WHERE lead=?',(ident,)).fetchone()[0]
                    tokens = [calls.stop_token(r[0]) for r in db.execute(
                        'SELECT token FROM ad_people WHERE lead=? AND role!=3',(ident,))]
                    db.executemany("INSERT OR IGNORE INTO ad_stops VALUES(?,?,?,?,'staff')",
                                   [(task,key,ident,t) for t in ['']+tokens])
                calls.guard(db,task)
            db.check_store()
            return dict(updated=len(preview)-len(conflicts)+len(chosen),excluded=len(stops),
                        skipped=sorted(set(conflicts)-chosen),issues=issues,missing=self.missing)
