"""Explicit local lead sheets. Only projected, permitted fields survive planning."""
import codecs
import hashlib
import io
import re
import unicodedata

import core
import adkey
import calls
import sheets
import intake
from core import Problem, require


MAX_ROWS = 5000


def decode(data, *, header_keys=None):
    require(isinstance(data,bytes) and 0 < len(data) <= sheets.LIMIT,'size_limit')
    require(not data.startswith((b'PK\x03\x04',b'\xd0\xcf\x11\xe0')),'save_csv_utf8')
    for bom,codec,label in [(codecs.BOM_UTF8,'utf-8-sig','UTF-8 BOM'),
                            (codecs.BOM_UTF16_LE,'utf-16','UTF-16 LE'),
                            (codecs.BOM_UTF16_BE,'utf-16','UTF-16 BE')]:
        if data.startswith(bom):
            choices = [(codec,label)]
            break
    else:
        choices = [('utf-8','UTF-8'),('gb18030','GB18030')]
    candidates = {}
    for codec,label in choices:
        try:
            raw = data.decode(codec)
        except UnicodeDecodeError:
            continue
        require(not re.search(r'[\x00\ufffd]|^\s*<',raw),'save_csv_utf8')
        candidates.setdefault(raw,label)
    require(candidates,'save_csv_utf8')
    if len(candidates)>1:
        # Both strict codecs accepted the bytes but disagree on the text.
        # Only recognized headers can disambiguate. Never infer from messages.
        scores = {}
        for raw in candidates:
            header = re.split(r'[,\t]',raw.split('\n',1)[0])
            scores[raw] = sum(alias(n) in (HEADER_KEYS if header_keys is None else header_keys) for n in header)
        require(len(set(scores.values()))>1,'save_csv_utf8')
        raw = max(scores,key=scores.get)
    else:
        raw = next(iter(candidates))
    return raw,candidates[raw]


def key(name):
    return re.sub(r'[\W_]+','',core.norm(name))


def alias(name):
    return key(re.sub(r'\([^()]*\)','',unicodedata.normalize('NFKC',name)))


IDENTITIES = ('小红书号 用户小红书号 用户小红书id 小红书id 用户id 平台用户编号 用户编号 抖音号 抖音id openid userid uid',
              '手机号 手机号码 联系电话 电话号码 电话 手机 客户手机号 客户电话 联系手机 phone mobile telephone 휴대폰 전화번호 휴대폰번호 手机号1 座机 固话 landline',
              '微信号 微信 微信id wechat wechatid weixin 위챗')
IDENTITY = {key(n):i for i,group in enumerate(IDENTITIES) for n in group.split()}
NEW_ALIASES = {key(n) for n in '平台用户编号 用户编号 휴대폰번호 手机号1 座机 固话 landline'.split()}
RESERVED = re.compile(r'小红书id|创意id|计划id|标注客服|链接|url|客服姓名|广告主id|^客服$')
FLAGS = {'是否开口','是否留资','是否自动识别'}


def private(name):
    if alias(name) in ('campaignname','creativename') and key(name)==alias(name):
        return False
    return (PRIVATE.search(key(name)) or RESERVED.search(key(name)) or alias(name) in IDENTITY)


ALIASES = {
    'source_id':'id source_id submission_ref lead_id lead_no reference 编号 线索编号 线索id 线索号 客资id 客资编号 表单编号 咨询id 留资id 商机id 表单id 提交编号 리드id 리드번호 문의번호 제출번호 번호',
    'text':'text message comment inquiry service_request 留言 留言内容 用户留言 客户留言 咨询留言 留言信息 用户需求 表单留言 线索内容 咨询内容 需求描述 正文 문의 문의내용 메시지 요청내용 내용',
    'context':'context source_note campaign note 上下文 来源笔记 笔记标题 来源 广告名称 출처 맥락 캠페인 광고명',
    'campaign':'广告计划 广告计划名称 计划名称 推广计划 推广计划名称 广告组名称 campaign_name',
    'creative':'创意名称 广告创意 创意标题 creative_name',
    'remark':'备注 客服备注 线索备注 remark remarks staff_note staff_notes notes 메모 비고 상담메모 상담내용',
    'tag':'线索标签 客户标签 标签 tag tags lead_tag lead_tags 태그 라벨 리드태그',
    'region':'region area city province country 地区 区域 国家 省份 城市 지역 국가 도시',
    'language':'language lang locale 语言 语种 언어',
    'published':'published created_at create_time submitted_at timestamp date time 创建时间 线索创建时间 线索生成时间 线索获取时间 线索产生时间 获取时间 线索时间 表单提交时间 线索提交时间 转化时间 留资日期 提交时间 发布时间 时间 留资时间 생성시간 생성일시 제출시간 등록일시 작성일시',
    'permission':('permission consent consent_status processing_permission authorization contact_consent '
                  'consent_to_contact contact_permission opt_in agreed agree marketing_consent '
                  '授权状态 处理许可状态 是否授权 许可 处理许可 授权 是否同意 同意 处理授权 是否同意联系 同意联系 '
                  '是否愿意被联系 是否愿意联系 是否愿意回访 是否愿意接受回访 可否回访 能否回访 可否联系 能否联系 '
                  '是否允许联系 允许联系 联系许可 联系授权 是否授权联系 是否同意接收营销信息 '
                  '개인정보수집동의 동의 동의여부 처리동의 개인정보처리동의 수신동의 수신동의여부 마케팅수신동의'),
}
KEYS = {field:{key(s) for s in words.split()} for field,words in ALIASES.items()}


