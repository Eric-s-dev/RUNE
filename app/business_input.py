"""Bounded projection of approved, non-personal company data."""
import csv
import io
import re
import unicodedata

import assessment
import core
import follow
import leads
import outcomes
import sheets
from core import require


ALIASES = {
    'name': 'name company company_name enterprise enterprise_name business_name organization '
            'organization_name corporate_name 企业 企业名 企业名称 公司 公司名 公司名称 单位名称 '
            '机构名称 公司全称 企业全称 기업명 회사명 상호 상호명 법인명 업체명',
    'credit_code': 'credit_code uscc unified_social_credit_code social_credit_code '
                   '统一社会信用代码 统一信用代码 社会信用代码 통합사회신용코드 사회신용코드',
    'region': 'region area province city country 地区 区域 省份 城市 所属地区 注册地区 지역 소재지 시도 도시 국가',
    'industry': 'industry sector category 行业 所属行业 行业分类 업종 산업 업태',
    'scope': 'scope business_scope business_description 经营范围 业务范围 经营内容 사업범위 사업내용 사업목적',
    'status': 'status operating_status registration_status 经营状态 登记状态 企业状态 注册状态 '
              '영업상태 사업상태 법인상태 운영상태',
    'founded': 'founded founded_date established establishment_date incorporation_date '
               '成立日期 成立时间 注册日期 설립일 설립일자 설립일시 설립연월일',
    'website': 'website official_website homepage 官网 官方网站 公司网站 企业网站 공식홈페이지 홈페이지 웹사이트',
    'source_id': 'source_id source_row_id row_id record_id 来源行编号 来源编号 记录编号 원본행번호 출처번호 레코드id',
}
HEADERS = {leads.alias(word): field for field,words in ALIASES.items() for word in words.split()}
LIMITS = {'name':200,'region':200,'industry':200,'scope':1024,'status':80,'source_id':200}
ALPHABET = '0123456789ABCDEFGHJKLMNPQRTUWXY'
WEIGHTS = (1,3,9,27,19,26,16,17,20,29,25,13,8,24,10,30,28)


def credit_code(raw):
    code = unicodedata.normalize('NFKC',core.clean(raw,40)).strip().upper()
    require(len(code)==18 and all(c in ALPHABET for c in code),'invalid_credit_code')
    weighted = sum(ALPHABET.index(c)*w for c,w in zip(code,WEIGHTS))
    require(code[-1]==ALPHABET[-weighted%31],'invalid_credit_code')
    return code


def text(raw, limit):
    assessment.validate_reason(raw,limit)
    core.check_numbers(raw)
    return raw


def lookup(raw):
    """Only a complete, checksum-valid credit code bypasses the text guard."""
    if not raw:
        return '', ''
    try:
        return credit_code(raw), ''
    except core.Problem:
        return '', core.norm(text(raw,200))


def _value(field,value,numeric):
    core.safe_prefix(value)
    if field=='credit_code':
        require(not numeric,'invalid_credit_code')
        return credit_code(value)
    if field=='founded':
        value = outcomes._date(value)
        follow.validate_date(value)
        return value
    if field=='website':
        if core.norm(value) in ('none','no','无','没有','없음','아니요'):
            return 'none'
        link = core.provenance_url(value)
        core.check_numbers(link.hostname)
        if link.path.strip('/'):
            text(core.checked_path(link.path).strip('/'), 1024)
        return value
    require(not numeric,'unsafe_cell')
    return text(value,LIMITS[field])


def _columns(header):
    require(0<len(header)<=128 and all(n.strip() and n.isprintable() and len(n)<=100
                                      for n in header),'invalid_sheet_header')
    aliases = [leads.alias(name) for name in header]
    marker = any(k.startswith('rune') for k in aliases)
    ad_keys = leads.KEYS['campaign'] | leads.KEYS['creative'] | leads.FLAGS
    ad_message = (set(aliases) & leads.KEYS['text'] and
                  set(aliases) & (leads.KEYS['source_id'] | set(leads.IDENTITY)))
    require(not marker and not set(aliases) & ad_keys and not ad_message,'wrong_company_sheet')
    indices, ignored = {}, []
    used = set()
    for index,(name,key) in enumerate(zip(header,aliases),1):
        require(key and key not in used,'ambiguous_company_header')
        used.add(key)
        field = HEADERS.get(key)
        if field:
            require(field not in indices,'ambiguous_company_header')
            indices[field] = index
        else:
            require(not leads.REVERSE_PERMISSION.search(key) and not leads.permission_candidate(name),
                    'wrong_company_sheet')
            ignored.append(dict(column=index,reason='private_column' if leads.private(name) else 'unsupported_column'))
    require('name' in indices,'company_name_required')
    return indices,ignored


def parse(raw, fmt):
    require(isinstance(raw,bytes) and 0<len(raw)<=sheets.LIMIT,'size_limit')
    require(fmt in ('csv','tsv','xlsx'),'invalid_company_format')
    unsafe = set()
    if fmt=='xlsx':
        try:
            content,_,unsafe = sheets.read(raw,values_only=True)
        except core.Problem as error:
            # Worksheet titles are file-supplied and may contain private data.
            raise core.Problem(str(error)) from None
    else:
        content,_ = leads.decode(raw,header_keys=HEADERS)
    reader = csv.reader(io.StringIO(content,newline=''),delimiter='\t' if fmt=='tsv' else ',',strict=True)
    try:
        header = next(reader,[])
        indices,ignored = _columns(header)
        rows = []
        while True:
            line = len(rows)+2 if fmt=='xlsx' else reader.line_num+1
            row = next(reader,None)
            if row is None:
                break
            require(len(rows)<leads.MAX_ROWS,'company_row_limit')
            if not any(cell.strip() for cell in row):
                rows.append(dict(row=line,reason='blank_row'))
                continue
            require(len(row)==len(header),'invalid_csv')
            fields = {}
            try:
                for field,column in indices.items():
                    cell = row[column-1].strip()
                    if cell:
                        fields[field] = _value(field,cell,(line,column) in unsafe)
                field = 'name'
                require(field in fields,'company_name_required')
            except core.Problem as error:
                rows.append(dict(row=line,reason=str(error),field=field))
            else:
                rows.append(dict(row=line,fields=fields))
    except csv.Error:
        raise core.Problem('invalid_csv') from None
    require(rows,'empty_company_sheet')
    return rows,ignored
