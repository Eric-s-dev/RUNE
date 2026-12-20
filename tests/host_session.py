"""An optional real-client target. Fixed synthetic data, read-only MCP, redacted stderr at EOF."""
from contextlib import closing
import os
from pathlib import Path
import secrets
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'app'))
sys.path.insert(0,str(ROOT/'tests'))
import probe_fixtures
import core
import hostcheck
import mcp
from desk import GuidedSample
from doctor import TOOLS, TASK


def bundled(name):
    return core.decode(probe_fixtures.pinned(ROOT,name).decode('utf-8'))


class Observer(mcp.Server):
    def __init__(self,db):
        super().__init__(db,TASK)
        core.require(sorted(self.tools)==TOOLS,'unexpected_tools')
        self.discovered = False
        self.seen = set()
        self.calls = self.failures = 0
        self.protocol = None
        self.marks = []
        self.ordered = True

    def handle(self,raw):
        response = super().handle(raw)
        if response is None:
            return None
        result = response.get('result')
        if not result or result.get('isError'):
            if 'error' in response or (result and result.get('isError')):
                self.failures += 1
            return response
        params = core.decode(raw).get('params', {})
        version = params.get('_meta', {}).get(mcp.PREFIX+'protocolVersion',
                                              result.get('protocolVersion', self.protocol))
        if version is not None:
            if self.protocol is not None and version != self.protocol:
                self.ordered = False
            self.protocol = version
        if 'tools' in result:
            self.discovered = sorted(t['name'] for t in result['tools'])==TOOLS
        if 'content' in result:
            # Only successfully validated calls can reach here. Never log client
            # metadata, IDs, input parameters, evidence, paths, stderr from a host, or URLs.
            name, args = params['name'], params.get('arguments',{})
            value = core.decode(result['content'][0]['text'])
            if (not self.discovered or self.calls >= len(hostcheck.CALLS)
                    or (name,args) != hostcheck.CALLS[self.calls]):
                self.ordered = False
            if self.ordered:
                # Fresh, non-secret markers only on this synthetic target. No marker
                # reaches the real server or the server-side receipt in clear text.
                self.marks.append(secrets.token_hex(8))
                value['probe_mark'] = self.marks[-1]
                result['content'][0]['text'] = core.dumps(value)
            self.calls += 1
            if name=='task_info' and value['total']==value['counts']['pending']==5:
                self.seen.add('task')
            if (name=='list_items' and args=={'region':'CA'} and value['total']==1
                    and value['items'][0]['id']==4 and value['items'][0]['score']==80):
                self.seen.add('region')
            if (name=='item' and args=={'id':4} and value['id']==4 and value['status']=='pending'
                    and value['score']==80 and value['evidence']['source_id']=='g4'):
                self.seen.add('evidence')
        return response

    def receipt(self):
        complete = (self.discovered and self.ordered and self.protocol in hostcheck.VERSIONS
                    and self.calls==3 and self.seen=={'task','region','evidence'} and self.failures==0)
        digest = core.digest(hostcheck.observation(self.protocol, self.marks)) if complete else None
        return dict(schema=hostcheck.SCHEMA,protocol=self.protocol,observation_sha256=digest,
                    synthetic=True,external_host_verified=False,discovered=self.discovered,
                    checks_complete=complete,successful_calls=self.calls,
                    checks=sorted(self.seen),errors=self.failures)


def main():
    os.umask(0o077)
    core.require(len(sys.argv)==1 and sys.flags.isolated and sys.flags.no_site
                 and sys.dont_write_bytecode,'invalid_launch')
    with closing(core.database(':memory:')) as db:
        core.create(db,TASK,core.task_config(bundled('profiles.json'),'geo',discard_unmatched=True))
        rows = bundled('examples/demo.json')
        core.require(core.digest(rows)==GuidedSample.FIXTURE,'invalid_fixture')
        core.require(core.ingest(db,TASK,rows,'fixture','synthetic')['added']==5,'invalid_fixture')
        db.execute('PRAGMA query_only=ON')
        core.require(db.execute('PRAGMA query_only').fetchone()[0]==1,'read_only_required')
        server = Observer(db)
        server.serve()
        print(core.dumps(server.receipt()),file=sys.stderr,flush=True)


if __name__=='__main__':
    import portable
    portable.stdio()
    try:
        main()
    except (OSError,ValueError,KeyError,TypeError,RuntimeError):
        print('{"status":"stopped"}',file=sys.stderr)
        sys.exit(2)