HEADER_KEYS = set().union(*KEYS.values())
PRIVATE = re.compile(
    r'手机|电话|座机|联系|联络|微信|微讯|微号|邮箱|邮件|电邮|姓名|名字|昵称|称呼|称谓|地址|住址|街道|邮编|'
    r'证件|证书编号|身份证|护照|账号|帐号|用户id|客户id|个人id|用户名|客户名|账户|真实名|性别|生日|出生|'
    r'银行卡|小红书号|抖音号|头像|快手号|'
    r'phone|mobile|telnumber|eaddress|mailaddress|cellular|contact|wechat|weixin|wx|vx|qq|email|'
    r'mailbox|name|address|street|passport|identity|nationalid|idcard|userid|customerid|openid|'
    r'unionid|account|handle|idnumber|governmentid|personalid|whatsapp|kakao|telegram|gender|birth|'
    r'postal|zipcode|socialsecurity|휴대|핸드폰|전화|연락|이메일|메일|이름|성명|실명|닉네임|고객명|신청자명|'
    r'주소|우편번호|주민|여권|신분|위챗|계정|카카오|성별|생년|아이디|사용자id|고객id|'
    r'^(tel|telno|fax|mail|cell|ssn|dob|zip|uid|im|idno|姓名拼音)$')


# These headers ask the opposite question. A yes/no mapping cannot
# establish permission, even if a separate positive field is present.
REVERSE_PERMISSION = re.compile(
    r'退订|退訂|取消订阅|取消訂閱|拒绝|拒絕|拒收|拒接|撤回|(?:撤销|取消)授权|勿扰|勿擾|免打扰|免打擾|'
    r'不愿|不願|不同意|未同意|未授权|不允许|不接受|不希望|不可以|'
    r'(?:不想|不要|禁止|请勿|不得|不再|无需|谢绝|不)(?:被|再)?(?:联系|回访|联络|致电|打扰|接收)|'
    r'opt(?:ed|ing)?out|unsubscri|(?:donot|dont|never|not|no)(?:contact|call|disturb|email|sms|marketing|'
    r'consent|permission|agree|willing|send|wishto|wantto)|unwilling|withdraw|revok|refus|declin|disagree|'
    r'(?:^|is)dnc(?:flag|status)?$|거부|거절|철회|미동의|원(?:하지|치)않|(?:연락|수신)(?:차단|금지|안함)|(?:동의|구독)취소')


PERMISSION_HINT = re.compile(
    r'愿意|願意|可否|能否|回访|回訪|接收|订阅|訂閱|subscri|willing|원함|희망|'
    r'同意|授权|授權|许可|許可|允许|接受联系|consent|permission|agree|optin|'
    r'authori[sz]|allowcontact|donotcontact|동의|수신|허용|철회')


def permission_candidate(name):
    return alias(name) in KEYS['permission'] or bool(PERMISSION_HINT.search(key(name)))


