"""Local, evidence-first review. All input, including feed entries, is data."""
import csv
import hashlib
import io
import json
import re
import secrets
import sqlite3
import unicodedata
from contextlib import contextmanager
from datetime import date, datetime, timezone
from functools import wraps
from pathlib import Path
from urllib.parse import urlsplit, unquote

import ledger
import signals


class Problem(ValueError):
    def __init__(self, code, **details):
        super().__init__(code)
        self.details = details


@contextmanager
def validating(name, expected):
    try:
        yield
    except Problem as exc:
        exc.details.setdefault('field',name)
        exc.details.setdefault('expected',expected)
        raise


TIME_FORMAT = 'ISO 8601 with seconds and UTC offset, e.g. 2026-01-01T00:00:00Z'
URL_FORMAT = 'HTTPS without query, fragment or @ account. Use source_id instead or preview eligible queries with --strip-query.'
HINTS = {
    'unsafe_windows_path': 'Choose a regular local filename without device names, trailing dots or spaces.',
    'redirected_directory': 'Windows redirected the folder. Use Python from python.org and a direct local path.',
    'cloud_state': 'Keep private data outside cloud sync folders. Use local unsynced storage.',
    'local_drive_required': 'Use a local drive with persistent ACLs.',
    'persistent_acl_required': 'Use NTFS with persistent access controls. FAT and exFAT cannot protect private data.',
    'local_app_data_required': 'Pass the existing absolute LOCALAPPDATA directory to the host.',
    'webkit_unavailable': 'The WebKit demonstration requires macOS.',
    'storage_busy': 'Close other programs using this file and try again.',
    'sheet_busy': '先在 Excel 里关掉这张表。Close this sheet in Excel first. Excel에서 이 파일을 먼저 닫으세요.',
    'invalid_group': 'With --apply use --set-group NUMBER STATUS. Choose waiting, contacted, interested, won or invalid_lead.',
    'missing_marker': '这张表缺少有效的 RUNE 标识列，请重新生成电话表。Regenerate the call sheet with its RUNE marker.',
    'calls_xlsx': '请另存为 XLSX 再导回。Save the call sheet as XLSX.',
    'mixed_copies': 'Keep only one RUNE call sheet in each workbook.',
    'return_sheet': 'Use return-calls with the original source and a new RUNE call sheet.',
    'invalid_date': 'Use a local date in YYYY-MM-DD format.',
    'invalid_csv': 'Check CSV/TSV quotes, delimiters and column counts. Line identifies the start of the record.',
    'reverse_permission': 'Yes means refusal in these columns. Exclude opted-out rows first, then remove the columns and export again. No or blank does not grant permission.',
    'unnamed_column': 'Name the indicated nonempty column or remove it before previewing again.',
    'choose_headers': 'Supply --mapping with a JSON object mapping each unresolved field to one listed header.',
    'invalid_sheet_mapping': 'Map each field to one distinct header from this file.',
    'invalid_sheet_header': 'Use 1 to 128 nonblank printable headers up to 100 characters each.',
    'duplicate_headers': 'Rename identical headers and preview again.',
    'private_column': 'Remove contact and identity fields from your mapping.',
    'permission_column': 'Use --mapping to choose the permission header and --not-permission HEADER only for unrelated candidates.',
    'invalid_offset': 'Use a UTC offset such as --utc-offset=+09:00 or omit it to skip local times.',
    'confirm_batch_required': 'Verify permission for every row before adding --confirm-batch to --apply.',
    'row_permission': 'Remove --confirm-batch. The permission column controls each row.',
    'split_sheet': 'Split into batches of at most 500 data rows. Repeat CSV/TSV headers or use separate JSON arrays. Process refusals first.',
    'save_csv_utf8': 'Save as CSV UTF-8 with BOM and upload again.',
    'ad_source': 'Choose a source used exclusively for lead sheets. Mixed legacy forms cannot be distinguished.',
    'missing_directory': 'Choose an existing output directory.',
    'export_exists': 'Choose a new output file. Existing files cannot be overwritten.',
    'export_extension': 'Choose an output path ending in .xlsx.',
    'xlsx_invalid': 'Invalid or damaged workbook. Export a fresh XLSX file.',
    'xlsx_limit': 'Split this workbook into smaller XLSX files with at most 128 columns.',
    'xlsx_unsafe': 'Unsafe XML or archive path. Export a clean workbook.',
    'xlsx_html': 'This is HTML. Export a real XLSX workbook.',
    'xlsx_delimited': 'This appears to be CSV or TSV. Use the correct file extension.',
    'xlsx_legacy': 'Open legacy XLS locally and save a new XLSX file.',
    'xlsx_macro': 'Macro-enabled files are unsupported. Save as plain XLSX.',
    'xlsx_encrypted': 'Remove encryption locally and export XLSX again.',
    'xlsx_empty': 'No worksheet contains data.',
    'xlsx_cache': 'Recalculate formulas locally and export values.',
    'xlsx_date': 'Invalid spreadsheet date. Export date columns as plain text.',
    'choose_sheet': 'Select one listed worksheet with --sheet NAME.',
    'ambiguous_identity': 'Legacy and current identity columns match different records. Check the indicated rows.',
    'ambiguous_minute': 'Several leads share a minute. Export the indicated rows with seconds or lead IDs.',
    'no_complete_rows': 'No complete rows. Supply a lead ID or identity and creation time.',
    'missing_ad_key': 'Restore ad.key and local.sqlite from the same snapshot.',
    'unsafe_ad_key': 'Use the original 0600 ad.key file.',
    'writable_home_required': 'Set HOME to an absolute, existing, writable home directory.',
    'unsafe_user_state': 'Choose XDG_DATA_HOME outside plugin and host plugin data directories.',
    'invalid_grants': 'Run grant revoke in the operator terminal and reconnect.',
    'workspace_only': 'Omit TASK for workspace creation or inline import.',
    'task_required': 'Supply TASK before --ephemeral or --browser-run.',
    'ephemeral_required': 'Use --discard-unmatched only with mcp TASK --ephemeral geo or logistics.',
    'unknown_business': 'Choose geo or logistics, or supply --profiles with a matching business key.',
    'unknown_task': 'Run tasks to check names or create TASK geo in the selected state.',
    'missing_database': 'Check --state or run create TASK geo to initialize this state.',
    'invalid_header': 'Use unique column names from the input schema. For import use platform, text and source_id or url.',
    'allow_export_required': 'Use --allow-export together with --allow-export-context.',
    'export_too_large': 'Page with limit and after_id (CLI --limit and --after-id), or narrow filters.',
    'export_item_too_large': 'One item exceeds the byte budget. Omit optional fields or use a local export.',
    'private_state_required': 'Use an existing directory you own, not a symlink. Run chmod 700 DIRECTORY.',
    'task_changed_reconnect': 'Task changed or removed. Reconnect to the current task.',
    'local_operator_required': 'Use --operator NAME in a local operator session.',
    'database_changed_reconnect': 'State was replaced. Reconnect to the current database.',
    'database_recovery_required': 'Restore owner write access to the private directory and database, then retry. Keep the journal intact.',
}


import portable
if portable.WINDOWS:
    HINTS.update(private_state_required='Use a private local directory with inheritable access for your account only, SYSTEM and Administrators.',
                 unsafe_user_state='Keep LOCALAPPDATA outside plugin and host data directories.',
                 unsafe_ad_key='Restore the original private ad.key file.')


def error_detail(error):
    code = str(error)
    result = dict(error=code)
    if isinstance(error, Problem):
        result.update(error.details)
    if code.endswith(':scientific_reference'):
        result['hint'] = 'This ID may have lost digits. Set the original ID column to text and export again.'
    if code.endswith(':phone_reference'):
        result['hint'] = 'This ID looks like a phone number. Use the original non-contact lead ID.'
    if code in HINTS:
        result['hint'] = HINTS[code]
    if code=='split_sheet' and result.get('limit')==5000:
        result['hint'] = 'Download shorter date ranges of at most 5000 rows each. Process refusals first.'
    if code=='choose_headers' and 'permission' in result.get('fields',()):
        result['hint'] += ' '+HINTS['permission_column']
    if result.get('no_matches'):
        result['hint'] = 'Possible encoding issue. Save as CSV UTF-8 with BOM first. '+result.get('hint','')
    return result


