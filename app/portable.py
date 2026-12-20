"""OS boundary for the offline tools. Keep Unix modes and lock semantics intact."""
from contextlib import contextmanager, nullcontext
import os
from pathlib import Path, PureWindowsPath
import re
import shlex
import stat
import sys
import time

WINDOWS = os.name == 'nt'


def private_acl(user, owner, grants):
    trusted = {user, 'S-1-5-18', 'S-1-5-32-544'}
    return owner in trusted and user in grants and all(sid in trusted for sid in grants)


def win_component(name):
    stem = name.partition('.')[0].rstrip(' ')
    return bool(name and not name.endswith((' ', '.')) and
                not re.search(r'[<>:"/\\|?*\x00-\x1f]', name) and
                not re.fullmatch(r'CON|PRN|AUX|NUL|CONIN\$|CONOUT\$|(?:COM|LPT)[1-9¹²³]', stem, re.I))


def win_path(path):
    if path.drive and not path.is_absolute() or path.root and not path.drive:
        return False
    if path.drive.startswith('\\\\'):
        unc = path.drive[2:].split('\\')
        if (len(unc) != 2 or not all(map(win_component,unc))
                or unc[1].lower() in ('pipe','mailslot')):
            return False
    elif path.drive and not re.fullmatch('[A-Za-z]:',path.drive):
        return False
    return all(part == '..' or win_component(part) for part in path.parts[bool(path.anchor):])


def allowed_tag(tag, state):
    # Name surrogates include mount points, junctions and symbolic links.
    if tag & 0x20000000:
        return False
    cloud = tag & 0xFFFF0FFF == 0x9000001A or tag == 0x80000015
    return not (state and cloud)


def same_directory(expected, actual):
    return PureWindowsPath(expected) == PureWindowsPath(actual.removeprefix('\\\\?\\'))


def powershell(argv):
    return '& ' + ' '.join("'" + arg.replace("'", "''") + "'" for arg in argv)


def command(argv):
    return powershell([sys.executable, *argv[1:]]) if WINDOWS else shlex.join(argv)


def retry(operation, *args, **kwargs):
    for attempt in range(5):
        try:
            return operation(*args, **kwargs)
        except OSError as exc:
            if not WINDOWS or attempt == 4 or getattr(exc, 'winerror', None) not in (5, 32, 33):
                raise
            time.sleep(0.025 * (attempt+1))


def mkdir(folder):
    if WINDOWS:
        import winfiles
        with winfiles.directory(folder, create=True):
            return
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)


def directory(folder):
    if WINDOWS:
        import winfiles
        return winfiles.directory(folder)
    return nullcontext()


def private_directory(folder):
    from core import require
    if WINDOWS:
        with directory(folder):
            return
    require(not folder.is_symlink() and folder.is_dir(), 'private_state_required')
    metadata = folder.stat()
    require(metadata.st_uid == os.getuid() and not metadata.st_mode & 0o077,
            'private_state_required')


def private_file(path, code):
    from core import require
    if WINDOWS:
        import winfiles
        with winfiles.checked(path, code):
            return
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid()
            and not info.st_mode & 0o077, code)


def database(path, mode, **kwargs):
    import sqlite3
    if WINDOWS and mode != 'memory':
        import winfiles
        return winfiles.database(Path(path), mode, **kwargs)
    memory = mode == 'memory'
    target = ':memory:' if memory else Path(path).resolve().as_uri()+'?mode='+mode
    return sqlite3.connect(target, uri=not memory, **kwargs)


def new_file(path, exact=False, *, sheet=False):
    if WINDOWS:
        import winfiles
        return winfiles.stream(path, 'wb', 'unsafe_output', sheet=sheet)
    f = os.fdopen(os.open(path, os.O_WRONLY|os.O_CREAT|os.O_EXCL, 0o600), 'wb')
    if exact:
        try:
            os.fchmod(f.fileno(), 0o600)
        except BaseException:
            f.close()
            raise
    return f


@contextmanager
def secret(path, code):
    from core import require
    if WINDOWS:
        import winfiles
        with winfiles.stream(path, 'rb', code) as f:
            yield f
        return
    with os.fdopen(os.open(path, os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK), 'rb') as f:
        info = os.fstat(f.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
                and info.st_nlink == 1 and stat.S_IMODE(info.st_mode) == 0o600, code)
        yield f


def lock_file(path, journal=False):
    if WINDOWS:
        import winfiles
        return winfiles.stream(path, 'a+b', 'unsafe_guard')
    flags = os.O_RDWR|os.O_CREAT|os.O_NOFOLLOW|os.O_NONBLOCK
    if not journal:
        return os.fdopen(os.open(path, flags, 0o600), 'rb')
    parent = os.open(path.parent, os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        fd = os.open(path.name, flags|os.O_APPEND, 0o600, dir_fd=parent)
    finally:
        os.close(parent)
    return os.fdopen(fd, 'a+b')


def lock(file, journal=False):
    if WINDOWS:
        import msvcrt
        # Windows byte locks block reads. Keep the desk mutex well beyond
        # EOF, at the same offset for every process, without growing the file.
        file.seek(0 if journal else 1 << 30)
        try:
            msvcrt.locking(file.fileno(), msvcrt.LK_NBLCK, 1)
        except PermissionError:
            raise BlockingIOError from None
        return
    import fcntl
    from core import require
    if journal:
        info = os.fstat(file.fileno())
        require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_uid == os.getuid()
                and not info.st_mode & 0o077, 'unsafe_guard')
    fcntl.flock(file.fileno(), fcntl.LOCK_EX|fcntl.LOCK_NB)


