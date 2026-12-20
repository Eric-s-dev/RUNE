"""Local operation receipts. Never accept the operator from imported records or tool arguments."""
from datetime import datetime, timedelta
import os
import secrets
import sqlite3

import core


class Connection(sqlite3.Connection):
    """One trusted local invocation per connection, independent of the input channel."""
    def __init__(self,*args,readonly_path=None,recover=None,**kwargs):
        # Older SQLite can require rollback on the very first PRAGMA. Bind
        # the checked path before opening, then verify SQLite's own filename.
        self.recover = recover
        if readonly_path is not None:
            self.path = os.path.abspath(readonly_path)
            info = os.stat(self.path, follow_symlinks=False)
            self.store_id = (info.st_dev, info.st_ino)
        super().__init__(*args,**kwargs)
        try:
            self.session = 'session-' + secrets.token_hex(8)
            if readonly_path is not None:
                self.path = self.execute('PRAGMA database_list').fetchone()[2]
                core.require(self.path, 'database_changed_reconnect')
                self.check_store()
            else:
                self.path = super().execute('PRAGMA database_list').fetchone()[2]
                if self.path:
                    info = os.stat(self.path)
                    self.store_id = (info.st_dev, info.st_ino)
                else:
                    self.store_id = self.session
        except BaseException:
            self.close()
            raise
        self.operator = None
        self.via = 'library'

    def check_store(self):
        if not self.path:
            return
        try:
            info = os.stat(self.path, follow_symlinks=False)
        except OSError:
            raise core.Problem('database_changed_reconnect') from None
        core.require((info.st_dev,info.st_ino)==self.store_id,'database_changed_reconnect')

    def execute(self, sql, parameters=(), /):
        self.check_store()
        try:
            return super().execute(sql, parameters)
        except sqlite3.OperationalError as exc:
            self.check_store()
            if not self.recover or 'readonly' not in str(exc).lower():
                raise
            self.recover(self)
            self.check_store()
            return super().execute(sql, parameters)


def operator(value):
    if value is not None:
        core.require(not core.tag(value).startswith('session-'),'invalid_operator')
    return value


def bind(db, actor, via):
    core.require(via in ('cli','desk','mcp','library'),'invalid_channel')
    db.operator,db.via = operator(actor),via


def exists(db, name):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (name,)).fetchone())


def retention_days(db, task):
    if exists(db,'retention'):
        row = db.execute('SELECT days FROM retention WHERE task=?',(task,)).fetchone()
        if row:
            core.require(type(row[0]) is int and 1<=row[0]<=3650,'invalid_retention')
            return row[0]
    return None


def boundary(days):
    # observed is our UTC ingestion stamp. A source cannot prolong retention by
    # supplying an arbitrary publication time or updating a ticket's timestamp.
    return (datetime.fromisoformat(core.stamp()) - timedelta(days=days)).isoformat(timespec='microseconds')


def visible(db,task):
    days = retention_days(db,task)
    if days is None:
        return '', []
    return ' AND observed>?', [boundary(days)]


def erased(db, task, fingerprint):
    return exists(db,'erased_leads') and bool(db.execute(
        'SELECT 1 FROM erased_leads WHERE task=? AND fingerprint=?',(task,fingerprint)).fetchone())


def log(db,task,action,*,lead=None,previous=None,current=None,amount=1,receipt=None):
    # No foreign key to erasable leads. A deleted number must never identify a new item.
    core.require(db.in_transaction, 'transaction_required')
    db.execute("""CREATE TABLE IF NOT EXISTS audit_events(
        id INTEGER PRIMARY KEY, task TEXT NOT NULL REFERENCES tasks(name),
        at TEXT NOT NULL, operator TEXT NOT NULL, via TEXT NOT NULL,
        action TEXT NOT NULL, lead INTEGER, previous TEXT, current TEXT,
        amount INTEGER NOT NULL, receipt TEXT)""")
    db.execute("""INSERT INTO audit_events(task,at,operator,via,action,lead,previous,current,amount,receipt)
                  VALUES(?,?,?,?,?,?,?,?,?,?)""",
               (task,core.stamp(),getattr(db,'operator',None) or getattr(db,'session','unattributed'),
                getattr(db,'via','library'),action,lead,previous,current,amount,receipt))


def events(db,task,*,after=0,limit=100):
    core.config(db,task)
    core.require(type(after) is int and 0<=after<2**63 and type(limit) is int and 1<=limit<=500,
                 'invalid_range')
    if not exists(db,'audit_events'):
        return []
    return [dict(row) for row in db.execute("""SELECT id,at,operator,via,action,lead,previous,current,
                                                amount,receipt FROM audit_events
                                                WHERE task=? AND id>? ORDER BY id LIMIT ?""",
                                             (task,after,limit))]