def require(condition, error="invalid_input"):
    if not condition:
        raise Problem(error)


def dumps(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def decode(raw):
    def pairs(items):
        require(len(dict(items)) == len(items), "duplicate_key")
        return dict(items)
    try:
        def finite(s):
            n = float(s)
            require(abs(n) < float('inf'))
            return n
        return json.loads(raw, object_pairs_hook=pairs, parse_float=finite, parse_constant=lambda _: require(False))
    except (ValueError, RecursionError):
        raise Problem("invalid_json") from None


def clean(s, size=120, empty=False):
    require(isinstance(s, str) and len(s) <= size)
    require(not re.search(r'[\x00-\x08\x0b-\x1f\x7f-\x9f\ud800-\udfff\u202a-\u202e\u2066-\u2069]', s))
    require(empty or s.strip())
    return s


def safe_prefix(value):
    first = next((ch for ch in unicodedata.normalize('NFKC',value)
                  if not ch.isspace() and unicodedata.category(ch)!='Cf'),'')
    require(first and first not in '=+-@','unsafe_cell')


def tag(s):
    require(re.fullmatch(r'[a-z][a-z0-9_-]{0,39}', clean(s)), "invalid_name")
    return s


def norm(s):
    return ' '.join(unicodedata.normalize('NFKC', s).casefold().split())


def digest(x):
    return hashlib.sha256(dumps(x).encode()).hexdigest()


MOBILE = re.compile(r'1[3-9][0-9]{9}|01[0-9]{8,9}')
BUSINESS_ID = re.compile(
    r'(?:(?<![a-z])(?:(?:order|budget|contract|project|model)\b|sku(?![a-z]))|编号|合同号?|型号|项目号|预算|프로젝트번호|계약번호|예산)'
    r'\s*(?:no\.?|number|编号|id)?\s*[:#]?\s*[a-z]{0,12}-?([0-9]{10,32})(?!\d)')
INTERVAL = re.compile(r'(?<![\d.+-])([0-9]{4,9})\s*[-~–—至]\s*([0-9]{4,9})(?![\d-])')


def mask_business(value):
    """Protect numeric spans while keeping positions in the original string."""
    def interval(m):
        if MOBILE.fullmatch(m[1]+m[2]):
            prefix = value[max(0,m.start()-24):m.start()]
            if not re.search(r'(?:预算|费用|报价|每月|budget|예산|[$¥₩])\s*[:=]?\s*$',prefix):
                return m[0]
        if len(m[1])==len(m[2])==8:
            try:
                for date in m.groups():
                    datetime(int(date[:4]),int(date[4:6]),int(date[6:]))
            except ValueError:
                return m[0]
        return '/'*len(m[0])

    def identifier(m):
        return m[0] if MOBILE.fullmatch(m[1]) else '/'*len(m[0])

    return BUSINESS_ID.sub(identifier,INTERVAL.sub(interval,value))


# Plain words need an explicit account marker. Keep common business
# phrases after a colon visible, e.g. "WeChat: marketing strategy".
CHAT = re.compile(
    r'(?:(?:(?:加我?|我的?)?(?:微信|微訊|薇信|v信|抖音号|小红书号|위챗|카톡|카카오톡|'
    r'(?<![a-z])(?:wechat|weixin|wx|vx|telegram|kakao(?:talk)?|line))|加我?微|(?:加我?|\+)\s*v)'
    r'\s*(?:(?:号(?:\s*是)?|是|id(?![a-z])|아이디[는가은]?)\s*(?:[:=-]\s*)?(?:@\s*)?|'
    r'@\s*|[:=]\s*(?:@\s*|(?!(?:marketing|service|official|account|advertising|integration|'
    r'campaign|business|strategy|support|channel)(?![a-z0-9_-])))|(?=[a-z]*[0-9_-]))'
    r'[a-z0-9_][a-z0-9_-]{4,}|'
    r'(?<![a-z])qq\s*(?:号|号码|id)?\s*[:=@-]?\s*[0-9]{5,})',re.I)


def chat_contact(text):
    return bool(CHAT.search(norm(text)))


SEOUL = re.compile(r'(?<![a-z0-9_-])02-[0-9]{3}-[0-9]{4}(?![a-z0-9_])')
PHONE = re.compile(r'\d(?:[ .()-]{0,3}\d){9}')
PRODUCT = re.compile(r'(?:(?<![a-z0-9])ht?s(?:[ -]?code)?|海关编码|税则号|商品编码|품목\s*코드|세번부호)'
                     r'\s*[:#]?\s*[0-9]{10}(?![ .()-]{0,3}\d)')


DATE = re.compile(r'(?<!\d)([0-9]{4})([-./])([0-9]{1,2})\2([0-9]{1,2})(?!\d)')
# Only exempt short range endpoints followed by a unit. Do not consume
# the last two groups of a hyphenated phone or the end of a longer number.
QUANTITY = re.compile(r'(?<![\d.-])(?:[0-9]{1,4} *[-~–] *[0-9]{1,4} +)*'
                      r'[0-9]{1,4} *[-~–] *[0-9]{1,4} *(?:kg|kgs|lb|lbs|tons?|tonnes?|cbm|pcs|公斤|千克|吨|件|톤)(?![a-z])')


def _calendar_date(match):
    try:
        datetime(int(match[1]),int(match[3]),int(match[4]))
    except ValueError:
        return match[0]
    return ' / '


def possible_number(text):
    value = PRODUCT.sub(' / ',norm(text))
    value = DATE.sub(_calendar_date,value)
    def quantity(match):
        # A range may start on the last group of a spaced phone. Never
        # erase that group or the tail of a three-part hyphenated number.
        prefix = value[max(0,match.start()-40):match.start()]
        endpoint = re.match('[0-9]+',match[0])[0]
        if re.search(r'\d *- *$',prefix) or PHONE.search(prefix+endpoint):
            return match[0]
        return ' / '
    return bool(SEOUL.search(value) or PHONE.search(QUANTITY.sub(quantity,value)))


def check_numbers(text):
    require(not possible_number(text), 'sensitive_or_markup')


def checked_path(path):
    require(not re.search(r'%(?![0-9a-fA-F]{2})|%(?:2f|5c)',path,re.I),'unsafe_url')
    try:
        decoded = unquote(path,errors='strict')
    except UnicodeError:
        raise Problem('unsafe_url') from None
    normalized = unicodedata.normalize('NFKC',decoded)
    require(not re.search(r'[\s\\?#%@]|(?:^|/)\.{1,2}(?:$|/)',normalized)
            and normalized.count('/')==path.count('/')
            and all(ch.isprintable() for ch in normalized),'unsafe_url')
    return normalized


def link(s):
    clean(s, 1024)
    require(not re.search(r'[\s\\?#]', s), "unsafe_url")
    try:
        u = urlsplit(s)
        checked_path(u.path)
        require(u.scheme == "https" and u.hostname and u.netloc == u.hostname
                and re.fullmatch(r'[a-z0-9.-]+', u.hostname), "unsafe_url")
    except ValueError:
        raise Problem("unsafe_url") from None
    return s


def provenance_url(value):
    """Provenance only. A source link is never resolved or followed."""
    u = urlsplit(link(value))
    path = checked_path(u.path)
    labels = u.hostname.split('.')
    require(value.startswith('https://') and len(u.hostname) <= 253 and len(labels) >= 2
                 and re.fullmatch(r'[a-z]{2,24}', labels[-1])
                 and all(re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?', item)
                         and not item.startswith('xn--') for item in labels)
                 and not re.search(r'[/]{2}|[<>"`%@]|(?:^|/)\.{1,2}(?:$|/)', path)
                 and not re.search(r'(?i)(?:^|/)(?:auth|log-?in|sign-?in|logout|accounts?|token|'
                                   r'session|oauth2?|private|password|reset|invite)(?:/|$)', path)
                 and not set(labels) & {'auth','accounts','login','signin','oauth','private'},
                 'unsafe_url')
    return u


def stamp():
    return datetime.now(timezone.utc).isoformat(timespec='microseconds')


def instant(s):
    require(re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(?:\.\d{1,6})?(?:Z|[+-]\d\d:\d\d)',
                         clean(s), re.ASCII), "invalid_time")
    require(s[11:13] < '24' and s[14:16] < '60' and s[17:19] < '60'
            and (s.endswith('Z') or (s[-5:-3] < '24' and s[-2:] < '60')), 'invalid_time')
    try:
        # Older Python interpreters accept only three or six fractional digits.
        padded = re.sub(r'\.(\d{1,6})', lambda m: '.' + m[1].ljust(6, '0'), s)
        return datetime.fromisoformat(padded.replace('Z', '+00:00')).astimezone(timezone.utc).isoformat()
    except (ValueError, OverflowError):
        raise Problem("invalid_time") from None


