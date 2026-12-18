"""Optional macOS probe for an explicitly selected, trusted installed host. No model turn."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import select
import shutil
import signal
import socket
import subprocess
import sys
import tempfile
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tests'))
import probe_fixtures

PY = Path(sys.executable).resolve()
SANDBOX = '/usr/bin/sandbox-exec'

# One private writable work area, read-only system libraries and the selected program.
PROFILE = r"""
(version 1)
(deny default)
(import "dyld-support.sb")
(allow file-read-metadata file-test-existence
  (path-ancestors (param "PY")) (path-ancestors (param "WORK"))
  (path-ancestors (param "HOST")) (literal "/etc") (literal "/tmp") (literal "/var"))
(allow process-fork sysctl-read)
(allow signal (target self))
(allow process-exec (literal (param "PYAPP")) (literal (param "HOST")) (literal (param "PY")))
(allow file-read* file-test-existence file-map-executable
  (subpath "/System/Library") (subpath "/usr/lib") (subpath "/usr/share")
  (subpath "/private/var/db/timezone") (literal "/private/etc/localtime")
  (literal "/dev/null") (literal "/dev/random") (literal "/dev/urandom")
  (subpath (param "FRAMEWORK")) (literal (param "HOST"))
  (subpath (param "BUNDLE")) (subpath (param "WORK")))
(allow file-write* (subpath (param "WORK")) (literal "/dev/null"))
(deny network*)
"""

GUARD = r"""
import errno, os, socket, sys
from pathlib import Path

def must_fail(op):
    try:
        op()
    except OSError as e:
        if e.errno in (errno.EPERM, errno.EACCES):
            return
    raise RuntimeError("guard_failed")

marker = Path(sys.argv[1])
must_fail(marker.read_bytes)
must_fail(lambda: marker.open('ab'))
def bind():
    with socket.socket() as s:
        s.bind(('127.0.0.1', 0))
def connect():
    with socket.socket() as s:
        s.connect(('127.0.0.1', int(sys.argv[2])))
