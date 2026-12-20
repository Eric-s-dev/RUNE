"""Windows files. Inspect reparse tags, owner, DACL and links by handle."""
from contextlib import contextmanager, ExitStack
import ctypes as c
from ctypes.wintypes import BOOL, DWORD, HANDLE, LPCWSTR
from functools import lru_cache
import msvcrt
import os
from pathlib import Path
import sqlite3

from core import Problem, require
from portable import allowed_tag, private_acl, retry, same_directory, win_path

kernel = c.WinDLL('kernel32', use_last_error=True)
security = c.WinDLL('advapi32', use_last_error=True)
P = c.c_void_p
OUT = c.POINTER(P)
DOUT = c.POINTER(DWORD)


def api(lib, name, result, *args):
    fn = getattr(lib, name)
    fn.argtypes, fn.restype = args, result
    return fn


process = api(kernel, 'GetCurrentProcess', HANDLE)
close = api(kernel, 'CloseHandle', BOOL, HANDLE)
free = api(kernel, 'LocalFree', P, P)
token = api(security, 'OpenProcessToken', BOOL, HANDLE, DWORD, OUT)
query = api(security, 'GetTokenInformation', BOOL, HANDLE, DWORD, P, DWORD, DOUT)
string_sid = api(security, 'ConvertSidToStringSidW', BOOL, P, OUT)
descriptor = api(security, 'ConvertStringSecurityDescriptorToSecurityDescriptorW',
                 BOOL, LPCWSTR, DWORD, OUT, DOUT)
acl = api(security, 'GetSecurityInfo', DWORD, HANDLE, DWORD, DWORD, OUT, OUT, OUT, OUT, OUT)
ace = api(security, 'GetAce', BOOL, P, DWORD, OUT)
make_directory = api(kernel, 'CreateDirectoryW', BOOL, LPCWSTR, P)
open_handle = api(kernel, 'CreateFileW', HANDLE, LPCWSTR, DWORD, DWORD, P, DWORD, DWORD, HANDLE)
info = api(kernel, 'GetFileInformationByHandle', BOOL, HANDLE, P)
file_type = api(kernel, 'GetFileType', DWORD, HANDLE)
tag_info = api(kernel, 'GetFileInformationByHandleEx', BOOL, HANDLE, DWORD, P, DWORD)
final_name = api(kernel, 'GetFinalPathNameByHandleW', DWORD, HANDLE, c.c_wchar_p, DWORD, DWORD)
long_name = api(kernel, 'GetLongPathNameW', DWORD, LPCWSTR, c.c_wchar_p, DWORD)
volume = api(kernel, 'GetVolumeInformationW', BOOL, LPCWSTR, P, DWORD, DOUT, DOUT, DOUT, P, DWORD)
drive_type = api(kernel, 'GetDriveTypeW', DWORD, LPCWSTR)
peek = api(kernel, 'PeekNamedPipe', BOOL, HANDLE, P, DWORD, DOUT, DOUT, DOUT)

READ_CONTROL = 0x20000
ATTRIBUTES = 0x80
READ, WRITE = 0x80000000, 0x40000000
OPEN_REPARSE = 0x00200000
BACKUP_SEMANTICS = 0x02000000
CREATE_NEW, OPEN_EXISTING, OPEN_ALWAYS = 1, 3, 4


class Attributes(c.Structure):
    _fields_ = [('length', DWORD), ('descriptor', P), ('inherit', BOOL)]


class FileInfo(c.Structure):
    _fields_ = [('attributes', DWORD), ('times', DWORD*6), ('serial', DWORD),
                ('size', DWORD*2), ('links', DWORD), ('index', DWORD*2)]


def check(ok):
    if not ok:
        raise c.WinError(c.get_last_error())


def sid(ptr):
    result = P()
    check(string_sid(ptr, c.byref(result)))
    try:
        return c.wstring_at(result)
    finally:
        free(result)


@lru_cache(maxsize=1)
def current_user():
    handle, size = P(), DWORD()
    check(token(process(), 8, c.byref(handle)))
    try:
        query(handle, 1, None, 0, c.byref(size))
        data = c.create_string_buffer(size.value)
        check(query(handle, 1, data, size, c.byref(size)))
        return sid(P.from_buffer(data))
    finally:
        close(handle)