def local_data(env):
    from core import require
    base = Path(env.get('LOCALAPPDATA', ''))
    require(base.is_absolute() and base.is_dir(), 'local_app_data_required')
    if WINDOWS:
        import winfiles
        # Even an empty plugin workspace must see the intended user directory.
        with winfiles.directory(base,private=False):
            pass
    return base/'rune'


def state_folder():
    from core import require
    if WINDOWS:
        return local_data(os.environ)
    home = Path(os.environ.get('HOME', ''))
    require(home.is_absolute() and home.is_dir() and home.stat().st_mode & 0o222
            and os.access(home, os.W_OK | os.X_OK), 'writable_home_required')
    base = Path(os.environ.get('XDG_DATA_HOME', ''))
    return (base if base.is_absolute() else home/'.local/share')/'rune'


@contextmanager
def stage(folder, prefix):
    import tempfile
    if not WINDOWS:
        with tempfile.TemporaryDirectory(dir=folder, prefix=prefix) as tmp:
            yield Path(tmp)
        return
    import secrets
    import winfiles
    with directory(folder) as base:
        tmp = base/(prefix+secrets.token_hex(12))
        with winfiles.protection(True) as sa:
            winfiles.check(winfiles.make_directory(str(tmp), sa))
        try:
            with directory(tmp):
                yield tmp
        finally:
            for entry in tmp.iterdir():
                retry(entry.unlink)
            retry(tmp.rmdir)


def input_file(path):
    if WINDOWS:
        import winfiles
        return winfiles.stream(path, 'rb', 'expected_regular_file', private=False,
                               sheet=path.suffix.lower() in ('.xlsx','.xls','.csv','.tsv'))
    from core import require
    require(path.is_file() and not path.is_symlink(), 'expected_regular_file')
    return path.open('rb')


def check_target(path):
    if WINDOWS:
        import winfiles
        winfiles.local(path)


def failure(exc, *, sheet=False):
    if getattr(exc, 'winerror', None) in (32, 33):
        return 'sheet_busy' if sheet else 'storage_busy'
    return 'invalid_input_or_storage'


def console(stream):
    if not WINDOWS:
        return stream.isatty()
    import winfiles
    try:
        return winfiles.console(stream.fileno())
    except (OSError,ValueError):
        return False


def stdio():
    if WINDOWS:
        for stream in (sys.stdin, sys.stdout, sys.stderr):
            if hasattr(stream, 'reconfigure') and not console(stream):
                stream.reconfigure(encoding='utf-8', newline=None if stream is sys.stdin else '\n')


def child_env(folder=None):
    env = {}
    if folder is not None:
        env.update(HOME=str(folder), TMPDIR=str(folder), LANG='en_US.UTF-8', PATH='/usr/bin:/bin')
    if WINDOWS:
        import winfiles
        root = winfiles.system_root()
        env.update(SYSTEMROOT=root, PATH=str(Path(root)/'System32'))
        if folder is not None:
            env.update({k:str(folder) for k in ('USERPROFILE','TEMP','TMP','LOCALAPPDATA')})
    return env


def disconnected(error, stream):
    import errno
    if isinstance(error, BrokenPipeError):
        return True
    if WINDOWS and error.errno == errno.EINVAL:
        import winfiles
        return winfiles.is_pipe(stream.fileno())
    return False


def pipe_ready(stream, timeout):
    if not WINDOWS:
        import select
        return bool(select.select([stream], [], [], timeout)[0])
    import winfiles
    return winfiles.pipe_ready(stream, timeout)


def bind(listener):
    if WINDOWS:
        import socket
        listener.allow_reuse_address = False
        listener.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)


def open_browser(address):
    import subprocess
    try:
        if WINDOWS:
            os.startfile(address)
            return True
        return subprocess.run(['/usr/bin/osascript','-'],input='open location "'+address+'"\n',
                              text=True,capture_output=True,timeout=10).returncode==0
    except (OSError,subprocess.TimeoutExpired):
        return False


def download_folder():
    """Return the directory to inspect and its spelling in the save field."""
    if WINDOWS:
        import winfiles
        folder = winfiles.downloads()
        return (folder, folder) if folder else None
    try:
        home = Path.home()
    except RuntimeError:
        return None
    if (home/'Downloads').is_dir():
        return home/'Downloads', Path('~/Downloads')
    return home, Path('~')


def output_location(path):
    return path.is_absolute() or (len(path.parts) > 1 and path.parts[0] == '~')


def expand_output(value):
    from core import Problem
    try:
        path = Path(value).expanduser()
    except RuntimeError:
        raise Problem('missing_directory') from None
    check_target(path)
    return path


def writable(path):
    if WINDOWS:
        import winfiles
        return winfiles.writable(path)
    return all(p.stat().st_mode & 0o200 and os.access(p, os.W_OK)
               for p in (path, path.parent))


def require_new_sheet(path):
    import core
    from core import require
    if WINDOWS and path.is_file() and not path.is_symlink():
        try:
            with input_file(path):
                pass
        except OSError as error:
            if failure(error, sheet=True)=='sheet_busy':
                raise core.Problem('sheet_busy') from None
    require(not path.is_symlink() and not path.exists(),'export_exists')
