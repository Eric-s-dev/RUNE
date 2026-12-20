"""Per-user plugin grants. Only the local CLI may replace or revoke them."""
import os
from pathlib import Path
import stat
import sys

import core
import ledger
import selection
import storage
import portable

FILE = 'plugin-grants.json'
FLAGS = ('allow_follow', 'allow_assess', 'allow_review', 'allow_export', 'allow_export_context')
BASES = ('import_basis', 'selection_basis')


def user_state():
    folder = portable.state_folder()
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
        with portable.secret(path, 'invalid_grants') as f:
            raw = f.read(4097)
        core.require(len(raw) <= 4096)
        return validate(core.decode(raw.decode('utf-8')))
    except (OSError, ValueError):
        raise core.Problem('invalid_grants') from None


def plugin_options(folder):
    try:
        return dict(allow_create=True, **load(folder))
    except (OSError, core.Problem):
        revoke = portable.command(['python3','-I','-S','-B','run.py','grant','revoke'])
        print('Unsafe or invalid plugin grants. Read-only mode. Run '+revoke+
              ' in the plugin directory and reconnect.', file=sys.stderr)
        return dict(allow_create=False)


def configure(folder, args):
    path = folder/FILE
    if args.operation == 'show':
        return load(folder)
    if args.operation == 'revoke':
        if folder.exists():
            with portable.directory(folder):
                portable.retry(path.unlink, missing_ok=True)
        return dict(reconnect=True, revoked=True)
    data = validate({key: getattr(args, key) for key in (*FLAGS, *BASES, 'operator')})
    portable.mkdir(folder)
    storage.private_directory(folder)
    with portable.stage(folder, prefix='.grant-') as stage:
        candidate = Path(stage)/FILE
        with portable.new_file(candidate, exact=True) as f:
            f.write(core.dumps(data).encode('utf-8'))
            f.flush()
            os.fsync(f.fileno())
        portable.retry(os.replace, candidate, path)
    return dict(reconnect=True, replaced=True)