@contextmanager
def protection(folder):
    # Explicit protected DACL at creation, including inheritable permissions for
    # SQLite's own transient journal files. Never rely on the parent default.
    flags = 'OICI' if folder else ''
    grants = ''.join(f'(A;{flags};FA;;;{who})' for who in (current_user(), 'SY', 'BA'))
    sd = P()
    check(descriptor('D:P'+grants, 1, c.byref(sd), None))
    try:
        yield c.byref(Attributes(c.sizeof(Attributes), sd, False))
    finally:
        free(sd)


def permissions(handle, code, folder):
    owner, dacl, sd = P(), P(), P()
    # SE_FILE_OBJECT, OWNER_SECURITY_INFORMATION | DACL_SECURITY_INFORMATION
    status = acl(handle, 1, 5, c.byref(owner), None, c.byref(dacl), None, c.byref(sd))
    require(not status, code)
    try:
        require(owner and dacl, code)
        grants, children = [], []
        count = c.c_ushort.from_address(dacl.value+4).value
        for i in range(count):
            entry = P()
            check(ace(dacl, i, c.byref(entry)))
            kind, flags = (c.c_ubyte*2).from_address(entry.value)
            if kind == 1:  # ACCESS_DENIED_ACE cannot grant rights.
                continue
            # Reject unknown/object/callback grants and unsafe inherit-only ACEs.
            require(kind == 0, code)
            who = sid(entry.value+8)
            grants.append(who)
            if flags & 3 == 3 and not flags & 4:
                children.append(who)
        user = current_user()
        require(private_acl(user, sid(owner), grants), code)
        require(not folder or user in children, code)
    finally:
        free(sd)


def regular_path(path):
    require(win_path(Path(path)), 'unsafe_windows_path')
    path = Path(os.path.abspath(path))
    require(win_path(path), 'unsafe_windows_path')
    return path


def local(path):
    path = regular_path(path)
    require(len(path.drive) == 2 and drive_type(path.anchor) in (2, 3, 6), 'local_drive_required')
    flags = DWORD()
    check(volume(path.anchor, None, 0, None, None, c.byref(flags), None, 0))
    require(flags.value & 8, 'persistent_acl_required')
    return path


def verify_directory(handle, path):
    buf = c.create_unicode_buffer(32768)
    require(0 < final_name(handle, buf, len(buf), 0) < len(buf), 'redirected_directory')
    actual = buf.value
    expected = str(path)
    if '~' in expected:  # Expand 8.3 names without resolving junctions.
        require(0 < long_name(expected, buf, len(buf)) < len(buf), 'redirected_directory')
        expected = buf.value
    require(same_directory(expected,actual), 'redirected_directory')


def obtain(path, code, *, folder=False, private=True, access=0, disposition=OPEN_EXISTING,
           sa=None, share=3, state=True, verify_path=True):
    rights = ATTRIBUTES | access | (READ_CONTROL if private else 0)
    flags = OPEN_REPARSE | (BACKUP_SEMANTICS if folder else 0)
    # SHARE_READ | SHARE_WRITE, never SHARE_DELETE. The object cannot be
    # replaced between inspection and the path-based SQLite open.
    h = open_handle(str(path), rights, share, sa, disposition, flags, None)
    if h == P(-1).value:
        raise c.WinError(c.get_last_error())
    try:
        meta = FileInfo()
        check(info(h, c.byref(meta)))
        require(file_type(h) == 1 and bool(meta.attributes & 16) == folder, code)
        if meta.attributes & 0x400:
            pair = (DWORD*2)()  # FileAttributeTagInfo
            check(tag_info(h, 9, pair, c.sizeof(pair)))
            tag = pair[1]
            require(tag and allowed_tag(tag,False), code)
            require(allowed_tag(tag,state), 'cloud_state')
        require(folder or meta.links == 1, code)
        if folder and verify_path:
            verify_directory(h,path)
        if private:
            permissions(h, code, folder)
        return h
    except BaseException:
        close(h)
        raise


@contextmanager
def directory(path, create=False, private=True, input_only=False):
    require(not input_only or not (create or private), 'unsafe_windows_path')
    path = regular_path(path) if input_only else local(path)
    if private:
        for name in ('OneDrive','OneDriveCommercial','OneDriveConsumer'):
            root = Path(os.environ.get(name,''))
            require(not root.is_absolute() or root != path and root not in path.parents, 'cloud_state')
    with ExitStack() as stack:
        for parent in [*reversed(path.parents), path]:
            if parent == Path(path.anchor) and parent != path:
                continue
            def pin():
                return obtain(parent, 'private_state_required', folder=True, state=private,
                              private=private and parent == path, verify_path=not input_only)
            try:
                h = pin()
            except FileNotFoundError:
                if not create:
                    raise
                try:
                    with protection(True) as sa:
                        check(make_directory(str(parent), sa))
                except FileExistsError:
                    pass
                h = pin()
            stack.callback(close, h)
        yield path