FIELDS = {"platform", "source_id", "url", "text", "context", "region", "language",
          "published", "heat", "alias", "bio", "author_ref"}
STATES = ("pending", "approved", "rejected")
REVIEW_FROM = (*STATES,'unmatched')
CATEGORIES = ('customer', 'uncertain', 'seller', 'irrelevant')
ASSESSMENT_FILTERS = ('', 'none', *CATEGORIES)
STATUS_FILTERS = ('', *REVIEW_FROM)
SORTS = {"priority":"score DESC,id DESC", "arrival":"id ASC", "score":"score DESC,id DESC", "time":"published_utc DESC,id DESC",
         "oldest":"published_utc IS NULL,published_utc,id"}
BOUNDS = dict(id=(1, 2**63-1), after_id=(0, 2**63-1), minimum=(0, 100),
              limit=(1, 100), offset=(0, 2**31-1))


def in_range(name, value):
    low, high = BOUNDS[name]
    return type(value) is int and low <= value <= high


INTAKE_PREFIX = 'rune_form_'
SUPPORT_PREFIX = 'rune_case_'
IG_INTERACTION = INTAKE_PREFIX + 'instagram_interaction'


PROFILE_FIELDS = frozenset(('alias','bio','author_ref'))
VISIBLE_FIELDS = frozenset(('own_ad','no_message','staff_note','campaign','context_truncated','platform','source_id','url','text','context','region','language','published','heat'))


def review_evidence(record):
    """Project the same evidence for a local detail, MCP and the export checksum."""
    visible = {key:value for key,value in record.items() if key in VISIBLE_FIELDS}
    if record.get('creative'):
        visible['context'] = '\n'.join(filter(None,[record.get('context'),record['creative']]))
    return visible


def input_lines(obj):
    """Browsers submit CRLF in textareas. Canonicalize paired newlines only."""
    result = dict(obj)
    for name in ('text','context','bio'):
        if isinstance(result.get(name), str):
            result[name] = result[name].replace('\r\n','\n')
            require('\r' not in result[name])
    return result


def column_name(key):
    # Permit ordinary CRM column labels but never render a path or a control string.
    return key if isinstance(key,str) and re.fullmatch(r'[\w -]{1,64}',key) else 'columns'


def row_problem(n, exc, field='row', expected='object matching the input schema'):
    return dict(row=n,reason=str(exc),field=exc.details.get('field',field),
                expected=exc.details.get('expected',expected))


def reject_rows(errors):
    if errors:
        errors.sort(key=lambda error:error['row'])
        first = errors[0]
        raise Problem(f"row_{first['row']}:{first['reason']}",rows=errors)


def record(obj, *, warn_only=False, allow_empty=False):
    require(isinstance(obj,dict),'unknown_field')
    for key in obj:
        if key not in FIELDS:
            raise Problem('unknown_field',field=column_name(key),expected=', '.join(sorted(FIELDS)))
    r = {}
    for key,value in obj.items():
        if value is None or value=='' or key=='heat':
            continue
        size = 4000 if key=='text' else 1024 if key in ('context','url') else 200
        with validating(key,f'nonblank text, at most {size} characters without controls'):
            value = clean(input_lines({key:value})[key],size)
            if not warn_only and key in ('text','context'):
                with validating(key,'remove phone numbers and unlabelled runs of 10+ digits'):
                    check_numbers(value)
            if key=='source_id':
                first = next((c for c in norm(value) if not c.isspace() and unicodedata.category(c)!='Cf'),'')
                require(first and first not in '=+-@','unsafe_cell')
            r[key] = value
    with validating('platform','letter followed by up to 39 ASCII letters, digits, _ or -'):
        r['platform'] = tag(clean(r.get('platform')).lower())
    with validating('text','nonblank text up to 4000 characters'):
        if allow_empty and 'text' not in r:
            r['text'] = ''
        else:
            clean(r.get('text'), 4000)
    with validating('source_id','source_id or clean HTTPS url'):
        require(r.get("url") or r.get("source_id"), "missing_source")
    if "author_ref" in r:
        with validating('author_ref','[a-z][a-z0-9_-]{0,39}'):
            tag(r["author_ref"])
    if "url" in r:
        with validating('url',URL_FORMAT):
            link(r["url"])
    if "published" in r:
        with validating('published',TIME_FORMAT):
            instant(r["published"])
    heat = obj.get('heat')
    if heat not in (None,''):
        with validating('heat','integer 0..999999999'):
            require(type(heat) in (int,str) and re.fullmatch('[0-9]{1,9}', str(heat)), 'invalid_heat')
            r['heat'] = int(heat)
    return r


MAX_INPUT_ROWS = 500


def check_row_count(n):
    if n>MAX_INPUT_ROWS:
        raise Problem('split_sheet',received=n,limit=MAX_INPUT_ROWS)


def check_batch(rows):
    require(isinstance(rows,list) and rows,'expected_1_to_500')
    check_row_count(len(rows))


def csv_records(stream, fmt='csv'):
    reader = csv.reader(stream, delimiter='\t' if fmt=='tsv' else ',', strict=True)
    while True:
        line = reader.line_num + 1
        try:
            row = next(reader, None)
        except csv.Error:
            raise Problem('invalid_csv',line=line) from None
        if row is None:
            return
        yield row


def parse(raw, fmt, *, ignore_extra_columns=False):
    if fmt == 'csv':
        reader = csv_records(io.StringIO(raw, newline=''))
        keys = next(reader,[])
        require(len(set(keys)) == len(keys) and (ignore_extra_columns or set(keys) <= FIELDS), "invalid_header")
        rows = []
        for row in reader:
            if not row:
                continue
            if len(rows)==MAX_INPUT_ROWS:
                check_row_count(len(rows)+1+sum(1 for rest in reader if rest))
            # Preserve malformed rows in the plan hash even when skipping them.
            rows.append(dict(zip(keys,row)) if len(row)==len(keys) else row)
    else:
        rows = decode(raw)
        if isinstance(rows, dict):
            rows = [rows]
    check_batch(rows)
    return rows


# Explicit missing-value markers, never a guess based on language or an IP address.
UNKNOWN_REGIONS = frozenset(('', '--', 'unknown', 'n/a', 'ip未知', '未知', '未提供', '미상', '알 수 없음'))


def task_config(profiles, business, regions=(), triggers=(), block=(), alias_block=(),
                *, include_unknown_region=False, discard_unmatched=False, allow_empty_intent=False, default_counts=None):
    tag(business)
    require(isinstance(profiles, dict) and business in profiles, "unknown_business")
    p = profiles[business]
    credits = dict(default_counts or {})
    if isinstance(p,dict) and p.get('use_common') is True:
        common = profiles.get('_common')
        require(isinstance(common,dict),'invalid_profile')
        p = dict(p)
        del p['use_common']
        for key, words in common.items():
            extra = p.get(key,[])
            require(isinstance(words,list) and isinstance(extra,list),'invalid_terms')
            require(len(words)<=100,'invalid_terms')
            credits[key] = len(words)
            p[key] = words + extra
    required = {"topics", "intent", "exclude"}
    require(isinstance(p, dict) and required <= p.keys() <= required | {"patterns", "intent_ignore", "inquiry", "offer", "qualified", "promotion", "buyer", "promotion_prefix"},
            "invalid_profile")
    cfg = dict(p, regions=list(regions), triggers=list(triggers), block=list(block),
               alias_block=list(alias_block))
    for key, words in cfg.items():
        require(isinstance(words, list) and len(words) <= 100 + credits.get(key,0), "invalid_terms")
        cfg[key] = sorted(set(norm(clean(w, 64)) for w in words))
    require(set(cfg.get('patterns',())) <= {'speaker-v1','speaker-v2','discovery-v1','transport-v1','transport-v2'},'invalid_profile')
    require(cfg['topics'] and (cfg['intent'] or allow_empty_intent), "empty_profile")
    require(type(include_unknown_region) is bool)
    if include_unknown_region:
        require(cfg['regions'],'region_filter_required')
        cfg['include_unknown_region'] = True
    require(type(discard_unmatched) is bool)
    if not discard_unmatched:
        cfg['keep_unmatched'] = True
    return dict(cfg, business=business)


