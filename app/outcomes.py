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


# Check the original sentence before discarding anything. Negative cores
# such as "not reached" and "number does not exist" can only be non-positive
# outcomes. A question, prediction or report cannot establish any result.
_UNCERTAIN = re.compile(
    r'[?？]|吗|是否|能否|能不能|可不可以|有没有|是不是|到底|可能|大概|似乎|好像|也许|应该|'
    r'将要|明[天早晚]|下[周月次]|下个|后天|准备|打算|计划|要是|如果|假如|等|差点|想要?签|预计|即将|'
    r'听说|据说|别人|别家|其他人|他说|她说|客户说|对方说|转述|'
    r'\b(?:will|would|might|should|can|may|maybe|probably|if|when|once|unless|tomorrow|soon|later|'
    r'next|plans?|planned|planning|going to|about to|said|says|reported|reportedly|apparently|someone|another)\b|'
    r'\b(?:has|have|had|is|was|are|were|did|do|does|could) (?:he|she|they|we|you|i|it|the|our|this|customer|client)\b|'
    r'예정|계획|내일|다음주|다음달|하려고|할거|할것|다른|라고|다고|나요|습니까|까요|인가요|하면|한다면')
_NEGATIVE = re.compile(
    r'没|还未|未|不|无|别|否|尚待|拒|'
    r"\b(?:not|no|never|yet|cannot|without|hardly|[a-z]+n['’]t)\b|안|못|않|아니|없")

# Only remove complete edge tokens. Keep a completion cue for otherwise
# ambiguous verbs ("签" alone is not evidence of a sale).
_ZH_PREFIX = re.compile(
    r'今天|今日|昨天|昨日|前天|昨晚|今早|早上|上午|中午|下午|晚上|刚才|刚刚|刚好|刚|'
    r'已经|早已|已|一直|总是|始终|现在|目前|暂时|之前|终于|'
    r'(?:跟|和)?(?:这位客户|客户|顾客|对方|本人|用户|买家|他|她|我)(?:的)?|'
    r'这个(?:电话号码|手机号|号码|电话|号)|电话号码|手机号码|手机号|手机|号码|电话|这(?:是个|是)|是个|是')
_ZH_END = re.compile(r'(?:了|啦|啊|呀|哦|喽|呢|哟|哈|噢|咯|的)$')
_EN_PREFIX = re.compile(
    r"(?:(?:the |our |this )?(?:customer|client|buyer|prospect|phone|number|line)|"
    r"(?:i|we|they|he|she|it)(?:['’](?:ve|s))?|already|just|finally|still|now|"
    r"today|yesterday|earlier|this morning|this afternoon|last night|has|have|was|is|been) ")
_EN_END = re.compile(r' (?:today|yesterday|just now|earlier|this morning|this afternoon|last night|already)$')
_KO_PREFIX = re.compile(
    r'오늘|어제|방금|아까|지금|현재|이미|계속|오전|오후|'
    r'(?:고객님?|손님|상대방|본인|이번호|전화번호|번호|전화)(?:께서|이|가|은|는|와|과|로|을|를)')
_KO_END = re.compile(r'(?:입니다|이에요|예요|네요|요)$')
_PUNCT = ' .,。!！、;；~～…'


def _cores(word):
    compact = re.sub(r'(?<=[가-힣一-鿿]) +(?=[가-힣一-鿿])','',word)
    if re.search('[一-鿿]',compact):
        prefix,end = _ZH_PREFIX,_ZH_END
    elif re.search('[가-힣]',compact):
        prefix,end = _KO_PREFIX,_KO_END
    else:
        prefix,end = _EN_PREFIX,_EN_END
    completed = False
    # Try the longer form first: the subject can itself be meaningful,
    # e.g. "号码" in "号码不对" or "number" in "number does not exist".
    while compact:
        yield compact,completed
        match = end.search(compact)
        if match:
            completed |= match[0]=='了'
            compact = compact[:match.start()].rstrip(_PUNCT)
            continue
        match = prefix.match(compact)
        if not match:
            break
        completed |= match[0] in ('已经','已','早已','刚','刚才','刚刚')
        compact = compact[match.end():].lstrip(_PUNCT)


