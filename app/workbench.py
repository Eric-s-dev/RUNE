"""Interactive macOS launcher. All settings live in the private task database."""
from contextlib import closing
import fcntl
import os
import sys

import assessment
import core
import intake
import ledger
import permissions
import storage


def remember(session):
    db = session.db
    session.remember()
    db.execute("""CREATE TABLE IF NOT EXISTS desk_settings(
        id INTEGER PRIMARY KEY CHECK(id=1),task TEXT REFERENCES tasks(name) ON DELETE CASCADE,
        source TEXT NOT NULL)""")
    db.execute('INSERT OR REPLACE INTO desk_settings VALUES(1,?,?)',(session.task,session.source))


def attach(session):
    with session.db:
        session.db.execute('BEGIN IMMEDIATE')
        core.config(session.db,session.task)
        remember(session)
    session.daily = True
    return session


def prompt(message,default=''):
    print(message+' > ',file=sys.stderr,end='',flush=True)
    line = sys.stdin.readline()
    core.require(line,'missing_options')
    return line.strip() or default


def launch(args,lead_desk,ask_industry):
    folder = args.state = permissions.user_state()
    storage.database_path(folder)
    with os.fdopen(os.open(folder/'.desk.lock',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK,0o600),'rb') as lock:
        try:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            print('工作台已打开，请回到原窗口。Workbench already open. 이미 열려 있습니다.',file=sys.stderr)
            return
        args.basis = args.business = None
        args.allow_delete = False
        existing = set()
        if (folder/'local.sqlite').exists():
            with closing(storage.open_existing(folder,readonly=True)) as db:
                existing = {name for name, in db.execute('SELECT name FROM tasks')}
                if ledger.exists(db,'desk_settings'):
                    saved = db.execute("""SELECT d.task,d.source,a.basis FROM desk_settings d JOIN ad_sources a
                        ON d.task=a.task AND d.source=a.source""").fetchone()
                    if saved and (not args.task or args.task==saved[0]):
                        args.task,args.source,args.basis = saved
        if not args.basis:
            args.task = args.task or prompt('任务 / Task / 작업 [sales]','sales')
            intake.source_name(args.task)
            if args.task not in existing:
                args.business = ask_industry()
            args.source = prompt('广告账号代号 / Source / 출처 [ads]','ads')
            args.basis = prompt('许可依据（不含个人资料） / Permission basis (no personal data) / 처리 근거')
            assessment.validate_reason(args.basis)
        print('RUNE · 真实工作台 / Workbench / 작업대 · Ctrl+C 退出 / stop / 종료',file=sys.stderr,flush=True)
        return lead_desk(args)