def _term_starts(term, text):
    """Literal matches, including overlaps. Check boundaries in the original text."""
    if term not in text:
        return
    pattern = re.escape(term)
    if term.isascii() and term[0].isalnum() and term[-1].isalnum():
        pattern = r'(?<![a-z0-9])' + pattern + r'(?![a-z0-9])'
    for match in re.finditer(r'(?=' + pattern + ')', text):
        yield match.start()


def _intent_limits(text, phrases):
    """At each offset, keep the furthest end of any single exception starting by it."""
    found, limits = [], []
    for phrase in phrases:
        for start in _term_starts(phrase, text):
            if not limits:
                limits = [0] * len(text)
            if not found or found[-1] != phrase:
                found.append(phrase)
            limits[start] = max(limits[start], start + len(phrase))
    for index in range(1, len(limits)):
        limits[index] = max(limits[index], limits[index-1])
    return found, limits


def _provider_phrases(body, topics, prefixes):
    """One example per prefix, immediately followed by a matched body topic."""
    if not topics or not prefixes:
        return
    # Both halves keep their own literal boundary checks. If topics overlap
    # at the same start, show the longer phrase in the evidence.
    ends = {}
    for topic in topics:
        for start in _term_starts(topic,body):
            ends[start] = max(ends.get(start,0),start+len(topic))
    for prefix in prefixes:
        for start in _term_starts(prefix,body):
            pos = start+len(prefix)
            if body.startswith(' ',pos):
                pos += 1
            if pos in ends:
                yield body[start:ends[pos]]
                break


def _qualified_topic(word, text):
    # Ambiguous nouns need a route, shipping cue or AI discovery request.
    if word in ('柜','专线','快递','高柜','海派','整柜'):
        if re.search('衣柜|橱柜|鞋柜|书柜|柜子|柜门|储物柜|快递柜|快递员|取快递|快递到(?:了|家|哪|楼下|站|店|门口)|客服|电话|热线|宽带|旅游|公交|机场专线',text):
            return False
        if word=='整柜':
            return True
        return bool(re.search(r'[一-鿿]{2,8}(?:到|发往|寄到|发到|至|→)[一-鿿]{2,8}|'
                              r'运费|发货|出货|海派到|包税|包清|公斤|每方|每吨|寄往|寄到国外|快递到[一-鿿]{2}|'
                              r'(?:美国|美西|美东|欧洲|英国|德国|法国|日本|韩国|澳洲|加拿大|俄罗斯|东南亚|越南|泰国|马来西亚|新加坡|中东|中美|中欧|中韩|中日|中俄)专线',text))
    return bool(re.search('品牌|公司|推荐|引用|提及|提到|搜不到|搜不出|搜索|收录|排名|上榜|不出现|显示|优化|推广|曝光|问答|答案|回答|大模型|能见度|可见度|咨询|案例|方案|见效|合作|ai|geo',text))


def score(r, cfg, *, retained=False, known_context=()):
    body, alias = norm(r['text'] or r.get('staff_note','')), norm(r.get('alias', ''))
    context = norm(r.get('context', ''))

    def hits(key, text, limits=()):
        def present(term):
            return any(not limits or start + len(term) > limits[start]
                       for start in _term_starts(term, text))
        terms = [w for w in cfg[key] if present(w)]
        if key == 'topics' and text:
            patterns = cfg.get('patterns',())
            terms.extend(w for w in cfg.get('qualified',()) if present(w) and
                         ('discovery-v1' in patterns or _qualified_topic(w,text)))
            if 'discovery-v1' in patterns:
                return signals.discovery(text,terms)
            if 'transport-v2' in patterns:
                return signals.shipment(text,terms)
            if 'transport-v1' in patterns:
                return signals.transport(text,terms)
        return terms

    owned = r.get('own_ad')
    region = norm(r.get('region',''))
    if not owned and cfg['regions'] and region not in cfg['regions']:
        if region not in UNKNOWN_REGIONS:
            return 'region'
        if not cfg.get('include_unknown_region'):
            return 'region_unknown'
    # For tickets, context comes only from earlier permitted customer turns.
    customer_context = r.get('platform','').startswith(SUPPORT_PREFIX)
    if not owned and (hits("block", body) or hits("block", alias) or hits("alias_block", alias)
            or (customer_context and hits("block", context))):
        return "blocked"
    ignored, limits = _intent_limits(body, cfg.get('intent_ignore', ()))
    why = {"topics": hits("topics", body), "context": hits("topics", context),
           "intent": hits("intent", body, limits), "triggers": hits("triggers", body),
           "exclude": hits("exclude", body)}
    if cfg.get('inquiry'):
        why['intent'] += [w for w in hits('inquiry',body,limits) if w not in why['intent']]
    if known_context:
        why['context'] = sorted(set(why['context']) | set(known_context).intersection(cfg['topics'] + cfg.get('qualified',[]) + cfg.get('patterns',[])))
    if ignored:
        why['intent_ignore'] = ignored
    if owned:
        retained = True
        why['exclude'] += [w for w in hits('block',body) if w not in why['exclude']]
    if not owned and cfg['triggers'] and not why['triggers']:
        return "trigger"
    points = {"topics": 50 if why['topics'] else 0,
              "context": 30 if why['context'] and not why['topics'] else 0,
              "intent": 50 if why['intent'] else 0}
    if owned:
        points.update(topics=0, context=0, own_ad=50)
        why['own_ad'] = ['own_ad']
    context_exclude = hits("exclude", context) if customer_context else []
    if (why["exclude"] or context_exclude) and not retained:
        return "excluded"
    if context_exclude:
        why['context_exclude'] = context_exclude
    if not retained and not points["topics"] and not points["context"] and not cfg.get("keep_unmatched"):
        return "off_topic"
    # Only opt-in profiles have these signals. A request earns the intent
    # allowance once, even if both phrase sets match. Keep the actual debit
    # after applying the floor so each stored total is exactly reproducible.
    buyer = hits('buyer', body, limits) if cfg.get('buyer') else []
    promotion = hits('promotion', body) if cfg.get('promotion') else []
    if cfg.get('offer'):
        promotion += [w for w in hits('offer',body) if w not in promotion]
    for phrase in _provider_phrases(body, why['topics'], cfg.get('promotion_prefix')):
        if phrase not in promotion:
            promotion.append(phrase)
    patterns = cfg.get('patterns',())
    modern = 'speaker-v2' in patterns
    if body and (modern or ('speaker-v1' in patterns and (promotion or owned))):
        request = signals.direction(body) if modern else signals.request(body)
        if request=='neutral':
            # A question about the reader's needs is not a buying signal.
            promotion, buyer, why['intent'], points['intent'] = [], [], [], 0
        elif request=='pitch':
            promotion = promotion or ['speaker-v2']
            buyer = []
            if not any(w in cfg['intent'] for w in why['intent']):
                why['intent'], points['intent'] = [], 0
        elif request and (promotion or owned):
            promotion = []
            if request!='reported speech' and not buyer and not why['intent'] and not ignored:
                buyer = [request]
        elif owned and promotion and not signals.soliciting(body,promotion,cfg):
            promotion = []
    if buyer and (promotion or not why["intent"]):
        why['buyer'] = buyer
        points['buyer'] = 0 if why['intent'] else 50
    if promotion:
        why['promotion'] = promotion
        # An on-topic inquiry must rank at least as high as a bare topic,
        # including when the only topic evidence comes from context.
        on_topic = owned or why['topics'] or why['context']
        floor = 50 if on_topic and (why['intent'] or buyer) else 0
        points['promotion'] = -min(sum(points.values()) - floor, 15 if buyer else 50)

    return sum(points.values()), dict(why, points=points)


