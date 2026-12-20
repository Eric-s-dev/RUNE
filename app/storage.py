"""Private local storage and whole-database snapshots for the CLI."""
from contextlib import closing
from functools import partial
import os
from pathlib import Path
import sqlite3
import time

from core import Problem, require
import ledger
import portable
from portable import private_directory
from handoff import freeze_copy


def database_path(folder, *, existing=False):
    try:
        if not existing:
            portable.mkdir(folder)
        elif not portable.WINDOWS:
            require(folder.exists(), 'missing_database')
        private_directory(folder)
    except FileNotFoundError:
        if existing and portable.WINDOWS:
            raise Problem('missing_database') from None
        raise
    except PermissionError as error:
        if getattr(error, 'winerror', None) == 5:  # ERROR_ACCESS_DENIED
            raise Problem('private_state_required') from None
        raise
    path = folder / 'local.sqlite'
    require(not path.is_symlink(), 'unsafe_database')
    if path.exists():
        portable.private_file(path, 'unsafe_database')
    else:
        require(not existing, 'missing_database')
    return path


def require_writable(path):
    require(portable.writable(path), 'writable_database_required')


def _recover(db):
    # Only a failed read on a mode=ro connection can get here. SQLite decides
    # whether the journal is hot and obtains its own exclusive recovery lock.
    path = Path(db.path)
    journal = path.with_name(path.name+'-journal')
    if not journal.exists():
        return  # Another reader may already have completed recovery.
    try:
        require(database_path(path.parent,existing=True)==path)
        db.check_store()
        require_writable(path)
        portable.private_file(journal, 'database_recovery_required')
        with closing(portable.database(path, 'rw', timeout=3)) as repair:
            repair.execute('PRAGMA query_only=ON')
            db.check_store()
            repair.execute('SELECT count(*) FROM sqlite_master').fetchone()
    except (OSError,Problem,sqlite3.Error):
        db.check_store()
        raise Problem('database_recovery_required') from None


def open_existing(folder, *, readonly):
    """Open an existing task store without creating a schema or an empty file."""
    path = database_path(folder, existing=True)
    if not portable.WINDOWS:
        path = path.resolve(strict=True)
    if not readonly:
        require_writable(path)
    mode = 'ro' if readonly else 'rw'
    journal = path.with_name(path.name+'-journal')
    db = None
    try:
        factory = ledger.Connection
        if readonly:
            factory = partial(factory, readonly_path=path, recover=_recover)
        db = portable.database(path, mode, timeout=3, factory=factory)
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        if readonly:
            db.execute('PRAGMA query_only=ON')
            if journal.is_file():
                # Force the first schema read inside the same error boundary as
                # connect and PRAGMA setup. SQLite alone decides if rollback is due.
                db.execute('SELECT count(*) FROM sqlite_master').fetchone()
        return db
    except Exception as error:
        if db is not None:
            db.close()
        if (readonly and isinstance(error,(sqlite3.OperationalError,PermissionError))
                and journal.is_file() and not portable.writable(path)):
            raise Problem('database_recovery_required') from None
        raise


def save_export(path, fmt, data):
    """Publish a complete private file on the same volume. No existing path is replaced."""
    require(path.suffix == '.'+fmt, 'export_extension')
    require(not path.parent.is_symlink(), 'private_state_required')
    folder = path.parent if portable.WINDOWS else path.parent.resolve(strict=True)
    private_directory(folder)
    path = folder / path.name
    portable.check_target(path)
    require(not path.is_symlink() and not path.exists(), 'export_exists')
    with portable.stage(folder, prefix='.export-') as temp:
        source = Path(temp) / 'result'
        with portable.new_file(source) as output:
            output.write(data)
            output.flush()
            os.fsync(output.fileno())
        source.chmod(0o600)
        try:
            os.link(source, path)
        except FileExistsError:
            raise Problem('export_exists') from None


def snapshot(source, destination):
    """Keep the original intact. Publish the checked copy without replacing a file."""
    database_path(source, existing=True)
    private_directory(destination)
    require(not any(destination.iterdir()), 'snapshot_not_empty')
    deadline = time.monotonic() + 10

    def progress(status, remaining, total):
        require(time.monotonic() < deadline, 'snapshot_timeout')

    # A staging file on the same filesystem lets link() fail if another writer
    # creates the destination. TemporaryDirectory also cleans up failed copies.
    with portable.stage(destination, prefix='.snapshot-') as tmp:
        copy = Path(tmp) / 'local.sqlite'
        with closing(open_existing(source,readonly=True)) as original, \
                closing(portable.database(copy, 'rwc')) as saved:
            original.execute("SELECT count(*) FROM sqlite_master").fetchone()
            original.backup(saved, pages=128, progress=progress, sleep=0.05)
            freeze_copy(saved)
            import adkey
            adkey.backup(saved,source,destination)
            require(saved.execute('PRAGMA quick_check').fetchall() == [('ok',)]
                    and saved.execute('PRAGMA foreign_key_check').fetchone() is None,
                    'snapshot_check_failed')
            counts = dict(tasks=saved.execute('SELECT count(*) FROM tasks').fetchone()[0],
                          items=saved.execute('SELECT count(*) FROM leads').fetchone()[0],
                          reviews=saved.execute('SELECT count(*) FROM history').fetchone()[0])
        copy.chmod(0o600)
        try:
            os.link(copy, destination / 'local.sqlite')
        except FileExistsError:
            raise Problem('snapshot_not_empty') from None
    return counts