must_fail(bind)
must_fail(connect)
inside = Path('control')
inside.write_bytes(b'ok')
assert inside.read_bytes() == b'ok'
print("isolated")
"""

PREVIEW_WARNING = 'RUNE: untested configuration preview\n'


class Blocked(Exception):
    pass


def require(condition, code):
    if not condition:
        raise Blocked(code)


NATIVE = {'codex': ('codex','2DC432GLL2'),
          'claude': ('com.anthropic.claude-code','Q6L2SF6YDW')}


def claude_layout(home, entry):
    versions = home / '.local/share/claude/versions'
    if entry.parent == versions and re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+', entry.name):
        return True
    # The version entry in recent distributions is a link to an app bundle.
    try:
        parts = entry.relative_to(versions/'bundles').parts
    except ValueError:
        return False
    return (len(parts)==5 and parts[1:]==('claude.app','Contents','MacOS','claude')
            and bool(re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+@[0-9a-f]{12}\.[0-9a-f]{8}',parts[0])))


def signed_host(name, entry):
    identifier,team = NATIVE[name]
    rule = f'anchor apple generic and identifier "{identifier}" and certificate leaf[subject.OU] = "{team}"'
    check = subprocess.run(['/usr/bin/codesign','--verify','--strict','-R='+rule,str(entry)],
                           cwd=ROOT,env={'PATH':'/usr/bin:/bin'},stdin=subprocess.DEVNULL,
                           capture_output=True,timeout=20)
    require(check.returncode==0,'host_signature_unverified')


def host_binary(name, entry):
    # Narrow to the layouts this probe understands. Never run a PATH shim,
    # the IDE, an updater, a shell launcher or an npm package manager.
    home = Path.home().resolve()
    require(entry.is_absolute(), 'absolute_path_required')
    entry = entry.resolve(strict=True)
    prefix = []
    if name == 'codex':
        base = home / '.codex/packages/standalone/releases'
        require(entry.name == 'codex' and entry.parents[2] == base
                and entry.parent.name == 'bin', 'unsupported_codex_layout')
    elif name == 'claude':
        require(claude_layout(home,entry),'unsupported_claude_layout')
    elif name == 'cursor':
        require(entry.name == 'cursor-agent'
                and entry.parents[1] == home / '.local/share/cursor-agent/versions',
                'unsupported_cursor_layout')
        script = entry.parent / 'index.js'
        entry = entry.parent / 'node'
        require(all(p.is_file() and not p.is_symlink() for p in (script, entry)),
                'missing_cursor_bundle')
        prefix = ['--disable-sigusr1', str(script)]
    else:
        raise Blocked('unknown_host')
    with entry.open('rb') as f:
        require(f.read(4) in (b'\xcf\xfa\xed\xfe', b'\xca\xfe\xba\xbe'), 'unsupported_binary')
    require(os.access(entry, os.X_OK), 'missing_execute_permission')
    if name in NATIVE:
        signed_host(name,entry)
    return entry, prefix


def no_project_servers(text):
    return text.strip() == ('No MCP servers configured '
                            '(expected in .cursor/mcp.json or ~/.cursor/mcp.json)')


def verify_fixture_report(raw):
    """Match the complete, redacted host-check result, including value types."""
    versions = ('2026-07-28','2025-11-25','2025-06-18','2025-03-26','2024-11-05')
    schema = 'rune.host-call.v1'
    sessions = [dict(protocol=v, schema=schema, paired=True, successful_calls=3, synthetic=True,
                     live_connections=0, external_host_verified=False) for v in versions]
    expected = dict(sessions=sessions, schema=schema, ok=True, synthetic=True, successful_calls=15,
                    live_connections=0, external_hosts_tested=False)
    require(raw == json.dumps(expected, sort_keys=True)+'\n', 'unexpected_fixture_report')
    return len(sessions), expected['successful_calls']


class Probe:
    def __init__(self, base, name, entry, *, fixture_only=False):
        require(not fixture_only or name in NATIVE, 'native_signature_required')
        host, args = host_binary(name, entry)
        self.fixture_only = fixture_only
        self.name = name
        self.work = base / 'synthetic project'
        self.work.mkdir(mode=0o700)
        self.report = dict(host=name, model_turn=False, registration=False, network=False,
                           native_signature_checked=name in NATIVE)
        self.state = self.work / 'state'
        self.app = self.work / 'demo'
        # In fixture-only mode the installed executable is only a signature
        # target. Do not even grant it sandbox read or execution privileges.
        self.argv = None if fixture_only else [str(host)] + args
        framework = PY.parents[1]
        require(str(framework).startswith('/Applications/Xcode.app/Contents/Developer/Library/Frameworks/Python3.framework/Versions/')
                and PY.parent.name == 'bin', 'unsupported_python_layout')
        params = dict(PY=PY, PYAPP=framework / 'Resources/Python.app/Contents/MacOS/Python',
                      FRAMEWORK=framework, WORK=self.work, HOST=PY if fixture_only else host,
                      BUNDLE=host.parent if name == 'cursor' else self.work)
        self.prefix = [SANDBOX]
        for key, value in params.items():
            self.prefix.extend(['-D', f'{key}={value}'])
        self.prefix.extend(['-p', PROFILE])
        self.env = dict(LANG='en_US.UTF-8', PATH='/usr/bin:/bin', TERM='dumb', NO_COLOR='1',
                        DISABLE_AUTOUPDATER='1', DISABLE_TELEMETRY='1',
                        CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC='1',
                        AGENT_CLI_CREDENTIAL_STORE='file', CURSOR_INVOKED_AS='cursor-agent')
        for key in ('HOME', 'TMPDIR', 'CODEX_HOME', 'CLAUDE_CONFIG_DIR',
                    'XDG_CONFIG_HOME', 'XDG_DATA_HOME', 'XDG_CACHE_HOME', 'XDG_STATE_HOME'):
            folder = self.work / key
            folder.mkdir(mode=0o700)
            self.env[key] = str(folder)

    @contextmanager
    def child(self, argv):
        if self.fixture_only:
            check = [str(PY), '-I', '-S', '-B', str(self.app/'run.py'), 'host-check']
            guard = [str(PY), '-I', '-S', '-B', '-c', GUARD, str(self.work.parent/'marker')]
            require(argv in (check, check+['--preview',self.name]) or
                    (argv[:-1] == guard and re.fullmatch('[0-9]{1,5}',argv[-1])),
                    'fixture_command_required')
        process = subprocess.Popen(self.prefix + argv, cwd=self.work, env=self.env,
                                   stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                   stderr=subprocess.PIPE, start_new_session=True)
        try:
            yield process
        finally:
            try:
                if process.poll() is None:
                    os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            process.wait(timeout=3)
            for f in (process.stdin, process.stdout, process.stderr):
                f.close()

    def run(self, argv, timeout=12, data=b''):
        with self.child(argv) as process:
            output, err = process.communicate(data, timeout=timeout)
            return process.returncode, output.decode('utf-8', 'replace'), err.decode('utf-8', 'replace')

    def guard(self):
        marker = self.work.parent / 'marker'
        marker.write_bytes(b'outside')
        with socket.socket() as listener:
            listener.bind(('127.0.0.1', 0))
            listener.listen(1)
            code, output, err = self.run([str(PY), '-I', '-S', '-B', '-c', GUARD,
                                          str(marker), str(listener.getsockname()[1])])
        require(code == 0 and output.strip() == 'isolated' and not err, 'isolation_failed')
        self.report['guard'] = 'passed'

    def stage(self):
        self.guard()
        modules = ('browser_client browser_demo core desk eforms exports feeds handoff hosts labels local_webkit '
                   'intake intake_desk intake_views ledger lifecycle mcp notice ports selection site_policy storage support support_labels views '
                   'adapters/__init__ adapters/callbacks adapters/china '
                   'adapters/common adapters/forms adapters/meta adapters/other adapters/readiness '
                   'adapters/samples adapters/wire')
        extra = ('app/doctor.py','app/hostcheck.py','tests/host_session.py','tests/probe_fixtures.py')
        for path in [ROOT/'run.py', ROOT/'profiles.json', ROOT/'app/desk.css', ROOT/'examples/demo.json',
                     *(ROOT/name for name in extra if self.fixture_only),
                     *(ROOT/'app'/(module + '.py') for module in modules.split())]:
            require(path.resolve() == path and path.is_file(), 'unexpected_source')
            destination = self.app / path.relative_to(ROOT)
            destination.parent.mkdir(parents=True, exist_ok=True)
            relative = path.relative_to(ROOT).as_posix()
            if relative in probe_fixtures.FIXED:
                destination.write_bytes(probe_fixtures.pinned(ROOT,relative))
            else:
                shutil.copyfile(path, destination)

    def setup(self):
        self.stage()
        command = [str(PY), '-I', '-S', '-B', str(self.app/'run.py'), '--state', str(self.state)]
        self.cli = command
        for args in (['create', 'smoke', 'geo'],
                     ['import', 'smoke', str(self.app/'examples/demo.json'), '--basis', 'synthetic']):
            code, output, err = self.run(command + args)
            require(code == 0 and not err, 'synthetic_setup_failed')
        require(json.loads(output).get('added') == 5, 'unexpected_demo_count')
        code, output, err = self.run(command + ['preview', 'smoke', self.name])
        require(code == 0 and err == PREVIEW_WARNING, 'preview_failed')
        self.config = output.strip()
        self.transport = dict(command=str(PY), args=command[1:] + ['mcp','smoke'])
        require(self.config == self.expected_config(), 'unexpected_preview')

    def expected_config(self):
        def encode(value):
            return json.dumps(value, sort_keys=True, ensure_ascii=False)
        if self.name == 'codex':
            return ('[mcp_servers.local_review]\ncommand = ' + encode(str(PY))
                    + '\nargs = ' + encode(self.transport['args']))
        return encode(dict(mcpServers={'local_review': self.transport}))

    def check_fixture(self):
        require(self.fixture_only and self.argv is None, 'fixture_command_required')
        self.stage()
        command = [str(PY), '-I', '-S', '-B', str(self.app/'run.py'), 'host-check']
        code, config, err = self.run(command + ['--preview',self.name])
        self.transport = dict(command=str(PY), args=command[1:4]+[str(self.app/'tests/host_session.py')])
        require(code == 0 and err == PREVIEW_WARNING and config == self.expected_config()+'\n', 'unexpected_preview')
        code, output, err = self.run(command, timeout=75)
        require(code == 0 and not err and not self.state.exists(), 'fixture_exercise_failed')
        sessions, calls = verify_fixture_report(output)
        self.report.update(status='fixture_only', host_started=False, calls=0,
                           fixture_sessions=sessions, fixture_calls=calls, preview_checked=True,
                           external_hosts_tested=False)
        return self.report

    def check(self):
        if self.fixture_only:
            return self.check_fixture()
        self.setup()
        code, version, _ = self.run(self.argv + ['--version'])
        require(code == 0 and re.fullmatch(r'[a-zA-Z0-9.() -]{1,72}', version.strip()),
                'unrecognized_version')
        self.report.update(version=version.strip(), task_rows=5, calls=0, tools=[])
        if self.name == 'codex':
            self.codex()
        elif self.name == 'claude':
            self.claude()
        else:
            self.cursor()
        return self.report

    def claude(self):
        # Disposable project fixture. Never answer approval or start a conversation.
        (self.work/'.mcp.json').write_text(self.config, encoding='utf-8')
        code, out, _ = self.run(self.argv + ['mcp', 'get', 'local_review'])
        require(code == 0 and 'local_review:' in out and 'Project config' in out
                and 'Type: stdio' in out and 'Command: ' + str(PY) in out
                and 'Args: ' + ' '.join(self.transport['args']) in out, 'project_not_confirmed')
        self.report.update(project='recognized',
                           status='pending_approval' if 'Pending approval' in out else 'status_unknown')

    def cursor(self):
        directory = self.work / '.cursor'
        directory.mkdir(mode=0o700)
        (directory/'mcp.json').write_text(self.config, encoding='utf-8')
        code, out, err = self.run(self.argv + ['mcp', 'list'])
        require(code == 0 and not err.strip(), 'project_check_failed')
        if no_project_servers(out):
            self.report['project'] = 'not_listed'
            # Test a different, disposable scope only when no server was listed.
            # Never approve an entry, or retry after a denial or login prompt.
            (directory/'mcp.json').unlink()
            fake = Path(self.env['HOME'])/'.cursor'
            fake.mkdir(mode=0o700, exist_ok=True)
            with (fake/'mcp.json').open('x', encoding='utf-8') as f:
                f.write(self.config)
            code, out, _ = self.run(self.argv + ['mcp', 'list'])
            require(code == 0, 'temporary_home_check_failed')
            self.report['scope'] = 'temporary_home'
        else:
            self.report.update(project='check_status', scope='temporary_project')
        if out.strip() != 'local_review: ready':
            self.report['status'] = 'not_ready_stop'
            return
        code, out, _ = self.run(self.argv + ['mcp', 'list-tools', 'local_review'])
        tools = sorted(re.findall(r'^- ([a-z_]+) \(', out, re.M))
        require(code == 0 and tools == READ_ONLY and 'Tools for local_review (4):' in out,
                'unexpected_tools')
        self.report.update(status='discovered', tools=tools)

    def codex(self):
        config = []
        for line in self.config.splitlines()[1:]:
            config += ['-c', 'mcp_servers.local_review.' + line.replace(' = ', '=', 1)]
        argv = self.argv + config
        code, out, _ = self.run(argv + ['mcp', 'get', 'local_review', '--json'])
        require(code == 0, 'config_read_failed')
        entry = json.loads(out)
        transport = entry['transport']
        require(entry['name'] == 'local_review' and entry['enabled'] is True
                and transport['type'] == 'stdio'
                and all(transport[k] == v for k, v in self.transport.items()), 'config_mismatch')
        self.report['process_config'] = 'recognized'
        with self.child(argv + ['app-server', '--listen', 'stdio://']) as process:
            rpc = AppServer(process)
            response = rpc.request('initialize', {'clientInfo': {
                'name': 'review_offline_test', 'title': 'Offline test', 'version': '1.0.0'}}, 1)
            require(response.get('result', {}).get('codexHome') == self.env['CODEX_HOME'],
                    'app_server_init_failed')
            self.report['app_server'] = 'initialized'
            rpc.request('initialized', {})
            response = rpc.request('mcpServerStatus/list', {'serverName': 'local_review'}, 2)
            if 'error' in response:
                self.report['status'] = ('managed_preferences_unavailable'
                                         if 'managed preferences' in str(response['error']).lower()
                                         else 'discovery_blocked')
                return
            items = [item for item in response['result']['data'] if item['name'] == 'local_review']
            require(len(items) == 1 and sorted(items[0]['tools']) == READ_ONLY, 'unexpected_tools')
            self.report.update(status='discovered', tools=READ_ONLY)


READ_ONLY = ['item', 'list_items', 'sources', 'task_info']


class AppServer:
    """A bounded Codex app-server client. No account, approval, thread or turn API."""
    def __init__(self, process):
        self.process = process
        self.buffer = b''

    def request(self, method, params, seq=None):
        message = dict(method=method, params=params)
        if seq is not None:
            message['id'] = seq
        p = self.process
        p.stdin.write((json.dumps(message) + '\n').encode())
        p.stdin.flush()
        if seq is None:
            return
        deadline = time.monotonic() + 12
        total = 0
        while time.monotonic() < deadline:
            while b'\n' in self.buffer:
                line, self.buffer = self.buffer.split(b'\n', 1)
                data = json.loads(line)
                if 'id' in data:
                    require('method' not in data and data['id'] == seq, 'host_request_stop')
                    return data
            streams = select.select([p.stdout, p.stderr], [], [], max(0, deadline-time.monotonic()))[0]
            for stream in streams:
                chunk = os.read(stream.fileno(), 65536)
                total += len(chunk)
                require(chunk and total <= 2**20, 'channel_closed_or_oversize')
                if stream is p.stdout:
                    self.buffer += chunk
        raise Blocked('host_timeout')


def run_probe(name, entry, *, fixture_only=False):
    require(sys.platform == 'darwin' and Path(SANDBOX).is_file(), 'macos_sandbox_required')
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
            'use_python_isolation_flags')
    with tempfile.TemporaryDirectory(prefix='.review.', dir=ROOT) as folder:
        return Probe(Path(folder), name, entry, fixture_only=fixture_only).check()


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument('--fixture-only', action='store_true',
                        help='Verify a native signature and exercise only the RUNE fixture. Never launch the host.')
    parser.add_argument('host', choices=('codex', 'claude', 'cursor'))
    parser.add_argument('program', type=Path, help='Absolute path of the trusted installed CLI')
    opts = parser.parse_args()
    os.umask(0o077)
    try:
        print(json.dumps(run_probe(opts.host, opts.program, fixture_only=opts.fixture_only), sort_keys=True))
    except (Blocked, OSError, ValueError, IndexError, KeyError, TypeError,
            RuntimeError, AttributeError, subprocess.SubprocessError) as exc:
        print(json.dumps({'host': opts.host, 'status': 'stopped',
                          'reason': str(exc) if isinstance(exc, Blocked) else 'probe_failed'}))
        sys.exit(2)
