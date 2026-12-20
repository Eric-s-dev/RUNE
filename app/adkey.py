"""One private key per local store. The database remembers only its checksum."""
import hashlib
import hmac
import os
from pathlib import Path
import secrets
import portable

import core
import ledger

NAME = 'ad.key'


def digest(key, *parts):
    return hmac.new(key,core.dumps(parts).encode(),'sha256').hexdigest()


def read(folder, *, create=False):
    path = folder / NAME
    try:
        if create:
            try:
                with portable.new_file(path) as f:
                    f.write(secrets.token_bytes(32))
                    f.flush()
                    os.fsync(f.fileno())
            except FileExistsError:
                pass
        with portable.secret(path, 'unsafe_ad_key') as f:
            value = f.read(33)
            core.require(len(value)==32,'unsafe_ad_key')
            return value
    except OSError:
        raise core.Problem('missing_ad_key') from None


def checksum(key):
    return hashlib.sha256(key).hexdigest()


def get(db, *, create=True):
    known = ledger.exists(db,'ad_key_check')
    if db.path:
        # Pre-key stores can still join explicit IDs. A registered key is always required.
        if not create and not known and not (Path(db.path).parent/NAME).exists():
            return None
        secret = read(Path(db.path).parent,create=create and not known)
    else:
        if not hasattr(db,'ad_secret'):
            db.ad_secret = secrets.token_bytes(32)
        secret = db.ad_secret
    if known:
        verify(db,secret)
    return secret


def verify(db,secret):
    core.require(db.execute('SELECT 1 FROM ad_key_check WHERE checksum=?',
                            (checksum(secret),)).fetchone(),'missing_ad_key')


def bind(db,expected):
    secret = get(db,create=False)
    core.require(secret and checksum(secret)==expected,'missing_ad_key')
    if not ledger.exists(db,'ad_key_check'):
        db.execute('CREATE TABLE ad_key_check(checksum TEXT PRIMARY KEY)')
        db.execute('INSERT INTO ad_key_check VALUES(?)',(expected,))


def backup(saved,source,destination):
    known = ledger.exists(saved,'ad_key_check')
    if known or (source/NAME).exists():
        secret = read(source)
        if known:
            verify(saved,secret)
        with portable.new_file(destination/NAME) as f:
            f.write(secret)
