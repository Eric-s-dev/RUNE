"""Render inert configuration fragments. Never edit any host."""
import sys
from pathlib import Path
from core import dumps, tag, require

# Product names are local preview identifiers. Desktop, CLI and IDE have
# separate documentation and may differ in supported settings.
TENCENT_CODE = ('codebuddy-cli', 'workbuddy-code-ide')
HOSTS = ['codex','claude','cursor','antigravity','trae','qoder','coder','deepseek','workbuddy',*TENCENT_CODE,'generic']


def print_preview(host, fragment):
    # Keep copyable fragments clean. The three manual references already
    # carry their unverified status inside their non-importable envelopes.
    if host not in ('workbuddy', *TENCENT_CODE):
        print('RUNE: untested configuration preview', file=sys.stderr)
    print(fragment)


def preview(host, task, state, *, name='local_review', options=()):
    args = ['-I','-S','-B',str(Path(__file__).resolve().parents[1]/'run.py'),
            '--state',str(state.absolute()),'mcp',*([tag(task)] if task is not None else []),*options]
    return _render(host, args, tag(name))


def fixture_args():
    """A separate, non-configurable test target. Never open a workspace database."""
    folder = Path(__file__).resolve().parents[1] / 'tests'
    script = folder / 'host_session.py'
    for path in (script, folder / 'probe_fixtures.py'):
        require(path.resolve() == path and path.is_file(), 'host_fixture_unavailable')
    return ['-I', '-S', '-B', str(script)]


def fixture_preview(host):
    return _render(host, fixture_args())


def _render(host, args, name='local_review'):
    require(host in HOSTS, "unknown_host")
    command = sys.executable
    # Some clients expand placeholder syntax even within argument strings.
    require(all('${' not in part and part.isprintable() for part in (command, *args)),
            'unsafe_preview_path')
    if host == 'codex':
        return f'[mcp_servers.{name}]\ncommand = '+dumps(command)+'\nargs = '+dumps(args)
    if host == 'deepseek':
        identifier = "mcp-local-review" if name=="local_review" else "mcp-"+name
        name = name if name=="local_review" else dumps(name)
        return (f"- id: {identifier}\n  name: '@deepseek-ai/dsh-mcp-client'\n  config:\n"
                f"    serverName: {name}\n    transport: stdio\n    command: "+dumps(command)
                +"\n    args: "+dumps(args))
    entry = dict(command=command,args=args)
    if host == 'workbuddy' or host in TENCENT_CODE:
        if host == 'workbuddy':
            # Preserve the existing desktop shape, with no assumption about
            # custom connector import or the installed version.
            if name != 'local_review':
                entry['name'] = name
            return dumps(dict(host=host, host_tested=False, status='transport_unverified',
                              manual_reference_only=entry))
        candidate = dict(mcpServers={name:dict(type='stdio', **entry)})
        return dumps(dict(host=host, host_tested=False, status='reference_only',
                          manual_reference_only=candidate))
    return dumps(dict(mcpServers={name:entry}))