@contextmanager
def checked(path, code, new=False):
    with directory(path.parent) as folder:
        path = folder/path.name
        if new:
            with protection(False) as sa:
                handle = obtain(path, code, disposition=OPEN_ALWAYS, sa=sa)
        else:
            handle = obtain(path, code)
        try:
            yield path
        finally:
            close(handle)


def database(path, mode, **kwargs):
    with checked(path, 'unsafe_database', mode == 'rwc') as pinned:
        for suffix in ('-journal', '-wal', '-shm'):
            try:
                close(obtain(str(pinned)+suffix, 'unsafe_database'))
            except FileNotFoundError:
                pass
        return sqlite3.connect(pinned.as_uri()+'?mode='+mode, uri=True, **kwargs)


def stream(path, mode, code, private=True, sheet=False):
    input_only = sheet and not private and mode == 'rb'
    require(private or mode == 'rb', code)
    path = regular_path(path) if input_only else local(path)
    access, disposition, flags = {
        'rb': (READ, OPEN_EXISTING, os.O_RDONLY),
        'wb': (WRITE, CREATE_NEW, os.O_WRONLY),
        'a+b': (READ|WRITE, OPEN_ALWAYS, os.O_RDWR|os.O_APPEND),
    }[mode]
    state = private and not sheet
    with directory(path.parent, private=state, input_only=input_only):
        with protection(False) as sa:
            handle = retry(obtain, path, code, private=private, state=state, access=access,
                           disposition=disposition, sa=sa if mode != 'rb' else None,
                           share=3 if private else 1)
        try:
            fd = msvcrt.open_osfhandle(handle, flags|os.O_BINARY)
        except BaseException:
            close(handle)
            raise
        try:
            return os.fdopen(fd, mode)
        except BaseException:
            os.close(fd)
            raise


def console(fd):
    # The CRT also marks character devices such as NUL as TTYs.
    mode = api(kernel, 'GetConsoleMode', BOOL, HANDLE, DOUT)
    return bool(mode(msvcrt.get_osfhandle(fd), c.byref(DWORD())))


def downloads():
    # FOLDERID_Downloads follows the user's chosen location. No KF_FLAG_CREATE.
    from uuid import UUID
    folder = UUID('374DE290-123F-4565-9164-39C4925E467B')
    known = api(c.WinDLL('shell32'), 'SHGetKnownFolderPath', c.c_long, P, DWORD, HANDLE, OUT)
    release = api(c.WinDLL('ole32'), 'CoTaskMemFree', None, P)
    result = P()
    try:
        if known(c.create_string_buffer(folder.bytes_le), 0, None, c.byref(result)) or not result:
            return None
        path = Path(c.wstring_at(result))
        if path.is_absolute() and len(path.drive) == 2 and drive_type(path.anchor) in (2, 3, 6):
            return path
    finally:
        release(result)


def system_root():
    get_root = api(kernel, 'GetSystemWindowsDirectoryW', DWORD, c.c_wchar_p, DWORD)
    buf = c.create_unicode_buffer(32768)
    check(0 < get_root(buf, len(buf)) < len(buf))
    return buf.value


def is_pipe(fd):
    return file_type(msvcrt.get_osfhandle(fd)) == 3  # FILE_TYPE_PIPE


def pipe_ready(stream, timeout):
    import time
    h = msvcrt.get_osfhandle(stream.fileno())
    deadline = time.monotonic() + timeout
    left = DWORD()
    while time.monotonic() < deadline:
        if not peek(h, None, 0, None, c.byref(left), None):
            if c.get_last_error() == 109:  # EOF
                return True
            check(False)
        if left.value:
            return True
        time.sleep(.005)
    return False


def writable(path):
    # The DOS read-only flag alone says nothing about a directory's ACL.
    try:
        with directory(path.parent):
            close(obtain(path.parent, 'private_state_required', folder=True, access=2))  # FILE_ADD_FILE
            close(obtain(path, 'unsafe_database', access=WRITE))
        return True
    except OSError:
        return False
