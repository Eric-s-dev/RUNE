"""Operator journals. Both EU readers always share one file."""
from contextlib import contextmanager
import os
from pathlib import Path
import re
import time

import core
import ledger
from storage import private_directory

SAFE_END = {'verified','filtered','empty','projected'}
STOP_END = {'validation_failed','scope_changed','challenge','access_denied','redirect','rate_limited','timeout',
            'login_required','host_error','network_error','response_type','too_large','http_error',
            'tls_error','not_found','http_forbidden','http_unauthorized','http_unavailable'}


def prior(log, digest, now):
    """Fail closed on an interrupted or damaged ledger. Do not rotate automatically."""
    newest = None
    raw = log.read(2_000_001)
    core.require(len(raw) < 1_999_000,'guard_full')
    for index,line in enumerate(raw.splitlines(keepends=True)):
        core.require(line.endswith(b'\n') and len(line)<=512,'invalid_guard')
        row = core.decode(line.decode('ascii'))
        core.require(isinstance(row,dict) and set(row)=={'operator','at','scope','status'}
                     and type(row['at']) is int and 0<=row['at']<=now and
                     isinstance(row['scope'],str) and re.fullmatch('[0-9a-f]{64}',row['scope'])
                     and isinstance(row['status'],str) and ledger.operator(row['operator']),'invalid_guard')
        core.require(not newest or row['at']>=newest['at'],'invalid_guard')
        if index%2==0:
            core.require(row['status']=='started','invalid_guard')
        else:
            core.require(row['status'] in SAFE_END|STOP_END and row['scope']==newest['scope']
                         and row['operator']==newest['operator'],'invalid_guard')
        newest = row
        core.require(row['scope']!=digest,'already_attempted')
    if newest:
        core.require(newest['status']!='started','interrupted_read')
        interval = 60 if newest['status'] in SAFE_END else 86400
        core.require(now-newest['at']>=interval,'cooldown')


@contextmanager
def reserve(folder, actor, report, *, clock=time.time):
    with journal(folder,actor,report,'eu-title',clock=clock):
        yield


@contextmanager
def journal(folder, actor, report, name, *, clock=time.time):
    """Single operator-owned journal. A reservation is durable before DNS or navigation."""
    core.require(name in ('eu-title','instagram','youtube'),'invalid_journal')
    import fcntl
    import stat
    core.require(folder and ledger.operator(actor),'guard_and_operator_required')
    folder = Path(folder)
    core.require(folder.is_absolute() and folder.resolve(strict=True)==folder,'unsafe_guard')
    private_directory(folder)
    directory = os.open(folder,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fd = os.open(name+'.jsonl',os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_APPEND|os.O_NONBLOCK,
                     0o600,dir_fd=directory)
    finally:
        os.close(directory)
    with os.fdopen(fd,'a+b') as log:
        info = os.fstat(fd)
        core.require(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==os.getuid()
                     and not info.st_mode & 0o077,'unsafe_guard')
        try:
            fcntl.flock(fd,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            raise core.Problem('busy') from None
        log.seek(0)
        scope = report['scope_digest']
        prior(log,scope,int(clock()))

        def record(status):
            row = dict(operator=actor,scope=scope,at=int(clock()),status=status)
            log.write((core.dumps(row)+'\n').encode('ascii'))
            log.flush()
            os.fsync(fd)

        record('started')
        try:
            yield
        finally:
            outcome = report['status']
            record(outcome if outcome in SAFE_END|STOP_END else 'host_error')