def columns(names, mapping=None, *, not_permission=(), refusals=()):
    require(0 < len(names) <= 128 and all(n.strip() and n.isprintable() and len(n)<=100
                                        for n in names),'invalid_sheet_header')
    reverse = [n for n in names if REVERSE_PERMISSION.search(key(n))]
    if reverse:
        raise Problem('reverse_permission',columns=reverse)
    possible = [n for n in names if permission_candidate(n)]
    known = [n for n in possible if alias(n) in KEYS['permission']]
    def fail(code,fields):
        raise Problem(code,headers=names,fields=fields,permission_candidates=possible,
                      no_matches=not any(alias(n) in HEADER_KEYS for n in names))
    if len(set(names))!=len(names):
        fail('duplicate_headers',[])
    result = {} if mapping is None else mapping
    if not (isinstance(result,dict) and set(result)<=set(KEYS)
            and all(isinstance(v,str) and v in names for v in result.values())):
        fail('invalid_sheet_mapping',[])
    result = result.copy()
    if alias(result.get('text','')) in KEYS['remark'] | KEYS['tag']:
        fail('invalid_sheet_mapping',['text'])
    if alias(result.get('permission','')) in FLAGS:
        fail('permission_column',['permission'])
    excluded = set(not_permission)
    unresolved = []
    for field,aliases in KEYS.items():
        if field in result:
            continue
        candidates = [n for n in names if alias(n) in aliases and n not in result.values()
                      and not (field=='permission' and n in excluded)]
        if len(candidates)==1:
            result[field] = candidates[0]
        elif candidates:
            unresolved.append(field)
    identities = sorted((n for n in names if alias(n) in IDENTITY),key=lambda n:IDENTITY[alias(n)])
    if 'source_id' not in result and 'source_id' not in unresolved:
        if not (identities and 'published' in result):
            unresolved.append('source_id')
            if 'text' not in result and 'text' not in unresolved:
                unresolved.append('text')
    # Only discarded columns need this fallback. A message may itself be a refusal.
    possible.extend(n for n in names if n in refusals and alias(n) not in FLAGS and n not in result.values() and n not in possible)
    if (not excluded<=set(possible) or excluded.intersection(result.values())
            or (known and set(known)<=excluded)):
        fail('permission_column',['permission'])
    if any(n not in excluded and n!=result.get('permission') for n in possible):
        if 'permission' not in unresolved:
            unresolved.append('permission')
        if unresolved==['permission'] and len(known)<=1:
            fail('permission_column',unresolved)
    if unresolved:
        fail('choose_headers',unresolved)
    if len(set(result.values()))!=len(result):
        fail('invalid_sheet_mapping',[])
    for field,name in result.items():
        # A contact-consent header may contain “contact”. Only the
        # permission parser can consume it, never an evidence field.
        if field=='permission' and permission_candidate(name):
            continue
        if private(name):
            fail('private_column',[field])
    return result


def _contact_columns(names,permission,*,previous=False):
    # Keep a unique phone/handle stable across aliases. With multiple numbers
    # the header matters too, so swapping primary and secondary is detectable.
    roles = {}
    for name in names:
        if name==permission:
            continue
        label = alias(name)
        if label in IDENTITY and not (previous and label in NEW_ALIASES):
            roles[name] = str(IDENTITY[label])
        elif re.search(r'(电话|手机|座机|微信|phone|mobile|wechat|weixin|휴대|전화|위챗|^tel|^wx)'
                       r'(号|号码|id|number|no|번호)?[0-9]*$',label):
            roles[name] = label
    for role in set(roles.values()):
        group = [name for name,value in roles.items() if value==role]
        if len(group)>1:
            for name in group:
                roles[name] = core.norm(name)
    return roles


