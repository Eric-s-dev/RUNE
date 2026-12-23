"""Interactive desktop launcher. All settings live in the private task database."""
from contextlib import closing
import portable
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
    _save_desk(db,session.task,session.source)


def _save_desk(db,task,source):
    db.execute("""CREATE TABLE IF NOT EXISTS desk_settings(
        id INTEGER PRIMARY KEY CHECK(id=1),task TEXT REFERENCES tasks(name) ON DELETE CASCADE,
        source TEXT NOT NULL)""")
    db.execute('INSERT OR REPLACE INTO desk_settings VALUES(1,?,?)',(task,source))


def attach(session):
    with session.db:
        session.db.execute('BEGIN IMMEDIATE')
        core.config(session.db,session.task)
        remember(session)
    session.daily = True
    return session


def remember_companies(db,task):
    with db:
        db.execute('BEGIN IMMEDIATE')
        core.config(db,task)
        _save_desk(db,task,'')


def prompt(message,default=''):
    print(message+' > ',file=sys.stderr,end='',flush=True)
    line = sys.stdin.readline()
    core.require(line,'missing_options')
    return line.strip() or default


def launch(args,lead_desk,ask_industry):
    folder = args.state = permissions.user_state()
    storage.database_path(folder)
    with portable.lock_file(folder/'.desk.lock') as lock:
        try:
            portable.lock(lock)
        except BlockingIOError:
            print('工作台已打开，请回到原窗口。Workbench already open. 이미 열려 있습니다.',file=sys.stderr)
            return
        args.basis = args.business = None
        args.allow_delete = False
        resume = False
        existing = set()
        if (folder/'local.sqlite').exists():
            with closing(storage.open_existing(folder,readonly=True)) as db:
                existing = {name for name, in db.execute('SELECT name FROM tasks')}
                if ledger.exists(db,'desk_settings'):
                    saved = db.execute('SELECT task,source FROM desk_settings').fetchone()
                    if saved and (not args.task or args.task==saved[0]):
                        if args.companies or (not args.ads and saved[1]==''):
                            args.task,args.companies = saved[0],True
                            resume = True
                        elif saved[1] and ledger.exists(db,'ad_sources'):
                            basis = db.execute('SELECT basis FROM ad_sources WHERE task=? AND source=?',tuple(saved)).fetchone()
                            if basis:
                                args.task,args.source,args.basis = *saved,basis[0]
                                resume = True
        if not resume:
            args.task = args.task or prompt('任务 / Task / 작업 [sales]','sales')
            intake.source_name(args.task)
            if args.task not in existing:
                args.business = ask_industry()
            if not args.companies:
                source_prompt = ('广告账号代号 / Ad source / 광고 출처 코드 [ads]' if args.ads else
                                 '广告账号代号 / Ad source / 광고 출처 코드 [ads] · '
                                 '企业 / Companies / 기업 [/business]')
                source = prompt(source_prompt,'ads')
                if source=='/business' and not args.ads:
                    args.companies = True
                else:
                    args.source = source
                    args.basis = prompt('许可依据（不含个人资料） / Permission basis (no personal data) / 처리 근거')
                    assessment.validate_reason(args.basis)
        print('RUNE · 真实工作台 / Workbench / 작업대 · Ctrl+C 退出 / stop / 종료',file=sys.stderr,flush=True)
        return lead_desk(args)
