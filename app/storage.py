"""Private local storage and whole-database snapshots for the CLI."""
from contextlib import closing
import os
from pathlib import Path
import sqlite3
import tempfile
import time

from core import Problem, require
import ledger
from handoff import freeze_copy


def private_directory(folder):
    require(not folder.is_symlink() and folder.is_dir(), 'private_state_required')
    metadata = folder.stat()
    require(metadata.st_uid == os.getuid() and not metadata.st_mode & 0o077,
            'private_state_required')


def database_path(folder, *, existing=False):
    if existing:
        require(folder.exists(), 'missing_database')
    else:
        folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    private_directory(folder)
    path = folder / 'local.sqlite'
    require(not path.is_symlink(), 'unsafe_database')
    if path.exists():
        metadata = path.stat()
        require(path.is_file() and metadata.st_nlink == 1 and metadata.st_uid == os.getuid()
                and not metadata.st_mode & 0o077, 'unsafe_database')
    else:
        require(not existing, 'missing_database')
    return path


def require_writable(path):
    require(all(p.stat().st_mode & 0o200 and os.access(p, os.W_OK)
                for p in (path, path.parent)), 'writable_database_required')


def open_existing(folder, *, readonly):
    """Open an existing task store without creating a schema or an empty file."""
    path = database_path(folder, existing=True).resolve(strict=True)
    if not readonly:
        require_writable(path)
    mode = 'ro' if readonly else 'rw'
    db = sqlite3.connect(path.as_uri()+'?mode='+mode, uri=True, timeout=3, factory=ledger.Connection)
    try:
        db.row_factory = sqlite3.Row
        db.execute('PRAGMA foreign_keys=ON')
        if readonly:
            db.execute('PRAGMA query_only=ON')
        return db
    except Exception:
        db.close()
        raise


def save_export(path, fmt, data):
    """Publish a complete private file on the same volume. No existing path is replaced."""
    require(path.suffix == '.'+fmt, 'export_extension')
    folder = path.parent
    private_directory(folder)
    require(folder.absolute() == folder.resolve(strict=True), 'unsafe_export_directory')
    require(not path.is_symlink() and not path.exists(), 'export_exists')
    with tempfile.TemporaryDirectory(dir=folder, prefix='.export-') as temp:
        source = Path(temp) / 'result'
        with source.open('xb') as output:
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
    src = database_path(source, existing=True)
    private_directory(destination)
    require(not any(destination.iterdir()), 'snapshot_not_empty')
    deadline = time.monotonic() + 10

    def progress(status, remaining, total):
        require(time.monotonic() < deadline, 'snapshot_timeout')

    # A staging file on the same filesystem lets link() fail if another writer
    # creates the destination. TemporaryDirectory also cleans up failed copies.
    with tempfile.TemporaryDirectory(dir=destination, prefix='.snapshot-') as tmp:
        copy = Path(tmp) / 'local.sqlite'
        uri = src.resolve(strict=True).as_uri() + '?mode=ro'
        with closing(sqlite3.connect(uri, uri=True, timeout=2)) as original, \
                closing(sqlite3.connect(copy.resolve().as_uri()+'?mode=rwc', uri=True)) as saved:
            original.backup(saved, pages=128, progress=progress, sleep=0.05)
            freeze_copy(saved)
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