def project(raw, fmt, mapping, *, not_permission=(), secret=None, original=None, unsafe=(), legacy=False, repairs=None):
    if fmt is None:
        first = next((line for line in io.StringIO(raw) if line.strip()),'')
        fmt = 'tsv' if '\t' in first else 'csv'
    require(fmt in ('csv','tsv'),'save_csv_utf8')
    stream = io.StringIO(raw,newline='')
    reader = core.csv_records(stream,fmt)
    leading = 0
    names = next(reader,None)
    while names is not None and (not any(c.strip() for c in names) or
                                 (sum(bool(c.strip()) for c in names)==1 and
                                  not any(alias(c) in HEADER_KEYS for c in names))):
        leading += 1
        names = next(reader,None)
    require(names and len(names)<=128,'invalid_sheet_header')
    # Never treat exported decisions as fresh evidence, even in older copies.
    import labels
    if any(n.startswith(('RUNE v1.','RUNE v2.')) for n in names) or (sum(n.startswith('RUNE ') for n in names)>=3 and
                              any('RUNE '+v in names for v in labels.TEXT['follow'])):
        raise Problem('return_sheet')
    unnamed = [i for i,n in enumerate(names) if not n.strip()]
    named = [n for n in names if n.strip()]
    start = stream.tell()
    refusals = set()
    populated = set()
    boolean = set(named)
    numbers = []
    count = 0
    blanks = leading
    for line,cells in enumerate(reader,1):
        if not any(c.strip() for c in cells):
            blanks += 1
            continue
        for i in unnamed:
            if i<len(cells) and cells[i].strip():
                raise Problem('unnamed_column',column=i+1,row=line,sheet_row=line+leading+1)
        if len(cells)<len(names) and not any(n.strip() for n in names[len(cells):]):
            cells.extend(['']*(len(names)-len(cells)))
        count += 1
        if count<=MAX_ROWS and len(cells)==len(names):
            numbers.append(line)
            for name,cell in zip(names,cells):
                value = core.norm(cell)
                if not value:
                    continue
                populated.add(name)
                if value not in BOOLEANS:
                    boolean.discard(name)
                if value in REFUSALS:
                    refusals.add(name)
    if count>MAX_ROWS:
        raise Problem('split_sheet',received=count,limit=MAX_ROWS)
    require(count and len(numbers)==count,'invalid_csv')
    resolved = columns(named,mapping,not_permission=not_permission,refusals=refusals)
    indexes = {field:names.index(name) for field,name in resolved.items()}
    meta = dict(header_row=leading+1,format=fmt,mapping=resolved,dropped=[n for n in named if n not in resolved.values()],
                empty_columns=[i+1 for i in unnamed],blank_rows=blanks,row_numbers=numbers,
                not_permission=[n for n in names if n in not_permission])
    identity = sorted([n for n in named if alias(n) in IDENTITY],key=lambda n:IDENTITY[alias(n)])
    flags = [n for n in meta['dropped'] if n in boolean and n in populated and not permission_candidate(n)]
    if flags:
        meta.update(boolean_columns=flags,
                    boolean_notice='Ignored yes/no columns. Check that they are unrelated to permission.')
    # Re-read the bounded input so that no discarded cells are cached.
    stream.seek(start)
    rows = []
    if original is not None:
        original.append(names)
    contacts = _contact_columns(named,resolved.get('permission'))
    personal = {n for n in named if private(n) and n!=resolved.get("permission")}
    roles = {n:IDENTITY[alias(n)] for n in identity}
    old_identity = [name for name in identity if alias(name) not in NEW_ALIASES]
    previous = _contact_columns(named,resolved.get('permission'),previous=True) if legacy and len(old_identity)!=len(identity) else None
    note_columns = [(names.index(resolved[field]),field) for field in ('remark','tag','text')
                    if field in resolved]
    for i,name in enumerate(names):
        if name not in resolved.values():
            for field in ('remark','tag'):
                if alias(name) in KEYS[field]:
                    note_columns.append((i,field+'-'+str(i)))
    for line,cells in enumerate(core.csv_records(stream,fmt),1):
        if not any(c.strip() for c in cells):
            continue
        cells.extend(['']*(len(names)-len(cells)))
        if original is not None:
            original.append(cells)
        row = {field:cells[i] for field,i in indexes.items()}
        for field in ('text','context','campaign','creative','remark','tag'):
            if field in row and not row[field].strip():
                row[field] = ''
        for i,field in note_columns:
            note = cells[i].strip()
            if not note:
                continue
            hard = PERMISSIONS.get(core.norm(note)) if field.startswith('tag') else None
            if hard in intake.HOLD:
                if PERMISSIONS.get(core.norm(row.get('permission','')))!='withdrawn':
                    row['permission'] = hard
                continue
            hit,maybe = calls.classify(note)
            if hit:
                row['_stop'] = hit
            if secret or hit or maybe:
                token = adkey.digest(secret,'note',field,note) if secret and (hit or maybe) else ''
                row.setdefault('_signals',[]).append((field,token,hit,maybe))
        extracted = []
        if secret:
            people = row['_people'] = []
            supplied = row['_roles'] = set()
            for name,raw_value in zip(names,cells):
                if name not in roles or not raw_value.strip():
                    continue
                role = roles[name]
                supplied.update((1,3) if role==1 else (2,4) if role==2 else (0,))
                account = calls.identity(secret,role,raw_value,repairs=repairs if legacy else None,
                                         private_values=extracted)
                if account:
                    people.append(account)
            contact = sorted((contacts[n],v) for n,v in zip(names,cells) if n in contacts)
            if contact and not any(v.strip() for _,v in contact):
                row['_blank_contacts'] = True
            other = sorted((n,v) for n,v in zip(names,cells) if n not in contacts)
            if previous is not None:
                before = sorted((previous[n],v) for n,v in zip(names,cells) if n in previous)
                rest = sorted((n,v) for n,v in zip(names,cells) if n not in previous)
                row['_previous'] = dict(contact=adkey.digest(secret,'contact',before),
                                        other=adkey.digest(secret,'other',rest))
            row['_seal'] = dict(contact=adkey.digest(secret,'contact',contact),
                                other=adkey.digest(secret,'other',other),
                                fields={role:adkey.digest(secret,'field',role,v) if v.strip() else ''
                                        for role,v in contact})
        if 'source_id' not in row or (not row['source_id'].strip() and identity and 'published' in row):
            require(secret,'ad_key_required')
            stamp = canonical_time(row['published'])
            parsed = LOCAL_TIME.fullmatch(row['published'].strip().replace('年','-').replace('月','-').replace('日',' '))
            def candidate(name,value):
                group = roles[name]
                if group==1:
                    value = re.sub(r'[ ()-]','',value)
                ref = 'ad-'+adkey.digest(secret,'identity',group,value,stamp)[:24]
                if parsed:
                    return (*calls.clock(secret,group,value,stamp,bool(parsed[7]),legacy),ref)
                return ref,True,(),ref
            values = {name:cells[names.index(name)].strip().lstrip("'").strip() for name in identity}
            old = next((k for k in old_identity if values[k]),None)
            name = next((k for k,v in values.items() if v and not calls.placeholder(core.norm(v))),None)
            if name:
                used = meta.setdefault('identity',[])
                if name not in used:
                    used.append(name)
                if re.fullmatch(r'[+-]?\d+(?:\.\d*)?e[+-]?\d+',core.norm(values[name])):
                    row['_error'] = 'scientific_reference'
                current = candidate(name,values[name])
                row['source_id'] = current[-1]
                if parsed or old and old!=name:
                    row['_minute'] = current
                if old and old!=name:
                    row['_legacy'] = candidate(old,values[old])
                if not stamp and '_error' not in row:
                    row['_error'] = 'missing_creation_time'
            else:
                row['_error'] = 'missing_identity'
        if unsafe and any((line+leading+1,i+1) in unsafe for i,n in enumerate(names)
               if n==resolved.get('source_id') or n in identity):
            row['_error'] = 'scientific_reference'
        # A known personal value repeated in a note must not become evidence.
        sensitive = [v.strip() for n,v in zip(names,cells) if n in personal and v.strip()]
        ref = row.get('source_id','').strip().lstrip("'")
        if ref in sensitive or (extracted and core.norm(ref) in extracted):
            row['_error'] = 'phone_reference' if core.MOBILE.fullmatch(ref) else 'private_column'
        for field in ('text','context','region','language','campaign','creative','remark','tag'):
            if row.get(field):
                for value in sensitive:
                    if len(value)>1 and value in row[field]:
                        row[field] = row[field].replace(value,MARK)
                        row['_masked'] = True
                for handle in extracted:
                    masked,count = re.subn(re.escape(handle),MARK,unicodedata.normalize('NFKC',row[field]),flags=re.I)
                    if count:
                        row[field] = masked
                        row['_masked'] = True
        rows.append(row)
    return meta,rows


