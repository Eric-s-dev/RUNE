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


def _column(secret,name):
    return adkey.digest(secret,'column',name.strip())[:24] if name else ''


def _contacts(header):
    return [i for i,name in enumerate(header) if leads.alias(name) in leads.IDENTITY]


def _anchors(secret,header,row,contacts):
    return {adkey.digest(secret,'contact',header[i],row[i].strip())[:32]
            for i in contacts if row[i].strip()}


def _other(secret,header,row,excluded):
    return _baseline(secret,[(name,str(row[i]).replace('\r\n','\n').rstrip())
                             for i,name in enumerate(header) if i not in excluded])


def sign(db,task,source,rows,bindings,mapping):
    secret = adkey.get(db)
    adkey.bind(db,adkey.checksum(secret))
    scope = _scope(secret,core.SessionTask(db,task),source)
    batch = secrets.token_hex(12)
    header = rows[0]
    names = [header[i] for i in (-7,-10,-3,-2)]
    names.extend(mapping.get(k,'') for k in ('source_id','published','remark','tag','text'))
    columns = ':'.join(_column(secret,name) for name in names)
    manifest = f'RUNE v2.{scope}.{batch}.{len(bindings)}.{columns}'
    header[-1] = manifest+'.'+adkey.digest(secret,'manifest',manifest)
    contacts = _contacts(header)
    raw_id,created = (header.index(k) if k else None for k in names[4:6])
    excluded = {len(header)-i for i in (10,3,2,1)}
    for n,(ident,revision,prior) in enumerate(bindings,2):
        row = rows[n-1]
        row.extend([prior['note'],prior.get('next_contact','')])
        base = _baseline(secret,[row[-9],*row[-2:]])
        ref = _baseline(secret,[row[-6]])
        original = row[raw_id].strip() if raw_id is not None else ''
        anchor = _baseline(secret,[original]) if original else ''
        stamp = _baseline(secret,[row[created]]) if not original and created is not None else ''
        people = ':'.join(sorted(_anchors(secret,header,row,contacts)))
        meta = '.'.join(map(str,[n,ident,revision,prior['version'],base,ref,anchor,stamp,people,
                                 _other(secret,header,row,excluded)]))
        row.append(meta+'.'+adkey.digest(secret,'row',header[-1],meta))


def _date(raw):
    value = raw.strip()
    match = re.fullmatch(
        r'(\d{4})(?:(\d{2})(\d{2})|[-./年](\d{1,2})[-./月](\d{1,2})日?)'
        r'(?:[ T](?:[01]?\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:Z|[+-]\d\d:\d\d)?)?',value)
    if not match:
        return value
    year,m,d,month,day = match.groups()
    return f'{year}-{(m or month).zfill(2)}-{(d or day).zfill(2)}'


def _safe(value,sensitive):
    try:
        assessment.validate_reason(value)
    except core.Problem:
        return False
    text = core.norm(value)
    return not any(text[i:i+size] in values for size,values in sensitive.items()
                   for i in range(len(text)-size+1))


def _signals(secret,fields):
    result = []
    for field,value in fields:
        if not value.strip():
            continue
        decision = classify(value)
        if decision in ('stop','possible'):
            result.append((field,adkey.digest(secret,'note',field,value.strip()),decision))
    return result


