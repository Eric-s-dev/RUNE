"""Render inert, read-only configuration fragments. Never edit any host."""
import sys
from pathlib import Path
from core import dumps, tag, require

# Product names are local preview identifiers. Desktop, CLI and IDE have
# separate documentation and may differ in supported settings.
TENCENT_CODE = ('codebuddy-cli', 'workbuddy-code-ide')
HOSTS = ['codex','claude','cursor','trae','qoder','coder','deepseek','workbuddy',*TENCENT_CODE,'generic']


def print_preview(host, fragment):
    # Keep copyable fragments clean. The three manual references already
    # carry their unverified status inside their non-importable envelopes.
    if host not in ('workbuddy', *TENCENT_CODE):
        print('RUNE: untested configuration preview', file=sys.stderr)
    print(fragment)


def preview(host, task, state):
    task = tag(task)
    args = ['-I','-S','-B',str(Path(__file__).resolve().parents[1]/'run.py'),
            '--state',str(state.absolute()),'mcp',task]
    return _render(host, args)


def fixture_args():
    """A separate, non-configurable test target. Never open a workspace database."""
    folder = Path(__file__).resolve().parents[1] / 'tests'
    script = folder / 'host_session.py'
    for path in (script, folder / 'probe_fixtures.py'):
        require(path.resolve() == path and path.is_file(), 'host_fixture_unavailable')
    return ['-I', '-S', '-B', str(script)]


def fixture_preview(host):
    return _render(host, fixture_args())


def _render(host, args):
    require(host in HOSTS, "unknown_host")
    command = sys.executable
    # Some clients expand placeholder syntax even within argument strings.
    require(all('${' not in part and part.isprintable() for part in (command, *args)),
            'unsafe_preview_path')
    if host == 'codex':
        return '[mcp_servers.local_review]\ncommand = '+dumps(command)+'\nargs = '+dumps(args)
    if host == 'deepseek':
        return ("- id: mcp-local-review\n  name: '@deepseek-ai/dsh-mcp-client'\n  config:\n"
                "    serverName: local_review\n    transport: stdio\n    command: "+dumps(command)
                +"\n    args: "+dumps(args))
    entry = dict(command=command,args=args)
    if host == 'workbuddy' or host in TENCENT_CODE:
        if host == 'workbuddy':
            # Preserve the existing desktop shape, with no assumption about
            # custom connector import or the installed version.
            return dumps(dict(host=host, host_tested=False, status='transport_unverified',
                              manual_reference_only=entry))
        candidate = dict(mcpServers=dict(local_review=dict(type='stdio', **entry)))
        return dumps(dict(host=host, host_tested=False, status='reference_only',
                          manual_reference_only=candidate))
    return dumps(dict(mcpServers=dict(local_review=entry)))
