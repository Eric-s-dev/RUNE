"""Per-user plugin grants. Only the local CLI may replace or revoke them."""
import os
from pathlib import Path
import stat
import sys
import tempfile

import core
import ledger
import selection
import storage

FILE = 'plugin-grants.json'
FLAGS = ('allow_follow', 'allow_assess', 'allow_review', 'allow_export', 'allow_export_context')
BASES = ('import_basis', 'selection_basis')


def user_state():
    home = Path(os.environ.get('HOME', ''))
    core.require(home.is_absolute() and home.is_dir() and home.stat().st_mode & 0o222
                 and os.access(home, os.W_OK | os.X_OK), 'writable_home_required')
    base = Path(os.environ.get('XDG_DATA_HOME', ''))
    folder = (base if base.is_absolute() else home/'.local/share')/'rune'
    # Never follow redirects into an installation or disposable host storage.
    protected = [Path(__file__).resolve().parents[1]]
    for key in ('PLUGIN_DATA', 'CLAUDE_PLUGIN_DATA', 'CODEX_PLUGIN_DATA',
                'PLUGIN_ROOT', 'CLAUDE_PLUGIN_ROOT', 'CODEX_PLUGIN_ROOT'):
        if os.environ.get(key):
            protected.append(Path(os.environ[key]).resolve())
    target = folder.resolve()
    core.require(all(target != p and p not in target.parents for p in protected),
                 'unsafe_user_state')
    core.require(not folder.is_symlink(), 'private_state_required')
    if folder.exists():
        storage.private_directory(folder)
    return folder


def validate(data):
    if isinstance(data,dict) and 'allow_follow' not in data:
        data = dict(data,allow_follow=False)
    if isinstance(data,dict) and 'allow_assess' not in data:
        data = dict(data,allow_assess=False)
    core.require(isinstance(data, dict) and set(data) == {*FLAGS, *BASES, 'operator'},
                 'invalid_grants')
    for key in FLAGS:
        core.require(type(data[key]) is bool, 'invalid_grants')
    core.require(not data['allow_export_context'] or data['allow_export'], 'allow_export_required')
    for key in BASES:
        if data[key] != '':
            selection.excerpt(data[key], 240)
    core.require(not data['import_basis'].startswith('-'), 'invalid_import_basis')
    ledger.operator(data['operator'])
    return data


def load(folder):
    path = folder/FILE
    try:
        # Reject dangling links as well as links to otherwise valid grants.
        meta = path.lstat()
    except FileNotFoundError:
        return {}
    try:
        core.require(stat.S_ISREG(meta.st_mode))
        with open(path, 'rb', opener=lambda p, flags: os.open(p, flags | os.O_NOFOLLOW | os.O_NONBLOCK)) as f:
            info = os.fstat(f.fileno())
            core.require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                         and info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o600)
            raw = f.read(4097)
        core.require(len(raw) <= 4096)
        return validate(core.decode(raw.decode('utf-8')))
    except (OSError, ValueError):
        raise core.Problem('invalid_grants') from None


def plugin_options(folder):
    try:
        return dict(allow_create=True, **load(folder))
    except (OSError, core.Problem):
        print('Unsafe or invalid plugin grants. Read-only mode. Run python3 -I -S -B run.py '
              'grant revoke in the plugin directory and reconnect.', file=sys.stderr)
        return dict(allow_create=False)


def configure(folder, args):
    path = folder/FILE
    if args.operation == 'show':
        return load(folder)
    if args.operation == 'revoke':
        path.unlink(missing_ok=True)
        return dict(reconnect=True, revoked=True)
    data = validate({key: getattr(args, key) for key in (*FLAGS, *BASES, 'operator')})
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    storage.private_directory(folder)
    with tempfile.TemporaryDirectory(dir=folder, prefix='.grant-') as stage:
        candidate = Path(stage)/FILE
        with candidate.open('xb') as f:
            os.fchmod(f.fileno(), 0o600)
            f.write(core.dumps(data).encode('utf-8'))
            f.flush()
            os.fsync(f.fileno())
        os.replace(candidate, path)
    return dict(reconnect=True, replaced=True)