class Batch:
    def __init__(self,db,task,source,data):
        require(db.via!='mcp','local_operator_required')
        intake.source_name(source)
        self.task = core.SessionTask(db,task)
        self.source = source
        self.rows = []
        self.issues = defaultdict(list)
        self.missing = []
        require(data.startswith(b'PK'),'calls_xlsx')
        raw,_,_ = sheets.read(data,call_sheet=True)
        reader = csv.reader(io.StringIO(raw,newline=''))
        header = next(reader)
        markers = [i for i,name in enumerate(header) if name.startswith('RUNE v2.')]
        require(len(markers)==1,'missing_marker')
        marker = markers[0]
        title = header[marker]
        secret = adkey.get(db,create=False)
        require(secret,'missing_ad_key')
        manifest,_,proof = title.rpartition('.')
        require(re.fullmatch('[a-f0-9]{64}',proof) and
                hmac.compare_digest(proof,adkey.digest(secret,'manifest',manifest)),'missing_marker')
        _,owner,self.copy_id,size,columns = manifest.split('.')
        self.content = adkey.digest(secret,'input',core.digest(raw))
        if owner!=_scope(secret,self.task,source):
            self.issues['wrong_source'].append(1)
            return
        lookup = defaultdict(list)
        for i,name in enumerate(header):
            if name:
                lookup[_column(secret,name)].append(i)
        indexes = []
        for key in columns.split(':'):
            require(len(lookup[key])<=1,'missing_marker')
            indexes.append(lookup[key][0] if lookup[key] else None)
        ref,state_col,note_col,date_col,raw_id,created,remark,tag,text = indexes
        require(None not in indexes[:4],'missing_marker')
        excluded = {marker,state_col,note_col,date_col}
        notes = {state_col:'call_status',note_col:'call_note'}
        for col,field in ((remark,'remark'),(tag,'tag'),(text,'text')):
            if col is not None:
                notes[col] = field
        for col,name in enumerate(header):
            for field in ('remark','tag'):
                if leads.alias(name) in leads.KEYS[field]:
                    notes.setdefault(col,field+'-'+str(col))
        contacts = _contacts(header)
        private = [i for i,name in enumerate(header) if leads.private(name)]
        sensitive = defaultdict(set)
        positions,known = set(),set()
        records = []

        def reject(n,reason,signals):
            self.issues[reason].append(n)
            if signals:
                self.issues['unresolved_refusal'].append(n)

        for n,cells in enumerate(reader,2):
            if not any(cells):
                continue
            for i in private:
                value = core.norm(cells[i]).lstrip("'")
                if 2<=len(value)<=assessment.REASON:
                    sensitive[len(value)].add(value)
            signals = _signals(secret,[(field,cells[i]) for i,field in notes.items()])
            meta,_,mac = cells[marker].rpartition('.')
            if not (re.fullmatch('[a-f0-9]{64}',mac) and
                    hmac.compare_digest(mac,adkey.digest(secret,'row',title,meta))):
                reject(n,'changed_id',signals)
                continue
            pos,ident,rev,version,base,rune,original,stamp,people,other = meta.split('.')
            positions.add(int(pos))
            anchors = set(people.split(':')) if people else set()
            known.update(anchors)
            actual = _anchors(secret,header,cells,contacts)
            valid = rune==_baseline(secret,[cells[ref]])
            if original and raw_id is not None:
                valid &= original==_baseline(secret,[cells[raw_id].strip()])
            else:
                valid &= bool(anchors & actual)
                if stamp:
                    valid &= created is not None and stamp==_baseline(secret,[cells[created]])
            records.append((n,int(ident),int(rev),int(version),base,cells,signals,valid,actual-anchors,other))
        self.missing = sorted(set(range(2,int(size)+2))-positions-set(self.issues.get('changed_id',[])))
        counts = Counter(r[1] for r in records)
        for n,ident,rev,version,base,cells,signals,valid,added,other in records:
            if counts[ident]>1:
                reject(n,'duplicate',signals)
                continue
            if not valid or added & known:
                reject(n,'changed_id',signals)
                continue
            if version<0:
                reject(n,'not_approved',signals)
                continue
            if other!=_other(secret,header,cells,excluded):
                self.issues['other_edits'].append(n)
            state,note,day = cells[state_col],cells[note_col],_date(cells[date_col])
            original_values = base==_baseline(secret,[state,note,day])
            if note and not _safe(note,sensitive):
                self.issues['invalid_note'].append(n)
                note = None
            try:
                follow.validate_date(day)
            except core.Problem:
                self.issues['invalid_date'].append(n)
                day = None
            status = classify(state)
            unknown = None
            if status=='unknown':
                self.issues['unknown_status'].append(n)
                if state.strip() and _safe(state,sensitive):
                    unknown = state.strip()
            self.rows.append((n,ident,rev,version,status,note,day,signals,unknown,original_values))

    def run(self,db,task,source,*,expected=None,accept=(),choices=None):
        require(db.via!='mcp' and not db.in_transaction,'local_operator_required')
        require((task,source)==(self.task,self.source),'wrong_source')
        require(expected is not None or not (accept or choices),'invalid_form')
        choices = choices or {}
        groups = {}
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
            for n,i,rev,v,state,note,day,signals,unknown,original_values in self.rows:
                # A reused copy can deliberately restore its export values.
                # An untouched row from any other copy must never roll back edits.
                if original_values and not signals and i not in own:
                    continue
                if i not in current:
                    issues.setdefault('not_approved',[]).append(n)
                    continue
                prior = current[i]
                active = [(task,i,f,t,d) for f,t,d in signals if (i,f,t) not in decisions]
                stop = any(row[-1]=='stop' for row in active)
                status = state if state in core.FOLLOW else prior['status']
                before = dict(status=prior['status'],note=prior['note'],next_contact=prior.get('next_contact',''))
                after = dict(status=status,note=prior['note'] if note is None else note,
                             next_contact=before['next_contact'] if day is None else day)
                if original_values and own.get(i)!=prior['version']:
                    after = before
                group = None
                if unknown:
                    match = groups.setdefault(unknown,dict(group=len(groups)+1,value=unknown,rows=[]))
                    match['rows'].append(n)
                    group = match['group']
                if before==after and not active and not group:
                    continue
                conflict = prior['version'] not in (v,own.get(i)) or rev!=history[i]
                preview.append(dict(row=n,id=i,before=before,after=after,conflict=conflict,group=group,
                                    refusal='stop' if stop else 'possible' if active else ''))
                warnings.extend(active)
                if stop:
                    stops.append((i,'approved','rejected'))
                if conflict:
                    conflicts.append(n)
                    if n not in chosen:
                        continue
                selected = dict(after,status=choices[group]) if group in choices else after
                if before!=selected:
                    updates.append(dict(id=i,expected=prior['version'],**selected))
            for values in issues.values():
                values.sort()
            count = sum(r['before']!=r['after'] or bool(r['refusal']) for r in preview)
            report = dict(changes=count,rows=preview,issues=issues,missing=self.missing,
                          unknown_groups=list(groups.values()),conflicts=conflicts)
            version = calls.note_version(db,task,0)
            plan = core.digest([db.store_id,self.content,task,source,version,report,history])
            if expected is None:
                return dict(report,plan_id=plan)
            require(expected==plan,'plan_changed')
            require(chosen<=set(conflicts),'invalid_form')
            require(all(type(k) is int and 1<=k<=len(groups) and v in core.FOLLOW
                        for k,v in choices.items()),'invalid_group')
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
            changed = {item['id'] for item in updates} | {w[1] for w in warnings}
            return dict(updated=len(changed),excluded=len(stops),
                        skipped=sorted(set(conflicts)-chosen),issues=issues,missing=self.missing)