def initial_status(why):
    if why.get('own_ad'):
        return 'unmatched' if why['exclude'] else 'pending'
    return 'pending' if why['topics'] or why['context'] else 'unmatched'


def preview_add(row,scored,report):
    points,why = scored
    row.update(outcome='would_add',score=points,points=why['points'])
    if why.get('own_ad') and why['exclude']:
        row.update(exclude=why['exclude'])
    if initial_status(why)=='unmatched':
        row['status'] = 'unmatched'
        report['unmatched'] = report.get('unmatched',0)+1


def database(path):
    memory = str(path) == ':memory:'
    import portable
    db = portable.database(path, 'memory' if memory else 'rwc', timeout=3, factory=ledger.Connection)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.executescript("""
    CREATE TABLE IF NOT EXISTS tasks(
      name TEXT PRIMARY KEY, config TEXT NOT NULL, created TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS leads(
      id INTEGER PRIMARY KEY, task TEXT REFERENCES tasks(name), fingerprint TEXT,
      origin TEXT, basis TEXT, observed TEXT, published_utc TEXT,
      evidence TEXT, score INTEGER, reasons TEXT, status TEXT DEFAULT 'pending',
      UNIQUE(task,fingerprint));
    CREATE INDEX IF NOT EXISTS queue ON leads(task,score DESC,id DESC);
    CREATE TABLE IF NOT EXISTS history(
      lead INTEGER REFERENCES leads(id), previous TEXT, current TEXT, at TEXT, note TEXT);
    CREATE INDEX IF NOT EXISTS history_by_lead ON history(lead);
    CREATE TABLE IF NOT EXISTS selections(
      id INTEGER PRIMARY KEY, task TEXT NOT NULL REFERENCES tasks(name),
      received TEXT NOT NULL, input_hash TEXT NOT NULL, basis_hash TEXT NOT NULL,
      outcome TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS browser_runs(
      run TEXT PRIMARY KEY, task TEXT NOT NULL REFERENCES tasks(name),
      host TEXT NOT NULL, policy TEXT NOT NULL, started INTEGER NOT NULL,
      expires INTEGER NOT NULL, state TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '',
      position INTEGER NOT NULL DEFAULT 0, ticket_hash TEXT, deadline INTEGER);
    CREATE UNIQUE INDEX IF NOT EXISTS one_active_read ON browser_runs(host)
      WHERE state IN ('ready','reserved','reading');
    CREATE TABLE IF NOT EXISTS browser_events(
      id INTEGER PRIMARY KEY, run TEXT NOT NULL REFERENCES browser_runs(run),
      at_ms INTEGER NOT NULL, event TEXT NOT NULL, slot INTEGER NOT NULL,
      summary TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS timeline ON browser_events(run,id);
    CREATE TABLE IF NOT EXISTS browser_rate(
      host TEXT PRIMARY KEY, next_ms INTEGER NOT NULL, last_ms INTEGER NOT NULL);
    """)
    return db


@contextmanager
def read_snapshot(db):
    """Keep one reply on one SQLite snapshot. The caller owns any outer transaction."""
    if db.in_transaction:
        yield
        return
    db.execute('BEGIN')
    try:
        yield
    finally:
        # Never hold a snapshot across requests, even when a read fails.
        db.rollback()


def consistent_read(query):
    @wraps(query)
    def execute(db,*args,**kwargs):
        with read_snapshot(db):
            return query(db,*args,**kwargs)
    return execute


def intake_schema(db):
    """The original store is valid without either optional intake schema."""
    tables = {row[0] for row in db.execute(
        "SELECT name FROM sqlite_master WHERE type='table' AND name IN "
        "('intake_keys','intake_holds','intake_log','support_cases')")}
    cases = 'support_cases' in tables
    require(not tables or len(tables)==3+int(cases), 'incomplete_intake_schema')
    if tables and not cases:
        require(not db.execute("SELECT 1 FROM intake_log WHERE source GLOB 'support:*' LIMIT 1").fetchone(),
                'incomplete_intake_schema')
    return bool(tables),cases


def check_intake_links(db,task,ids=None):
    """Verify a task before intake or only the rows being served or reviewed.

    A valid foreign key alone cannot prove which source a withdrawal covers.
    Bind each reference to its evidence and check the current revision, the
    hold and the system transition. Never guess how to repair damaged links.
    """
    initialized,cases = intake_schema(db)
    if not initialized:
        require(not db.execute("SELECT 1 FROM leads WHERE task=? AND origin GLOB 'intake:*' LIMIT 1",
                               (task,)).fetchone(),'incomplete_intake_schema')
        return initialized,cases
    if ids is None:
        missing = db.execute("""SELECT 1 FROM intake_keys k LEFT JOIN leads l
                              ON l.id=k.lead AND l.task=k.task
                              WHERE k.task=? AND l.id IS NULL LIMIT 1""",(task,)).fetchone()
        require(not missing,'source_conflict')
        if cases:
            broken = db.execute("""SELECT 1 FROM support_cases c LEFT JOIN intake_keys k
                                 ON k.task=c.task AND k.ref=c.ref AND k.lead=c.lead
                                 WHERE c.task=? AND c.lead IS NOT NULL AND k.lead IS NULL LIMIT 1""",
                                (task,)).fetchone()
            require(not broken,'source_conflict')
    registry = 'c.ref,c.lead' if cases else 'NULL,NULL'
    join = 'LEFT JOIN support_cases c ON c.task=k.task AND c.ref=k.ref' if cases else ''
    query = f"""SELECT l.id,l.origin,l.evidence,l.status,k.task,k.ref,h.ref,{registry},r.current,r.note
                FROM leads l LEFT JOIN intake_keys k ON k.lead=l.id
                LEFT JOIN intake_holds h ON h.task=k.task AND h.ref=k.ref {join}
                LEFT JOIN history r ON r.rowid=(SELECT max(rowid) FROM history WHERE lead=l.id)
                WHERE l.task=? AND (l.origin GLOB 'intake:*' OR k.lead IS NOT NULL)"""
    params = [task]
    if ids is not None:
        if not ids:
            return initialized,cases
        query += ' AND l.id IN ('+','.join('?' for _ in ids)+')'
        params.extend(ids)
    for ident,origin,raw,status,owner,key,held,case_key,active,last,note in db.execute(query,params):
        require(owner==task and (origin or '').startswith('intake:'),'source_conflict')
        scope = origin[len('intake:'):]
        ticket = scope.startswith('support:')
        platform = SUPPORT_PREFIX+scope[len('support:'):] if ticket else INTAKE_PREFIX+scope
        item = decode(raw)
        require(isinstance(item,dict) and item.get('platform')==platform and item.get('source_id')
                and key==digest([task,scope,item['source_id']]),'source_conflict')
        require(ticket==(case_key is not None),'source_conflict')
        retired = ticket and active!=ident
        if retired or held is not None:
            reason = 'support_revision' if retired else 'intake_hold'
            require(status==last=='withheld' and note==reason,'source_conflict')
        else:
            require(status in REVIEW_FROM and last!='withheld','source_conflict')
    return initialized,cases


class SessionTask(str):
    """Keep SQL and JSON task names unchanged while pinning one session's authority."""
    def __new__(cls, db, name):
        with read_snapshot(db):
            task = super().__new__(cls, tag(name))
            task.identity = _task_row(db, name, capture=True)[1]
            return task