def reference(value):
    value = value.strip(" \t").removeprefix("'").strip(" \t")
    quoted = re.fullmatch(r'="([^"]+)"',value)
    if quoted:
        value = quoted[1].strip(" \t")
    normalized = core.norm(value)
    require(not re.fullmatch(r'[+-]?\d+(?:\.\d*)?e[+-]?\d+',normalized),'scientific_reference')
    if normalized.isdigit():
        require(not core.MOBILE.fullmatch(normalized),'phone_reference')
    elif re.fullmatch(r'[+\d ().-]+',normalized):
        require(not 7<=len(re.sub(r'\D','',normalized))<=15,'phone_reference')
    require(re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,63}',value),'invalid_reference')
    return value


STATEMENT = 'I verified permission for local review of every row in this batch.'
STATES = {
    'allowed':('allowed','yes','y','true','愿意','可以','同意','已同意','允许','已授权','是','동의','허용','예'),
    'unknown':('','unknown','未知','不明','미확인'),
    'declined':('declined','refused','denied','disagree','no consent','do not contact','do not call',
                'do not disturb','no','n','false','不愿意','不可以','拒绝','已拒绝','拒收','不接受','不愿联系',
                '不愿被联系','不愿意被联系','拒绝联系','请勿联系','否','不同意','未同意','未授权','不允许',
                '勿扰','免打扰','不要联系','거부','거절','미동의','아니오','아니요','원하지 않음','원하지않음',
                '수신 거부','수신거부','거부함','거절함'),
    'withdrawn':('withdrawn','opt out','opt-out','opted out','opted-out','unsubscribed','退订','已退订',
                 '取消订阅','撤回','已撤回','철회'),
}
PERMISSIONS = {word:state for state,words in STATES.items() for word in words}


