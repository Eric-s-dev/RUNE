"""Probe only our own CLI and stdio server. Never load or launch an installed host."""
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile

import core
import hosts
import mcp
import notice

ROOT = Path(__file__).resolve().parents[1]
TASK = 'smoke'
TOOLS = ['item', 'list_items', 'sources', 'task_info']
CLIENT = dict(name='rune-doctor', version=notice.VERSION)


def _bundle(state, host):
    """Validate our generated preview against a fixed command, never execute the preview."""
    data = hosts.preview(host, TASK, state)
    argv = ['-I', '-S', '-B', str(ROOT/'run.py'), '--state', str(state), 'mcp', TASK]
    entry = dict(command=sys.executable, args=argv)
    if host == 'codex':
        good = data == ('[mcp_servers.local_review]\ncommand = ' + core.dumps(sys.executable)
                        + '\nargs = ' + core.dumps(argv))
    elif host == 'deepseek':
        expected_lines = ['- id: mcp-local-review', "  name: '@deepseek-ai/dsh-mcp-client'",
                          '  config:', '    serverName: local_review', '    transport: stdio',
                          '    command: ' + core.dumps(sys.executable), '    args: ' + core.dumps(argv)]
        good = data == '\n'.join(expected_lines)
    else:
        parsed = core.decode(data)
        if host in ('workbuddy', *hosts.TENCENT_CODE):
            status = 'transport_unverified' if host=='workbuddy' else 'reference_only'
            core.require(isinstance(parsed,dict)
                         and set(parsed)=={'host','host_tested','status','manual_reference_only'}
                         and parsed['host_tested'] is False and parsed['host'] == host
                         and parsed['status']==status, 'doctor_preview')
            parsed = parsed['manual_reference_only']
        if host in hosts.TENCENT_CODE:
            entry['type'] = 'stdio'
        good = parsed == (entry if host == 'workbuddy' else dict(mcpServers=dict(local_review=entry)))
    core.require(good, 'doctor_preview')
    return host


def _run(folder, args, data=b''):
    # No inherited host environment, credentials, changeable command or project settings.
    command = [sys.executable, '-I', '-S', '-B', str(ROOT/'run.py'),
               '--state', str(folder/'state'), *args]
    env = dict(HOME=str(folder), TMPDIR=str(folder), PATH='/usr/bin:/bin', LANG='en_US.UTF-8')
    try:
        child = subprocess.run(command, input=data, env=env, cwd=folder,
                               capture_output=True, timeout=15)
    except subprocess.TimeoutExpired:
        raise core.Problem('doctor_timeout') from None
    core.require(child.returncode == 0 and not child.stderr and 0 < len(child.stdout) <= 262144,
                 'doctor_process')
    return child.stdout