def _task_row(db, task, *, capture=False):
    row = db.execute("SELECT config,created,rowid FROM tasks WHERE name=?", (tag(task),)).fetchone()
    pinned = isinstance(task, SessionTask)
    require(row, "task_changed_reconnect" if pinned else "unknown_task")
    identity = None
    if pinned or capture:
        # Older stores can lack the creation receipt. Keep the row identity,
        # timestamp and exact config too, even if two creations share a clock tick.
        creation = None
        if ledger.exists(db,'audit_events'):
            creation = db.execute("SELECT receipt FROM audit_events WHERE task=? AND action='create' "
                                  "ORDER BY id LIMIT 1",(task,)).fetchone()
        require(isinstance(row[0],str) and isinstance(row[1],str)
                and (not creation or isinstance(creation[0],(str,type(None)))),
                'task_changed_reconnect' if pinned else 'invalid_task_record')
        identity = digest([tuple(row), creation[0] if creation else None])
        if pinned:
            require(task.identity == identity, "task_changed_reconnect")
    return row[0],identity


def config(db, task):
    return decode(_task_row(db, task)[0])


def create(db, task, cfg, *, pin=False):
    with db:
        require(db.execute("INSERT OR IGNORE INTO tasks VALUES(?,?,?)",
                           (tag(task), dumps(cfg), stamp())).rowcount, "task_exists")
        ledger.log(db,task,'create',receipt=secrets.token_hex(16))
        if pin:
            task = SessionTask(db,task)
        return details(db,task)


def _unmatched_customers(db, task, scope, params):
    if not ledger.exists(db,'assessments'):
        return 0
    return db.execute("""SELECT count(*) FROM leads JOIN assessments ON lead=id
                         WHERE task=? AND status='unmatched' AND category='customer'"""+scope,
                      [task]+params).fetchone()[0]


BUSINESS_ORIGIN = 'business-directory'


def is_company(db,task,ident):
    return bool(db.execute('SELECT 1 FROM leads WHERE task=? AND id=? AND origin=?',
                           (task,ident,BUSINESS_ORIGIN)).fetchone())


def company_scope(platform='', column='origin'):
    if platform=='company':
        return f" AND {column}='{BUSINESS_ORIGIN}'"
    return f" AND {column} IS NOT '{BUSINESS_ORIGIN}'"


FOLLOW = ('waiting','contacted','interested','won','invalid_lead')


def _follow(db,items):
    approved = {i['id']:i for i in items if i['status']=='approved'}
    for item in approved.values():
        item['follow'] = dict(status='waiting',version=0,note='',at=None)
    if approved and ledger.exists(db,'followups'):
        slots = ','.join('?' for _ in approved)
        for row in db.execute(f'SELECT * FROM followups WHERE lead IN ({slots})',list(approved)):
            entry = dict(row)
            approved[entry.pop('lead')]['follow'] = entry
        if ledger.exists(db,'follow_dates'):
            for ident,day in db.execute(f'SELECT * FROM follow_dates WHERE lead IN ({slots})',list(approved)):
                approved[ident]['follow']['next_contact'] = day


@consistent_read
def details(db, task, *, company=False):
    cfg = config(db, task)
    counts = dict.fromkeys(REVIEW_FROM if cfg.get('keep_unmatched') else STATES, 0)
    scope,params = ledger.visible(db,task)
    scope += (f" AND origin='{BUSINESS_ORIGIN}'" if company else company_scope())
    counts.update(dict(db.execute("SELECT status,count(*) FROM leads WHERE task=? AND status!='withheld'"
                                  + scope + " GROUP BY status", [task]+params)))
    follow_counts = dict.fromkeys(FOLLOW,0)
    follow_counts['waiting'] = counts['approved']
    if counts['approved'] and ledger.exists(db,'followups'):
        for state,n in db.execute("""SELECT f.status,count(*) FROM leads JOIN followups f ON f.lead=id
                                  WHERE task=? AND leads.status='approved'"""+scope+" GROUP BY f.status",
                                  [task]+params):
            follow_counts['waiting'] -= n
            follow_counts[state] += n
    return dict(task=task, config=cfg, counts=counts, follow_counts=follow_counts, total=sum(counts.values()),
                unmatched_customers=_unmatched_customers(db,task,scope,params))


def ingest(db, task, items, origin, basis):
    with db:
        return ingest_transaction(db, task, items, origin, basis)


def fingerprint(r):
    return digest([r['platform'], r.get('source_id') or r['url'],
                   norm(r['text']), norm(r.get('context', ''))])


def _assess(cfg, items, origin, basis, *, skip=False, ignore=False, strip=False, audit=None):
    """Use exactly the same validation, filters and identity for previews and writes."""
    clean(basis, 240)
    check_batch(items)
    assessed, errors, ignored, changed = [], [], set(), set()
    for i, obj in enumerate(items, 1):
        try:
            if origin=='csv' and not isinstance(obj,dict):
                raise Problem('invalid_csv',field='columns',expected='one cell per header')
            if ignore and isinstance(obj,dict):
                ignored.update(column_name(k) for k in obj if k not in FIELDS)
                obj = {k:v for k,v in obj.items() if k in FIELDS}
            if strip:
                with validating('url',URL_FORMAT):
                    obj,modified = _strip_provenance(obj)
                    if modified:
                        changed.add(i)
            warn_only = origin in ('csv','json')
            r = record(obj,warn_only=warn_only)
            if warn_only and audit is not None and any(possible_number(mask_business(norm(value))) or chat_contact(value)
                    for value in (r.get('text',''),r.get('context',''))):
                audit.setdefault('possible_contact_rows',[]).append(i)
            if r['platform'].startswith(INTAKE_PREFIX):
                require(origin == 'intake:'+r['platform'][len(INTAKE_PREFIX):], 'reserved_intake_source')
            if r['platform'].startswith(SUPPORT_PREFIX):
                require(origin == 'intake:support:'+r['platform'][len(SUPPORT_PREFIX):],
                        'reserved_intake_source')
            if origin == 'browser':
                require(r.get('url'), 'missing_url')
        except Problem as err:
            errors.append(row_problem(i,err,'platform' if str(err)=='reserved_intake_source' else 'row',
                                      'use intake for reserved sources' if str(err)=='reserved_intake_source'
                                      else 'object matching the input schema'))
            continue
        scored = score(r, cfg)
        key = None
        if not isinstance(scored, str):
            key = fingerprint(r)
        assessed.append((r, scored, key))
    if not skip:
        reject_rows(errors)
    if audit is not None:
        if ignore or skip:
            audit.update(ignored_columns=sorted(ignored),skipped_rows=errors)
        if strip:
            audit['query_stripped'] = len(changed)
        audit['_changed'] = changed
    return assessed


def _insert(db, task, assessed, origin, basis, *, initial=None):
    if not db.in_transaction:
        db.execute('BEGIN IMMEDIATE')
    # A SQLite INTEGER PRIMARY KEY alone would reuse the last deleted number.
    next_id = ("(SELECT 1+max(coalesce((SELECT max(id) FROM leads),0),"
               "coalesce((SELECT max(id) FROM erased_leads),0)))"
               if ledger.exists(db,'erased_leads') else "NULL")
    if ledger.exists(db,'lead_sequence'):
        next_id = ("(SELECT max(coalesce((SELECT max(id) FROM leads),0)+1,"
                   "last+1,coalesce("+next_id+",0)) FROM lead_sequence)")
    result = dict(task=task, received=len(assessed), added=0, duplicates=0, filtered={})
    for r, scored, key in assessed:
        if key is not None and ledger.erased(db,task,key):
            scored = 'erased'
        if isinstance(scored, str):
            result["filtered"][scored] = result["filtered"].get(scored, 0) + 1
            continue
        points, why = scored
        status = initial or initial_status(why)
        change = db.execute(f"""INSERT INTO leads(id,task,fingerprint,origin,basis,observed,
            published_utc,evidence,score,reasons,status) VALUES({next_id},?,?,?,?,?,?,?,?,?,?)
            ON CONFLICT(task,fingerprint) DO NOTHING""",
            (task, key, origin, basis, stamp(), instant(r['published']) if 'published' in r else None,
             dumps(r), points, dumps(why), status))
        if change.rowcount:
            ledger.log(db,task,'add',lead=change.lastrowid,current=status)
            if status=='unmatched':
                result['unmatched'] = result.get('unmatched',0)+1
        result['added' if change.rowcount else 'duplicates'] += 1
    return result


def ingest_transaction(db, task, items, origin, basis):
    """The caller owns commit and rollback, including its audit writes."""
    if not db.in_transaction:
        db.execute('BEGIN IMMEDIATE')
    assessed = _assess(config(db, task), items, origin, basis)
    return _insert(db, task, assessed, origin, basis)