BOOLEANS = {'yes','no','true','false','y','n','是','否','예','아니오','아니요'}
REFUSALS = set(STATES['declined']+STATES['withdrawn']) - BOOLEANS


LOCAL_TIME = re.compile(
    r'([0-9]{4})([-/.])([0-9]{1,2})\2([0-9]{1,2})[ T]+'
    r'([0-9]{1,2}):([0-9]{1,2})(?::([0-9]{1,2})(\.[0-9]{1,6})?)?'
    r'\s*(Z|[+-][0-9]{2}:[0-9]{2})?')


def canonical_time(value):
    raw = value.strip().replace('年','-').replace('月','-').replace('日',' ')
    stamp = LOCAL_TIME.fullmatch(raw)
    if not stamp:
        return raw
    return (f'{stamp[1]}-{stamp[3]:0>2}-{stamp[4]:0>2}T{stamp[5]:0>2}:'
            f'{stamp[6]:0>2}:{stamp[7] or "00":0>2}{(stamp[8] or "").rstrip("0").rstrip(".")}{stamp[9] or ""}')


def publication(row,n,sheet):
    value = row.pop('published','').strip()
    if not value:
        return
    value = value.replace('年','-').replace('月','-').replace('日',' ')
    stamp = LOCAL_TIME.fullmatch(value)
    if stamp:
        zone = stamp[9] or sheet['offset']
        local = (f'{stamp[1]}-{stamp[3]:0>2}-{stamp[4]:0>2}T{stamp[5]:0>2}:'
                 f'{stamp[6]:0>2}:{stamp[7] or "00":0>2}{stamp[8] or ""}')
        try:
            # Validate the calendar even when no time zone was provided.
            core.instant(local+(zone or 'Z'))
        except Problem:
            pass
        else:
            if zone:
                row['published'] = local+zone
            else:
                sheet['missing_timezone'].append(n)
            return
    # Neither a date alone nor a time of day locates a publication instant.
    sheet['omitted_times'].append(n)


