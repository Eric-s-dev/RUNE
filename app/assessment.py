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


def validate_reason(reason, limit=REASON):
    text = selection.excerpt(reason, limit, check_digits=False)
    core.check_numbers(core.mask_business(core.norm(text)))
    core.safe_prefix(text)
    require(not core.chat_contact(text) and text.isprintable() and not re.search(r'[<>@]|https?://|www\.',core.norm(text)),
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