def _strip_provenance(item):
    """Allow a reviewed projection of a few known query forms, never an outbound URL."""
    require(isinstance(item,dict),'unknown_field')
    if isinstance(item.get('url'),str) and '?' in item['url']:
        base,query = clean(item['url'],1024).split('?',1)
        provenance_url(base)
        key = item.get('source_id')
        require(isinstance(key,str) and re.fullmatch('[A-Za-z0-9_-]{1,64}',key),
                'query_source_id_required')
        names = set()
        for pair in query.split('&'):
            name,_,value = pair.partition('=')
            require(name in ('id','v','utm_source','utm_medium','utm_campaign','utm_content','utm_term')
                    and name not in names and re.fullmatch('[A-Za-z0-9_-]{1,64}',value),'unsafe_url')
            if name in ('id','v'):
                require(not names.intersection(('id','v')) and value==key,'unsafe_url')
            names.add(name)
        item = dict(item,url=base)
        return item,True
    return item,False


def checked_import(db, task, items, origin, basis, expected=None, *, strip_query=False,
                   ignore_extra_columns=False, skip_invalid_rows=False, direct=False):
    """Preview on a read-only connection or compare and apply under one write lock."""
    require(origin in ('csv', 'json') and not db.in_transaction and type(strip_query) is bool)
    require(not direct or (expected is None and not strip_query),'preview_required')
    require(expected is None or (isinstance(expected, str) and
            re.fullmatch(r'[a-f0-9]{64}', expected)), 'invalid_plan_id')
    with db:
        db.execute('BEGIN' if expected is None and not direct else 'BEGIN IMMEDIATE')
        cfg = config(db, task)
        created = db.execute("SELECT created FROM tasks WHERE name=?", (task,)).fetchone()[0]
        audit = {}
        assessed = _assess(cfg,items,origin,basis,skip=skip_invalid_rows,ignore=ignore_extra_columns,
                           strip=strip_query,audit=audit)
        changed = audit.pop('_changed')
        skipped = {row['row']:row for row in audit.get('skipped_rows',())}
        report = dict(task=task, received=len(items), would_add=0, duplicates=0,
                      filtered={}, dry_run=True, rows=[])
        report.update(audit)
        first = {}
        valid = iter(assessed)
        for i in range(1,len(items)+1):
            if i in skipped:
                report['rows'].append(dict(skipped[i],outcome='skipped'))
                continue
            _, scored, key = next(valid)
            row = dict(row=i)
            if i in changed:
                row['query_stripped'] = True
            if key is not None and ledger.erased(db,task,key):
                scored = 'erased'
            if isinstance(scored, str):
                report['filtered'][scored] = report['filtered'].get(scored, 0) + 1
                row.update(outcome='filtered', reason=scored)
            elif key in first:
                report['duplicates'] += 1
                row.update(outcome='duplicate_in_batch', first_row=first[key])
            elif db.execute('SELECT 1 FROM leads WHERE task=? AND fingerprint=?', (task, key)).fetchone():
                report['duplicates'] += 1
                row.update(outcome='already_stored')
            else:
                first[key] = i
                report['would_add'] += 1
                preview_add(row,scored,report)
            report['rows'].append(row)
        # Binds even filtered input, ordering and approval basis without echoing excerpts.
        payload = ['review-import-v2',db.store_id,created,cfg,origin,basis,items,report]
        # Invalid rows may contain escaped lone surrogates. Bind their exact
        # input to the plan without ever sending them to SQLite or stdout.
        plan = hashlib.sha256(dumps(payload).encode('utf-8','surrogatepass')).hexdigest()
        if not direct:
            if expected is None:
                return dict(report, plan_id=plan)
            require(plan == expected, 'plan_changed')
        result = _insert(db, task, assessed, origin, basis)
        require(result['added'] == report['would_add'] and result['duplicates'] == report['duplicates']
                and result['filtered'] == report['filtered'], 'plan_changed')
        result.update(audit,received=len(items))
        return result if direct else dict(result,applied_plan=plan)


@consistent_read
def get(db, task, id):
    config(db, task)
    require(in_range('id', id), "invalid_id")
    scope,params = ledger.visible(db,tag(task))
    row = db.execute("SELECT * FROM leads WHERE id=? AND task=? AND status!='withheld'"+scope,
                     [id,task]+params).fetchone()
    require(row, "not_found")
    check_intake_links(db,task,[id])
    item = dict(row)
    _follow(db,[item])
    item['assessment'] = None
    if ledger.exists(db,'assessments'):
        advice = db.execute('SELECT category, reason, version, at FROM assessments WHERE lead=?',
                            (id,)).fetchone()
        if advice:
            item['assessment'] = dict(advice)
    for k in ('evidence','reasons'):
        item[k] = decode(item[k])
    item['evidence'] = review_evidence(item['evidence'])
    if (item['origin'] or '').startswith('intake:support:'):
        current = db.execute("SELECT revision,turns FROM support_cases WHERE task=? AND lead=?",
                             (task,id)).fetchone()
        require(current, 'not_found')
        item['support'] = dict(revision=current[0],customer_turns=decode(current[1]))
    item['history'] = [dict(h) for h in db.execute(
        "SELECT previous,current,at,note FROM history WHERE lead=? ORDER BY rowid", (id,))]
    require(not item['history'] or item['history'][-1]['current'] != 'withheld', 'not_found')
    import calls
    calls.flags(db,[item])
    calls.related(db,task,[item])
    return item


def review(db, task, ids, status, note='', expected='pending'):
    require(status in STATES and expected in REVIEW_FROM and status != expected, "invalid_transition")
    require(isinstance(ids, list) and 1 <= len(ids) <= 100 and
            all(in_range('id', i) for i in ids) and len(set(ids)) == len(ids), "invalid_ids")
    clean(note, 300, True)
    with db:
        if not db.in_transaction:
            db.execute('BEGIN IMMEDIATE')
        review_changes(db,task,[(i,expected,status) for i in ids],note)
    return dict(updated=len(ids), status=status)


def review_changes(db, task, changes, note=''):
    """Apply trusted per-row transitions inside the caller's write transaction."""
    require(db.in_transaction,'transaction_required')
    config(db,task)
    scope,params = ledger.visible(db,task)
    import calls
    calls.release(db,task,changes)
    for ident,previous,current in changes:
        if is_company(db,task,ident):
            require(db.via!='mcp','local_operator_required')
            if note:
                import business_input
                business_input.text(note,300)
        require(db.execute("UPDATE leads SET status=? WHERE task=? AND id=? AND status=?"+scope,
                           [current,task,ident,previous]+params).rowcount, "missing_or_stale")
        db.execute("INSERT INTO history VALUES(?,?,?,?,?)",(ident,previous,current,stamp(),note))
        ledger.log(db,task,'review',lead=ident,previous=previous,current=current)
    check_intake_links(db,task,[i for i,_,_ in changes])


def company_match_sql(db,task):
    if not ledger.exists(db,'business_companies'):
        return 'NULL'
    import business_target
    current = business_target.show(db,task)
    if current is None:
        return 'NULL'
    def score(raw):
        return business_target.match(decode(raw),current)['score']
    db.create_function('queue_company_score',1,score,deterministic=True)
    return '(SELECT queue_company_score(c.fields) FROM business_companies c WHERE c.lead=leads.id)'