class Batch(intake.Batch):
    def __init__(self,data,fmt=None,mapping=None,*,offset=None,not_permission=(),owned=True,db=None,original=None,create_key=True,
                 suffix='',sheet_name=None):
        require(offset is None or re.fullmatch(r'[+-](?:0[0-9]|1[0-4]):[0-5][0-9]',offset)
                and (offset[1:3]!='14' or offset.endswith(':00')),'invalid_offset')
        suffix = suffix.lower()
        require(suffix!='.xlsm','xlsx_macro')
        require(suffix!='.xls','xlsx_legacy')
        if data.startswith(b'\xd0\xcf\x11\xe0'):
            raise Problem('xlsx_encrypted' if suffix=='.xlsx' else 'xlsx_legacy')
        details,unsafe = {},set()
        if suffix=='.xlsx' or fmt=='xlsx' or (data.startswith(b'PK\x03\x04') and len(data)>4):
            if not data.startswith(b'PK'):
                raise Problem('xlsx_html' if data.lstrip(b'\xef\xbb\xbf \r\n\t').startswith(b'<') else
                              'xlsx_delimited' if b',' in data or b'\t' in data else 'xlsx_invalid')
            raw,details,unsafe = sheets.read(data,sheet_name)
            fmt,encoding = 'csv','XLSX'
        else:
            require(not sheet_name,'xlsx_required')
            raw,encoding = decode(data)
        secret = adkey.get(db,create=create_key) if db is not None else None
        self.key_check = adkey.checksum(secret) if secret else None
        self.repairs,self.supplied_roles = {},{}
        sheet,rows = project(raw,fmt,mapping,not_permission=not_permission,secret=secret,original=original,unsafe=unsafe,
                             legacy=bool(db and calls.ledger.exists(db,'intake_keys')),repairs=self.repairs)
        if details:
            sheet.update(format='xlsx',**details)
        self.extras = {}
        sheet.update(encoding=encoding,offset=offset,missing_timezone=[],omitted_times=[],permission='per_row')
        self.owned = owned
        sheet['mode'] = 'own_ad' if owned else 'keywords'
        self.mapping = sheet['mapping']
        self.has_contacts = bool(_contact_columns(sheet['dropped'],None))
        if 'permission' not in self.mapping:
            sheet.update(permission='confirmation_required',statement=STATEMENT)
        self.sheet = sheet
        self.fmt = sheet['format']
        self.content_id = core.digest(['leads-v1',hashlib.sha256(data).hexdigest(),fmt,mapping,offset])
        self.people,self.stops,self.times,self.legacy = {},{},{},{}
        self.signals,self.previous = {},{}
        self.blank_contacts = set()
        self.numbers,complete,self.skipped = [],[],[]
        for i,(n,row) in enumerate(zip(sheet.pop('row_numbers'),rows),1):
            reason = row.get('_error')
            if owned and not reason and not row['source_id'].strip():
                reason = 'missing_identity'
            if reason in ('missing_identity','missing_creation_time'):
                permission = PERMISSIONS.get(core.norm(row.get('permission','allowed')))
                if permission in ('allowed','unknown') and '_stop' not in row:
                    self.skipped.append(dict(row=n,sheet_row=n+sheet['header_row'],reason=reason))
                    continue
            if row.pop('_blank_contacts',False):
                self.blank_contacts.add(n)
            self.people[n] = row.pop('_people',[])
            self.supplied_roles[n] = row.pop('_roles',set())
            if '_previous' in row:
                self.previous[n] = row.pop('_previous')
            self.signals[n] = row.pop('_signals',[])
            if '_stop' in row:
                self.stops[n] = row.pop('_stop')
            if '_legacy' in row:
                self.legacy[n] = row.pop('_legacy')
            if '_minute' in row:
                self.times[n] = row.pop('_minute')
            self.numbers.append(n)
            complete.append(row)
            if original is not None:
                original[len(complete)] = original[i]
        if original is not None:
            del original[len(complete)+1:]
        if not complete:
            raise Problem('no_complete_rows',rows=self.skipped)
        try:
            self.rows,self.refusals,self.undecided = intake._collect(complete,self.mapping,self._convert,self.numbers)
        except Problem as exc:
            for error in exc.details.get('rows',[]):
                error['sheet_row'] = error['row']+sheet['header_row']
            raise

        self.raw_refusals,self.raw_unknown = self.refusals,self.undecided
        sheet['redaction_notice'] = 'Check original rows manually. Contact detection can miss details.'
        sheet['redacted_rows'] = []
        sheet['missing_text_rows'] = [n for n,(state,r) in zip(self.numbers,self.rows)
                                      if state=='missing_text' or (state=='allowed' and 'text' in r and not r['text'])]
        for n,(_,row) in zip(self.numbers,self.rows):
            changed = row.pop('_masked',False)
            for field in ('text','context','region','language','campaign','creative','remark','tag'):
                if row.get(field):
                    value = redact(row[field])
                    if value!=row[field]:
                        row[field] = value
                        changed = True
            if changed:
                sheet['redacted_rows'].append(n)
            extra = {}
            for field in ('_seal','campaign','creative'):
                value = row.pop(field,'')
                if value:
                    extra[field] = value
            if alias(self.mapping.get('context',''))=='campaign' and row.get('context'):
                extra.setdefault('campaign',row['context'])
            for field in ('remark','tag'):
                value = row.pop(field,'')
                if value:
                    extra[field] = value
            self.extras[n] = extra
            publication(row,n,sheet)

        if sheet['omitted_times']:
            sheet['omitted_time_notice'] = 'Incomplete or invalid timestamps omitted. Use a full date and time.'
        if sheet['missing_timezone']:
            sheet['time_notice'] = 'Local times omitted. Preview with the correct --utc-offset, e.g. +09:00.'

    def _convert(self,row):
        if '_error' in row:
            raise Problem(row['_error'],field='identity',expected='Check identity and creation time. Export identifiers as text.')
        with core.validating('permission','allowed, declined, withdrawn or unknown'):
            state = PERMISSIONS.get(core.norm(row.get('permission','allowed')))
            require(state,'invalid_permission')
            # Only permitted records can be skipped for lack of a message.
            # A refusal or withdrawal still has to establish the hold.
            if not row.get('text','').strip():
                row['text'] = ''
            row['permission'] = 'missing_text' if not self.owned and state=='allowed' and not row['text'] else state
        if row['permission']=='missing_text' and not row['source_id'].strip():
            return dict(source_id='',permission='missing_text')
        with core.validating('source_id','Original ID matching [A-Za-z0-9][A-Za-z0-9_.-]{0,63}, never a phone number.'):
            row['source_id'] = reference(row['source_id'])
        return row


MARK = '[contact removed]'
ONLINE = re.compile(
    r'(?:https?://|www\.)[^\s<>，。！？；]+|[a-z0-9_.+%-]{1,80}@[a-z0-9.-]{1,254}\.[a-z]{2,24}|'
    r'(?<![a-z0-9@])(?:[a-z0-9-]+\.)+(?:com|net|org|cn|kr|io|invalid)\b(?:/[^\s<>，。！？；]*)?',re.I)
