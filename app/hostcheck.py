"""Exercise the pinned, synthetic target only. Pairing is a consistency check, never attestation."""
import os
from pathlib import Path
import re
import select
import subprocess
import sys
import tempfile
import time

import core
from core import require
import hosts
import mcp
from doctor import ROOT, TOOLS

SCHEMA = 'rune.host-call.v1'
VERSIONS = (mcp.MODERN, *mcp.LEGACY)
CALLS = (('task_info', {}), ('list_items', {'region': 'CA'}), ('item', {'id': 4}))
FACTS = dict(tools=TOOLS, total=5, pending=5, region_count=1, id=4, score=80,
             source_id='g4', status='pending')


def observation(version, marks):
    return dict(FACTS, protocol=version, marks=marks)


def paired(pair):
    """Accept only the exact successful summary. Never reproduce caller input in output."""
    require(type(pair) is dict and set(pair) == {'client', 'server'}, 'invalid_pair')
    client = pair['client']
    require(type(client) is dict and client.get('protocol') in VERSIONS, 'invalid_pair')
    version, marks = client['protocol'], client.get('marks')
    require(type(marks) is list and len(marks) == 3
            and all(type(s) is str and re.fullmatch('[0-9a-f]{16}', s) for s in marks)
            and len(set(marks)) == 3, 'invalid_pair')
    expected = observation(version, marks)
    require(core.dumps(client) == core.dumps(expected), 'client_observation_mismatch')
    server = dict(schema=SCHEMA, synthetic=True, external_host_verified=False,
                  discovered=True, checks_complete=True, checks=['evidence', 'region', 'task'],
                  errors=0, successful_calls=3, protocol=version, observation_sha256=core.digest(expected))
    require(core.dumps(pair['server']) == core.dumps(server), 'server_receipt_mismatch')
    return dict(schema=SCHEMA, paired=True, synthetic=True, protocol=version,
                successful_calls=3, external_host_verified=False, live_connections=0)


def inspect_pair(raw):
    require(0 < len(raw) <= 4096, 'invalid_pair_size')
    return paired(core.decode(raw.decode('utf-8', 'strict')))