# A whole core must match. Bare actions that need an independent completion
# cue are handled separately, not promoted by removing the subject alone.
_COMPLETED = {
    'contacted': re.compile(r'(?:给(?:客户|他|她|对方))?打(?:电话)?|拨打|打给(?:客户|他|她)|致电|联系|沟通|通话|聊(?:天)?|接(?:听|电话)?|'
                            r'(?:加|添加)(?:为)?(?:微信|好友|微信好友)|微信(?:通过|加)|加上'),
    'won': re.compile(r'签(?:订|署)?(?:合同|协议)?|合同签|付|付钱|付款|收款|收钱|收到款项?|支付|下单|'
                      r'回款|到账|付清|打款|交款|转账|买|购买|订购|(?:付|交|收|收到|支付)(?:定金|订金|尾款|全款|首款|首付|货款)'),
}
_MONEY = r'(?:款项?|钱|定金|订金|尾款|首付款?|全款|货款|押金)'
PHRASES = {
    'waiting': (
        r'(?:响铃|打了|多次|拨打)?(?:没人接听?|无人(?:接听?|应答|回复)|没(?:有)?(?:人接听?|接听?|接通|打通|联系上|回复)|'
        r'未(?:能)?(?:接通?|接听|打通|联系上|回复)|无法(?:接通|联系)|打不通|联系不上)(?:电话)?|'
        r'(?:关机|占线)中?|忙音|正在通话中?|通话中|不在服务区|信号不好|打不进去|接不通|没有信号',
        r'no (?:reply|response|answer|pickup)|not reached|missed call|unreachable|'
        r"(?:did not|didn['’]t|no one|nobody) (?:answer(?:ed)?|pick(?:ed)? up)|(?:could not|couldn['’]t) reach(?: client)?|"
        r'(?:phone |line )?(?:busy|switched off|turned off|out of coverage|unavailable)',
        r'(?:통화|연결|연락)(?:실패|불가|안됨|못함)|(?:전화)?(?:부재중|미응답|무응답|응답없음|안받음|받지않음|안받아|통화중|전원꺼짐)'),
    'contacted': (
        r'(?:给(?:客户|他|她|对方))?(?:打|拨|接)(?:过|了|完|通)(?:电话)?|拨通过?|接通|'
        r'(?:接听|通话|沟通|联系|聊(?:天)?|致电|拨打|拨号|打电话|接电话)(?:过|上|好|完|成功|完成|完毕)|'
        r'(?:添加|加)(?:了|过|完|上了?|好)(?:微信|好友|微信好友)|(?:添加|加)(?:为)?(?:微信|好友|微信好友)(?:成功|完成|上)|'
        r'(?:微信|好友)(?:已)?(?:通过|加上|加过|加好|加完|已加)|(?:通过|接受)(?:了)?好友申请',
        r'(?:called|contacted|reached|phoned|spoke (?:to|with)|talked (?:to|with))'
        r'(?: (?:the )?(?:client|customer|them|him|her))?(?: by phone)?|'
        r'(?:added|connected)(?: (?:them|him|her))? (?:on )?wechat|talked|connected|got in touch|'
        r'(?:chat|conversation) completed|had a (?:chat|conversation)|spoken|picked up|answered',
        r'(?:전화|통화|연락|상담|위챗(?:친구)?추가|친구추가)(?:함|완료|했어|했습니다|했음|됨|성공|드림|드렸어|드렸습니다)'),
    'won': (
        r'(?:签约|签单|成交|成单|付款|收款|回款|到账|支付|下单|打款|转账|付清)(?:成功|完成|完毕|已完成)|'
        r'(?:合同|协议)?(?:已)?签(?:了|好|完|订|署|下)(?:合同|单|约|协议)?|下了单|'
        r'(?:付|交|收|支付|打)(?:过|完|了|清|到了?)' + _MONEY + r'|'
        + _MONEY + r'(?:已)?(?:付|收|到账|结清|付清|收到|到|交|打过来|支付)|'
        r'付(?:清|完|过)|(?:买|订购)了|转(?:了|过)账',
        r'(?:deal closed|signed (?:the |a )?(?:contract|agreement)|(?:contract|agreement) signed|closed (?:the )?deal|'
        r'paid(?: in full| (?:the |a )?(?:deposit|balance))?|(?:payment|deposit|money) received|'
        r'(?:received|got) (?:the |a )?(?:payment|deposit)|made (?:a |the )?payment|order (?:placed|confirmed)|'
        r'placed (?:an |the )?order|sale (?:closed|made)|converted|won|purchased|bought)',
        r'(?:수주|계약|계약서서명|결제|입금|판매|구매|주문|송금|계약금입금)(?:성사|완료|체결|함|했음|됨|했습니다|했어|성공|됐어|확인|확인됨)'),
    'invalid_lead': (
        r'(?:电话|手机)?号码?(?:不对|错误|有误|无效|不存在|错)|停机|销号|空号|打错(?:电话|号码|号)?|'
        r'(?:并)?(?:不是|非)(?:客户|他|她)?本人|无此号码|无此人|查无此人|号码是错的',
        r'wrong (?:contact|person|phone number)|bad number|disconnected number|(?:phone )?(?:number )?'
        r"(?:disconnected|invalid|out of service|not in service|not in use|does not exist|doesn['’]t exist|no longer in service)|"
        r'(?:phone )?number (?:is )?(?:wrong|incorrect|invalid)',
        r'(?:잘못된|틀린|없는|사용하지않는)(?:전화)?번호|(?:전화)?번호(?:가)?(?:틀림|오류|없음)|본인아님|결번|잘못걸었음'),
    'interested': (
        r'(?:很|挺|非常|比较|有点|有些)?感兴趣|有(?:点|些|一定|较强|强烈)?(?:兴趣|意愿|意向)|'
        r'(?:购买)?(?:意向|意愿|兴趣)(?:比较|较|很|挺|一般|非常)?(?:强烈?|高|大|低|弱|一般|浓厚)|'
        r'(?:想要?|需要|要|要求|索要|咨询|让发|请发)(?:了)?(?:一?份)?(?:报价单?|价格表?)|询价|问价',
        r'(?:very|highly|somewhat) interested|(?:some|high|low|strong) interest|'
        r'(?:wants?|asked for|requested) (?:a )?(?:price|pricing|quote|quotation)',
        r'(?:관심|흥미)(?:이)?(?:있음|있어|보임|많음|높음|낮음)|견적(?:서)?(?:요청|문의|원함)'),
}
PATTERNS = {key:[re.compile(p) for p in patterns] for key,patterns in PHRASES.items()}


def classify(value):
    word = core.norm(value).strip(_PUNCT)
    if word in STATES:
        return STATES[word]
    if len(word)<=80 and not _UNCERTAIN.search(word):
        negative = _NEGATIVE.search(word)
        for kernel,completed in _cores(word):
            status = STATES.get(kernel)
            if status and (not negative or status in ('waiting','invalid_lead')):
                return status
            for status,patterns in PATTERNS.items():
                if negative and status not in ('waiting','invalid_lead'):
                    continue
                if any(p.fullmatch(kernel) for p in patterns):
                    return status
            if completed and not negative:
                for status,action in _COMPLETED.items():
                    if action.fullmatch(kernel):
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
