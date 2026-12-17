"""Render inert, read-only configuration fragments. Never edit any host."""
import sys
from pathlib import Path
from core import dumps, tag, require

# Product names are local preview identifiers. Desktop, CLI and IDE have
# separate documentation and may differ in supported settings.
TENCENT_CODE = ('codebuddy-cli', 'workbuddy-code-ide')
HOSTS = ['codex','claude','cursor','trae','qoder','coder','deepseek','workbuddy',*TENCENT_CODE,'generic']


def preview(host, task, state):
    task = tag(task)
    require(host in HOSTS, "unknown_host")
    command = sys.executable
    args = ['-I','-S','-B',str(Path(__file__).resolve().parents[1]/'run.py'),
            '--state',str(state.absolute()),'mcp',task]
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