class Client:
    """A turn-at-a-time stdio client with fixed arguments and a total session deadline."""
    def __init__(self, child, version):
        self.child = child
        self.version = version
        self.deadline = time.monotonic() + 12
        self.sequence = 0

    def remaining(self):
        left = self.deadline - time.monotonic()
        require(left > 0, 'host_check_timeout')
        return left

    def read_line(self):
        line = bytearray()
        while True:
            stream = self.child.stdout
            require(select.select([stream], [], [], self.remaining())[0], 'host_check_timeout')
            block = os.read(stream.fileno(), 8192)
            require(block and len(line) + len(block) <= 65536, 'host_check_framing')
            line.extend(block)
            if b'\n' in block:
                require(line.count(b'\n') == 1 and line.endswith(b'\n'), 'host_check_framing')
                return core.decode(line.decode('utf-8'))

    def send(self, method, params):
        packet = dict(jsonrpc='2.0', method=method, params=params)
        notify = method == 'notifications/initialized'
        if not notify:
            self.sequence += 1
            packet['id'] = self.sequence
        modern = self.version == mcp.MODERN
        if modern:
            params['_meta'] = {mcp.PREFIX+'protocolVersion': self.version,
                               mcp.PREFIX+'clientCapabilities': {},
                               mcp.PREFIX+'clientInfo': dict(name='rune-host-check', version='1')}
        self.child.stdin.write((core.dumps(packet)+'\n').encode())
        self.child.stdin.flush()
        if notify:
            return
        reply = self.read_line()
        require(type(reply) is dict and set(reply) == {'jsonrpc', 'id', 'result'}
                and reply['jsonrpc'] == '2.0' and type(reply['id']) is int
                and reply['id'] == self.sequence and type(reply['result']) is dict,
                'host_check_framing')
        result = reply['result']
        if modern and method in ('server/discover', 'tools/list'):
            require(type(result.get('ttlMs')) in (int, float) and result['ttlMs'] == 0
                    and result.get('cacheScope') == 'private', 'host_check_protocol')
        else:
            require('ttlMs' not in result and 'cacheScope' not in result, 'host_check_protocol')
        if modern:
            require(result.get('resultType') == 'complete'
                    and result.get('_meta') == {mcp.PREFIX+'serverInfo': mcp.INFO},
                    'host_check_protocol')
        else:
            require('resultType' not in result, 'host_check_protocol')
        return result

    def session(self):
        if self.version == mcp.MODERN:
            hello = self.send('server/discover', {})
            require(self.version in hello['supportedVersions'], 'host_check_protocol')
        else:
            hello = self.send('initialize', dict(protocolVersion=self.version, capabilities={},
                              clientInfo=dict(name='rune-host-check', version='1')))
            require(hello.get('protocolVersion') == self.version and hello.get('serverInfo') == mcp.INFO,
                    'host_check_protocol')
            self.send('notifications/initialized', {})
        require(hello.get('capabilities') == mcp.CAPS, 'host_check_protocol')
        listing = self.send('tools/list', {})
        tools = sorted(t['name'] for t in listing['tools'])
        require(tools == TOOLS and 'nextCursor' not in listing, 'host_check_tools')
        values = []
        for name, args in CALLS:
            reply = self.send('tools/call', dict(name=name, arguments=args))
            blocks = reply['content']
            require(reply['isError'] is False and len(blocks) == 1 and blocks[0]['type'] == 'text',
                    'host_check_result')
            values.append(core.decode(blocks[0]['text']))
        task, listing, detail = values
        row, = listing['items']
        require(row['id'] == detail['id'] and row['score'] == detail['score']
                and row['region'] == 'CA' and row['status'] == detail['status']
                and row['source_id'] == detail['evidence']['source_id']
                and 'basis' not in detail and not core.PROFILE_FIELDS.intersection(detail['evidence']),
                'host_check_result')
        client = dict(protocol=self.version, tools=tools, total=task['total'],
                      pending=task['counts']['pending'], region_count=listing['total'],
                      id=detail['id'], score=detail['score'], source_id=detail['evidence']['source_id'],
                      status=detail['status'], marks=[v['probe_mark'] for v in values])
        # EOF is part of the test. Reject extra output, unclean shutdown or any extra log.
        self.child.stdin.close()
        self.child.stdin = None
        tail, receipt = self.child.communicate(timeout=self.remaining())
        require(self.child.returncode == 0 and not tail and len(receipt) <= 2048
                and receipt.count(b'\n') == 1 and receipt.endswith(b'\n'), 'host_check_shutdown')
        return dict(client=client, server=core.decode(receipt.decode('utf-8')))


def exercise(folder, version):
    env = dict(HOME=str(folder), TMPDIR=str(folder), PATH='/usr/bin:/bin', LANG='en_US.UTF-8')
    with subprocess.Popen([sys.executable, *hosts.fixture_args()], cwd=folder, env=env,
                          stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE) as child:
        try:
            result = Client(child, version).session()
        finally:
            if child.poll() is None:
                child.kill()
    require(not any(folder.iterdir()), 'host_check_files')
    return result


def check(single=None):
    require(sys.flags.isolated and sys.flags.no_site and sys.dont_write_bytecode,
            'use_python_isolation_flags')
    require(os.name == 'posix' and sys.version_info >= (3, 9), 'unsupported_runtime')
    require(single is None or single in VERSIONS, 'host_check_protocol')
    summaries = []
    try:
        with tempfile.TemporaryDirectory(dir=ROOT, prefix='.review.') as tmp:
            for version in ([single] if single else VERSIONS):
                pair = exercise(Path(tmp), version)
                summaries.append(paired(pair))
                if single:
                    return pair
    except core.Problem:
        raise
    except subprocess.TimeoutExpired:
        raise core.Problem('host_check_timeout') from None
    except (OSError, KeyError, TypeError, IndexError, ValueError, AttributeError):
        raise core.Problem('host_check_stopped') from None
    return dict(ok=True, schema=SCHEMA, synthetic=True, external_hosts_tested=False,
                live_connections=0, sessions=summaries, successful_calls=sum(
                    s['successful_calls'] for s in summaries))