BUSINESS = re.compile(
    r'(?:(?<![a-z])(?:po|order|budget)\b|订单号?|单号|预算|주문번호|예산)'
    r'\s*(?:no\.?|number|编号)?\s*[:#]?\s*[a-z]{0,4}-?[0-9]{10,24}(?!\d)')
NUMBER = re.compile(r'(?:(?:手机号|联系电话|연락처|电话|手机)\s*[:=]?\s*)?'
                    r'(?:\+?\d(?:[ .()-]{0,3}\d){9,}|'+core.SEOUL.pattern+')')


def redact(text):
    # Keep offsets into the original. Width folding must not rewrite unrelated text.
    def fold(c):
        value = unicodedata.normalize('NFKC',c)
        return value if len(value)==1 else c
    folded = ''.join(map(fold,text))
    folded = re.sub('[A-Z]',lambda m:m[0].lower(),folded)
    folded = re.sub(r'\s',' ',folded)
    spans = []
    def mask(m):
        return '/'*len(m[0])
    def remove(m):
        spans.append(m.span())
        return mask(m)
    for pattern in (ONLINE,core.CHAT):
        folded = pattern.sub(remove,folded)
    def business(m):
        digits = re.search(r'\d+$',m[0])[0]
        if core.MOBILE.fullmatch(digits):
            return m[0]
        return mask(m)
    folded = BUSINESS.sub(business,core.mask_business(folded))
    folded = re.sub(r'(?<![a-z0-9_-])(?:\+82[ -]?10|010)[ -]?\d{4}[ -]?\d{4}(?!\d)|'
                    +core.SEOUL.pattern,remove,folded)
    folded = re.sub(r'(?<!\d)\d{1,2}:\d{2}(?::\d{2})?(?!\d)',mask,folded)
    folded = core.PRODUCT.sub(mask,folded)
    folded = core.DATE.sub(lambda m:mask(m) if core._calendar_date(m)==' / ' else m[0],folded)
    def quantity(m):
        before = folded[max(0,m.start()-40):m.start()]
        if re.search(r'\d *- *$',before) or core.PHONE.search(before+re.match('[0-9]+',m[0])[0]):
            return m[0]
        return mask(m)
    folded = core.QUANTITY.sub(quantity,folded)
    spans.extend(m.span() for m in NUMBER.finditer(folded))
    parts = []
    end = 0
    for start,stop in sorted(spans):
        parts.extend([text[end:start],MARK])
        end = stop
    result = ''.join(parts)+text[end:]
    return re.sub(r'(?:手机号|联系电话|연락처|微信号)\s*[:：=]\s*'+re.escape(MARK),MARK,result) if spans else text


def adopt(db,task,source,expected=None):
    """An old intake row has no per-row kind. Never convert a mixed form source."""
    import ledger
    import rescore
    intake.source_name(source)
    require(not db.in_transaction and db.via!='mcp','local_operator_required')
    with db:
        db.execute('BEGIN' if expected is None else 'BEGIN IMMEDIATE')
        cfg = core.config(db,task)
        require(core.check_intake_links(db,task)[0],'ad_source')
        logs = db.execute('SELECT summary FROM intake_log WHERE task=? AND source=?',(task,source)).fetchall()
        require(logs and all(core.decode(r[0]).get('kind') in ('leads','calls_guard') for r in logs),'ad_source')
        scope,params = ledger.visible(db,task)
        updates = []
        for ident,raw in db.execute("""SELECT id,evidence FROM leads WHERE task=? AND origin=?
                                      AND status='unmatched'"""+scope+' ORDER BY id',
                                    [task,'intake:'+source]+params):
            record = core.decode(raw)
            if record.get('own_ad'):
                continue
            record['own_ad'] = True
            score,why = core.score(record,cfg)
            updates.append((core.dumps(record),score,core.dumps(why),core.initial_status(why),ident))
        plan = core.digest(['adopt',db.store_id,task,source,rescore._revision(db,task),updates])
        report = dict(source=source,total=len(updates),to_pending=sum(u[3]=='pending' for u in updates),
                      sample_ids=[u[-1] for u in updates[:20]],plan_id=plan,applied=False)
        if expected is not None:
            require(expected==plan and updates,'stale_plan')
            db.executemany('UPDATE leads SET evidence=?,score=?,reasons=?,status=? WHERE id=?',updates)
            ledger.log(db,task,'adopt_ads',amount=len(updates),receipt=plan)
            report['applied'] = True
        return report
