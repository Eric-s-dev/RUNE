"""Unverified host-agent advice, scoped to one immutable lead version."""
import re

import core
from core import require
import ledger
import selection

CATEGORIES = core.CATEGORIES
LIMIT = 100
REASON = 240


def _validate(entry):
    require(isinstance(entry,dict) and set(entry)=={'id','category','reason','expected'},
            'invalid_assessment')
    require(core.in_range('id',entry['id']), 'invalid_id')
    require(entry['category'] in CATEGORIES, 'invalid_category')
    require(type(entry['expected']) is int and 0 <= entry['expected'] < 2**63-1,
            'invalid_version')
    validate_reason(entry['reason'])


# Extra checks for new free-text writes and call-sheet previews only.
# Keep historical notes readable and ordinary lead ingestion unchanged.
_PLATFORM = (
    r'微信|微讯|微訊|薇信|v信|企鹅|抖音|小红书|电报|威信|'
    r'위챗|카톡|카카오톡|텔레그램|라인|큐큐|'
    r'(?:wechat|weixin|wx|vx|qq|kakao(?:talk)?|telegram|line|whatsapp|douyin|xiaohongshu)(?![a-z])')
_ACCOUNT = r'(?<![a-z0-9_])[a-z0-9_][a-z0-9_.-]{4,}'
_NOTE_CONTACT = re.compile(
    # A standalone initial requires a separator, so version labels like v2 survive.
    r'(?<![a-z0-9_])[vq](?: *[:=] *| +)' + _ACCOUNT +
    # A trailing platform can follow a bracket, possessive, ID label or handle.
    r'|' + _ACCOUNT + r' *(?:'
    r'[(【\[] *|(?:是|为) *(?:(?:他|她|我|客户|对方) *的?)? *|(?:他|她|我|客户|对方)?的 *|'
    r'(?:(?:is |on )?(?:his |her |my |their |the )|is )|[은는이가] *|[:=] *|'
    r'(?=[一-鿿가-힣])|(?=(?:' + _PLATFORM + r') *id\b))'
    r'(?:' + _PLATFORM + r')'
    r'|(?=[a-z0-9_.-]*[0-9_-])' + _ACCOUNT + r' *(?:' + _PLATFORM + r')'
    r'|[a-z0-9._%+-] *[\[(] *at *[\])] *[a-z0-9-]+ *(?:\.|\(dot\)) *[a-z]{2,}'
    r'|[零〇○一幺二两三四五六七八九]{7,}')


def validate_reason(reason, limit=REASON):
    text = selection.excerpt(reason, limit, check_digits=False)
    normalized = core.norm(text)
    core.check_numbers(core.mask_business(normalized))
    core.safe_prefix(text)
    require(not core.chat_contact(text) and text.isprintable() and not _NOTE_CONTACT.search(normalized)
            and not re.search(r'[<>@]|https?://|www\.',normalized),
            'sensitive_or_markup')


def save(db, task, items):
    require(isinstance(items,list) and 1 <= len(items) <= LIMIT, 'invalid_batch')
    require(not db.in_transaction, 'transaction_in_progress')
    with db:
        db.execute('BEGIN IMMEDIATE')
        core.config(db,task)
        # Compare every occurrence with the pre-batch version. Never use an
        # earlier update in this request to satisfy a later precondition.
        changes = {}
        for index,entry in enumerate(items,1):
            try:
                _validate(entry)
                ident = entry['id']
                require(not core.is_company(db,task,ident),'local_operator_required')
                prior = core.get(db,task,ident)['assessment']
                require(entry['expected']==(prior['version'] if prior else 0),
                        'stale_assessment')
                changes[ident] = (entry,prior)
            except core.Problem as error:
                error.details['row'] = index
                raise
        db.execute("""CREATE TABLE IF NOT EXISTS assessments(
            lead INTEGER PRIMARY KEY REFERENCES leads(id) ON DELETE CASCADE,
            category TEXT NOT NULL, reason TEXT NOT NULL, version INTEGER NOT NULL,
            at TEXT NOT NULL)""")
        now = core.stamp()
        for ident,(entry,prior) in changes.items():
            db.execute("""INSERT INTO assessments VALUES(?,?,?,?,?) ON CONFLICT(lead)
                          DO UPDATE SET category=excluded.category, reason=excluded.reason,
                          version=excluded.version, at=excluded.at""",
                       (ident,entry['category'],entry['reason'],entry['expected']+1,now))
            ledger.log(db,task,'assess',lead=ident,previous=prior and prior['category'],
                       current=entry['category'])
        db.check_store()
    return dict(updated=len(changes),at=now)