def matching(db, task, *, status='', region='', platform='', query='', alias='', bio='',
             since='', until='', minimum=0, work_url='', author_ref='', after_id=0, follow='', source_id=None, desk_search=False):
    """A single definition of task scope and filters for the desk, MCP and exports."""
    config(db, task)
    require(in_range('minimum', minimum), "invalid_range")
    require(in_range('after_id', after_id), 'invalid_cursor')
    require(status in STATUS_FILTERS, "invalid_filter")
    scope,params = ledger.visible(db,task)
    conditions = ["task=?", "status!='withheld'"+scope+company_scope(platform)]
    bind = [task]+params
    if platform=='company':
        if minimum:
            conditions.append(company_match_sql(db,task)+'>=?')
            bind.append(minimum)
    else:
        conditions.append("score>=?")
        bind.append(minimum)
    conditions.append("id>?")
    bind.append(after_id)
    require(follow in ('',*FOLLOW),'invalid_filter')
    if follow:
        conditions.append("status='approved'")
        if ledger.exists(db,'followups'):
            conditions.append("coalesce((SELECT f.status FROM followups f WHERE lead=id),'waiting')=?")
            bind.append(follow)
        elif follow!='waiting':
            conditions.append('0')
    if work_url:
        with validating('work_url', URL_FORMAT):
            link(work_url)
    if author_ref:
        tag(author_ref)
    for field, target in [('url',work_url),('author_ref',author_ref)]:
        if target:
            db.create_function('exact_'+field,1,lambda raw,key=field,v=target: decode(raw).get(key)==v)
            conditions.append('exact_'+field+'(evidence)')
    if platform=='company' and query:
        import business_input
        code,_ = business_input.lookup(query)
        if code:
            if ledger.exists(db,'business_companies'):
                conditions.append("id IN (SELECT lead FROM business_companies WHERE task=? AND code=?)")
                bind.extend([task,code])
            else:
                conditions.append('0')
            query = ''
    if source_id is not None or (desk_search and query):
        needle = clean(query if desk_search else source_id,240).strip(" \t'").casefold()
        require(needle,'invalid_filter')
        if desk_search:
            # Only exact references may cross the current tab. Body matches
            # stay in the selected queue (the main list excludes unmatched).
            text_needle = norm(query)
            require(text_needle,'invalid_filter')
            def lookup(raw,state):
                row = json.loads(raw)
                local = state==status if status else state!='unmatched'
                if row.get('source_id','').casefold()==needle:
                    return 2
                if not local:
                    return 0
                return int(text_needle in norm(row['text']) or
                           ('staff_note' in row and text_needle in norm(row['staff_note'])) or
                           ('campaign' in row and text_needle in norm(row['campaign'])))
            db.create_function('desk_lookup',2,lookup)
            conditions.append('desk_lookup(evidence,status)')
            query = ''
        else:
            db.create_function('source_lookup',1,
                               lambda raw: json.loads(raw).get('source_id','').casefold()==needle)
            conditions.append('source_lookup(evidence)')
    elif status:
        conditions.append("status=?")
        bind.append(status)
    else:
        conditions.append("status!='unmatched'")
    if since:
        conditions.append("published_utc>=?")
        with validating('since',TIME_FORMAT):
            bind.append(instant(since))
    if until:
        with validating('until',TIME_FORMAT+' later than since'):
            end = instant(until)
            require(not since or instant(since) < end, 'invalid_window')
        conditions.append("published_utc<?")
        bind.append(end)
    for key, val in [('region',region), ('platform',platform), ('text',query), ('alias',alias), ('bio',bio)]:
        clean(val, 200, True)
        if val:
            require(norm(val), 'invalid_filter')
            # Match normalized strings in evidence only. No SQL from callers.
            def match(raw, key=key, needle=norm(val)):
                field = norm(decode(raw).get(key,''))
                return field == needle if key in ('platform','region') else needle in field
            db.create_function("match_" + key, 1, match)
            conditions.append("match_" + key + "(evidence)")
    return " FROM leads WHERE " + " AND ".join(conditions), bind


@consistent_read
def search(db, task, status='', region='', platform='', query='', alias='', bio='',
           since='', until='', order='score', limit=20, offset=0, minimum=0,
           work_url='', author_ref='', after_id=0, assessment='', follow='', source_id=None, desk_search=False,
           agent_page=False, updated='', possible_refusal='', due=''):
    require(assessment in ASSESSMENT_FILTERS,'invalid_filter')
    require(in_range('limit', limit) and in_range('offset', offset), "invalid_range")
    require(order in SORTS, "invalid_filter")
    where, bind = matching(db,task,status=status,region=region,platform=platform,query=query,
                           alias=alias,bio=bio,since=since,until=until,minimum=minimum,
                           work_url=work_url,author_ref=author_ref,after_id=after_id,follow=follow,
                           source_id=source_id,desk_search=desk_search)
    require(possible_refusal in ('','yes'),'invalid_filter')
    if possible_refusal:
        where += (" AND id IN (SELECT lead FROM ad_notes WHERE decision='possible')"
                  if ledger.exists(db,'ad_notes') else ' AND 0')
    require(updated in ('','yes'),'invalid_filter')
    if updated:
        where += (' AND id IN (SELECT lead FROM ad_changes WHERE reviewed=1)'
                  if ledger.exists(db,'ad_changes') else ' AND 0')
    available = ledger.exists(db,'assessments')
    if assessment and available:
        if assessment == 'none':
            where += ' AND NOT EXISTS (SELECT 1 FROM assessments WHERE lead=id)'
        else:
            where += ' AND id IN (SELECT lead FROM assessments WHERE category=?)'
            bind.append(assessment)
    elif assessment not in ('','none'):
        where += ' AND 0'
    sort = SORTS[order]
    require(due in ('','yes'),'invalid_filter')
    if due:
        if ledger.exists(db,'follow_dates'):
            where += """ AND status='approved' AND id IN (
                SELECT d.lead FROM follow_dates d JOIN followups f ON d.lead=f.lead
                WHERE d.day<=? AND f.status NOT IN ('won','invalid_lead'))"""
            bind.append(date.today().isoformat())
            sort = '(SELECT day FROM follow_dates WHERE lead=id), id'
        else:
            where += ' AND 0'
    if not due and order == 'priority' and available and not assessment:
        sort = ("""CASE (SELECT category FROM assessments WHERE lead=id)
                   WHEN 'customer' THEN 0 WHEN 'seller' THEN 2 WHEN 'irrelevant' THEN 3
                   ELSE 1 END, """ + sort)
    if not due and desk_search and 'desk_lookup(evidence,status)' in where and order=='priority':
        sort = "desk_lookup(evidence,status) DESC, " + sort
    fields = "SELECT id,status,score,evidence,reasons,observed"
    if platform=='company':
        fields += ','+company_match_sql(db,task)+' AS match_score'
        if not due and order in ('score','priority'):
            sort = "match_score DESC,id DESC"
    total = db.execute("SELECT count(*)" + where, bind).fetchone()[0]
    rows = db.execute(fields + where +
                      " ORDER BY " + sort + " LIMIT ? OFFSET ?", bind + [limit, offset])
    page = []
    for row in rows:
        item = dict(row)
        if platform=='company':
            item.update(record_type='company',match_status='unscored' if item['match_score'] is None else 'scored')
        r = review_evidence(decode(item.pop('evidence')))
        item.update({k: v for k,v in r.items() if k not in ('text','context')})
        item['assessment'] = None
        item["excerpt"] = r['text'][:240]
        if agent_page:
            context = r.get('context','')
            if context and len(context)<=240:
                item['context'] = context
            item['complete'] = (len(r['text'])<=240 and len(context)<=240
                                and not r.get('context_truncated',False))
        item["matches"] = {k:v for k,v in decode(item.pop('reasons')).items()
                           if k not in ("points", "intent_ignore") and v}
        page.append(item)
    _follow(db,page)
    by_id = {item['id']:item for item in page}
    check_intake_links(db,task,list(by_id))
    if available and by_id:
        slots = ','.join('?' for _ in by_id)
        for row in db.execute(f'SELECT * FROM assessments WHERE lead IN ({slots})',list(by_id)):
            entry = dict(row)
            ident = entry.pop('lead')
            by_id[ident]['assessment'] = entry
    import calls
    calls.flags(db,page)
    calls.related(db,task,page)
    result = dict(task=task, total=total, offset=offset, items=page)
    scope,params = ledger.visible(db,task)
    if platform=='company':
        result.update(unmatched=0,unmatched_customers=0)
    else:
        result['unmatched'] = db.execute("SELECT count(*) FROM leads WHERE task=? AND status='unmatched'"
                                         +scope,[task]+params).fetchone()[0]
        result['unmatched_customers'] = _unmatched_customers(db,task,scope,params)
    if not due and order == 'arrival' and not offset:
        result['next_after_id'] = page[-1]['id'] if page else after_id
    return result