def _session(folder, version, expected, page):
    modern = version == mcp.MODERN
    meta = {mcp.PREFIX+'protocolVersion':version, mcp.PREFIX+'clientCapabilities':{},
            mcp.PREFIX+'clientInfo':CLIENT}
    requests = []

    def ask(rid, method, **params):
        if modern:
            params['_meta'] = meta
        requests.append(dict(jsonrpc='2.0', id=rid, method=method, params=params))

    if modern:
        ask(1, 'server/discover')
    else:
        ask(1, 'initialize', protocolVersion=version, capabilities={}, clientInfo=CLIENT)
        requests.append(dict(jsonrpc='2.0', method='notifications/initialized'))
    ask(2, 'tools/list')
    ask(3, 'tools/call', name='task_info', arguments={})
    ask(4, 'tools/call', name='list_items', arguments=dict(region='CA'))
    # An accidental permission change must be visible even if discovery hides a tool.
    ask(5, 'tools/call', name='review', arguments=dict(id=4, status='approved', expected='pending'))
    ask(6, 'ping')
    stream = ''.join(core.dumps(row)+'\n' for row in requests).encode('utf-8')
    lines = _run(folder, ['mcp', TASK], stream).splitlines()
    core.require(len(lines) == 6, 'doctor_framing')
    results = {}
    for i, line in enumerate(lines, 1):
        packet = core.decode(line)
        core.require(isinstance(packet, dict) and packet.get('jsonrpc') == '2.0'
                     and type(packet.get('id')) is int and packet['id'] == i, 'doctor_framing')
        if i == 5:
            core.require('result' not in packet and packet.get('error', {}).get('code') == -32602,
                         'doctor_write_boundary')
            continue
        result = packet.get('result')
        core.require('error' not in packet and isinstance(result, dict), 'doctor_response')
        if modern and i in (1, 2):
            core.require(type(result.get('ttlMs')) in (int, float) and result['ttlMs'] == 0
                    and result.get('cacheScope') == 'private', 'doctor_protocol')
        else:
            core.require('ttlMs' not in result and 'cacheScope' not in result, 'doctor_protocol')
        if modern:
            core.require(result.get('resultType') == 'complete'
                         and result.get('_meta', {}).get(mcp.PREFIX+'serverInfo') == mcp.INFO,
                         'doctor_protocol')
        else:
            core.require('resultType' not in result, 'doctor_protocol')
        results[i] = result
    hello = results[1]
    if modern:
        core.require(version in hello['supportedVersions'], 'doctor_protocol')
    else:
        core.require(hello['protocolVersion'] == version and hello['serverInfo'] == mcp.INFO,
                     'doctor_protocol')
    core.require(sorted(t['name'] for t in results[2]['tools']) == TOOLS, 'doctor_tools')
    for key, want in ((3, expected), (4, page)):
        response = results[key]
        core.require(response['isError'] is False and len(response['content']) == 1
                     and response['content'][0]['type'] == 'text'
                     and core.decode(response['content'][0]['text']) == want, 'doctor_mismatch')
    return dict(protocol=version, task_info_matches_cli=True, region_query_matches_cli=True,
                review_denied=True)


def check(host=None):
    """Use short, synthetic receipts. No arguments, excerpts or local paths in output."""
    core.require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
                 'use_python_isolation_flags')
    core.require(os.name == 'posix' and sys.version_info >= (3, 9), 'unsupported_runtime')
    core.require(host is None or host in hosts.HOSTS, 'unknown_host')
    try:
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='.review.') as tmp:
            folder = Path(tmp)
            state = folder/'state'
            previews = [_bundle(state, target) for target in ([host] if host else hosts.HOSTS)]
            _run(folder, ['create', TASK, 'geo'])
            sample = ROOT/'examples/demo.json'
            core.require(not sample.is_symlink() and sample.is_file() and sample.stat().st_size <= 65536,
                         'doctor_fixture')
            rows = sample.read_bytes()
            from desk import GuidedSample
            core.require(core.digest(core.decode(rows)) == GuidedSample.FIXTURE, 'doctor_fixture')
            _run(folder, ['import', TASK, '-', '--format', 'json', '--basis', 'synthetic'], rows)
            expected = core.decode(_run(folder, ['info', TASK]))
            page = core.decode(_run(folder, ['list', TASK, '--region', 'CA']))
            core.require(expected['total'] == 9 and expected['counts']['unmatched'] == 4
                         and expected['counts']['pending'] == 5
                         and page['total'] == 1 and page['items'][0]['score'] == 80
                         and page['items'][0]['id'] == 4, 'doctor_fixture')
            # Agent pages add completeness and the short context to CLI rows.
            page['items'][0].update(complete=True,context=core.decode(rows)[3]['context'])
            db = state/'local.sqlite'
            original = hashlib.sha256(db.read_bytes()).digest()
            sessions = [_session(folder, version, expected, page)
                        for version in (mcp.MODERN, mcp.LEGACY[0])]
            core.require(hashlib.sha256(db.read_bytes()).digest() == original
                         and core.decode(_run(folder, ['info', TASK])) == expected,
                         'doctor_write_boundary')
        return dict(ok=True, version=notice.VERSION, synthetic=True, live_connections=0,
                    external_hosts_tested=False, previews_only=previews,
                    tools=TOOLS, sessions=sessions, records=expected['counts']['pending'],
                    unmatched=expected['counts']['unmatched'],total=expected['total'],ca_score=page['items'][0]['score'],
                    unchanged=True, cleaned_up=True)
    except core.Problem:
        raise
    except (AttributeError, OSError, KeyError, TypeError, IndexError, ValueError):
        raise core.Problem('doctor_unavailable') from None
