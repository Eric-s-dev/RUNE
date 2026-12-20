"""Black-box exercise of both demo processes. Only the loopback socket is used."""
import http.client
import json
import os
import re
import select
import subprocess
import sys
import unittest
from pathlib import Path
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
CMD = [sys.executable, '-I', '-S', '-B', str(ROOT/'run.py')]


class Doctor(unittest.TestCase):
    def test_real_subprocess_both_protocols_and_clean_state(self):
        with testenv.TemporaryDirectory(dir=ROOT, prefix='.review.') as d:
            target = Path(d)/'not-a-database'
            target.write_text('unchanged')
            p = subprocess.run(CMD+['--state', str(target), 'doctor'], capture_output=True,
                               stdin=subprocess.DEVNULL, check=True, cwd=d, timeout=40)
            self.assertFalse(p.stderr)
            r = json.loads(p.stdout)
            self.assertTrue(r['ok'] and r['cleaned_up'] and r['unchanged'])
            self.assertFalse(r['external_hosts_tested'] or r['live_connections'])
            self.assertEqual(r['tools'], ['item','list_items','sources','task_info'])
            self.assertEqual((r['records'], r['ca_score'], r['unmatched'], r['total']), (5, 80, 4, 9))
            self.assertEqual([s['protocol'] for s in r['sessions']], ['2026-07-28', '2025-11-25'])
            self.assertTrue(all(s['review_denied'] and s['task_info_matches_cli']
                                and s['region_query_matches_cli'] for s in r['sessions']))
            self.assertIn('workbuddy', r['previews_only'])
            self.assertEqual(target.read_text('utf-8'), 'unchanged')
            self.assertEqual(list(Path(d).iterdir()), [target])
            for sensitive in (str(ROOT), d, 'example.invalid', 'Could we', 'local.sqlite'):
                self.assertNotIn(sensitive.encode(), p.stdout)

    def test_only_owned_processes_and_redacted_failures(self):
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT/'app'))
        self.addCleanup(sys.path.pop, 0)
        import doctor
        import core
        failure = subprocess.CompletedProcess([], 2, b'fake-input', b'fake-secret')
        for issue in [failure, subprocess.TimeoutExpired('fake-command', 1)]:
            with patch('doctor.subprocess.run', side_effect=[issue]) as launch:
                with self.assertRaisesRegex(core.Problem,'^doctor_(process|timeout)$'):
                    doctor.check('codex')
                command = launch.call_args.args[0]
                self.assertEqual(command[:5], CMD)
                self.assertEqual(command[-3:], ['create', 'smoke', 'geo'])
                self.assertFalse(launch.call_args.kwargs.get('shell', False))
                self.assertEqual(set(launch.call_args.kwargs['env']), {'HOME','TMPDIR','PATH','LANG'} |
                                 ({'SYSTEMROOT','USERPROFILE','TEMP','TMP','LOCALAPPDATA'} if testenv.WINDOWS else set()))
                self.assertFalse(Path(launch.call_args.kwargs['cwd']).exists())

    def test_modified_preview_is_never_executed(self):
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT/'app'))
        self.addCleanup(sys.path.pop, 0)
        import doctor
        import core
        with patch('doctor.hosts.preview', return_value='{"command":"untrusted"}'), \
                patch('doctor.subprocess.run') as launch:
            with self.assertRaisesRegex(core.Problem, 'doctor_preview'):
                doctor.check('generic')
            launch.assert_not_called()

    def test_full_static_host_templates_are_checked(self):
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT/'app'))
        self.addCleanup(sys.path.pop, 0)
        import doctor
        import core
        for host, old, new in [
                ('deepseek','dsh-mcp-client','other-client'),
                ('deepseek','serverName: local_review','serverName: different'),
                ('deepseek','- id:','- id: unexpected\n- id:'),
                ('codebuddy-cli','"reference_only"','"confirmed"'),
                ('workbuddy','transport_unverified','confirmed'),
                ('workbuddy-code-ide','"host_tested": false','"host_tested": 0')]:
            with self.subTest(host=host,field=old):
                original = doctor.hosts.preview(host,doctor.TASK,ROOT)
                self.assertIn(old,original)
                with patch('doctor.hosts.preview',return_value=original.replace(old,new)), \
                        patch('doctor.subprocess.run') as child:
                    with self.assertRaisesRegex(core.Problem,'doctor_preview'):
                        doctor._bundle(ROOT,host)
                    child.assert_not_called()

    def test_denied_tool_and_framing_are_verified(self):
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT/'app'))
        self.addCleanup(sys.path.pop, 0)
        import doctor
        import core
        with patch('doctor._run', return_value=b'{}\n'):
            with self.assertRaisesRegex(core.Problem, 'doctor_framing'):
                doctor._session(ROOT, '2025-11-25', {}, {})
        wrong = b''.join(json.dumps(dict(jsonrpc='2.0', id=n, result={})).encode() + b'\n'
                         for n in range(1,7))
        with patch('doctor._run', return_value=wrong):
            with self.assertRaisesRegex(core.Problem, 'doctor_write_boundary'):
                doctor._session(ROOT, '2025-11-25', {}, {})


class HostCheck(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(ROOT/'app'))
        self.addCleanup(sys.path.pop, 0)
        import core
        import hostcheck
        self.core, self.check = core, hostcheck
        home = testenv.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(home.cleanup)
        self.folder = Path(home.name)

    def cli(self, *args, raw=b'', ok=True):
        child = subprocess.run(CMD+['--state',str(self.folder/'unused'),'host-check',*args],
                               env=testenv.child_env(self.folder),
                               input=raw,capture_output=True,cwd=self.folder,timeout=30)
        self.assertEqual(child.returncode,0 if ok else 2,child.stderr)
        expected = b'RUNE: untested configuration preview\n' if ok and args == ('--preview','codex') else b''
        self.assertEqual(child.stderr if ok else child.stdout, expected)
        self.assertFalse(list(self.folder.iterdir()))
        return (child.stdout if ok else child.stderr).decode().strip()

    def test_five_sessions_and_three_paired_calls_per_session(self):
        result = self.cli()
        self.assertNotIn(str(ROOT),result)
        self.assertNotIn('marks',result)
        summary = json.loads(result)
        self.assertTrue(summary['ok'])
        self.assertEqual(summary['successful_calls'],15)
        self.assertFalse(summary['live_connections'] or summary['external_hosts_tested'])
        self.assertEqual([r['protocol'] for r in summary['sessions']],list(self.check.VERSIONS))
        for row in summary['sessions']:
            self.assertTrue(row['paired'] and row['synthetic'])
            self.assertEqual(row['successful_calls'],3)
            self.assertFalse(row['external_host_verified'])

    def test_one_pair_rejects_mixed_sessions_missing_fields_and_extra_logs(self):
        import copy
        a = self.cli('--pair', '2025-11-25')
        b = self.cli('--pair', '2025-11-25')
        self.assertNotEqual(a,b)
        for private in (str(ROOT),'pending review','Could we','https://','observed','clientInfo'):
            self.assertNotIn(private,a)
        checked = json.loads(self.cli('--verify-pair',raw=a.encode()))
        self.assertTrue(checked['paired'])
        self.assertFalse(checked['external_host_verified'])
        first = json.loads(a)
        for key, change in [
                ('server',{'observation_sha256': json.loads(b)['server']['observation_sha256']}),
                ('client',{'marks':list(reversed(first['client']['marks']))}),
                ('client',{'marks':['a'*16]*3}),('client',{'id':4.0}),('client',{'region_count':True}),
                ('client',{'score':81}),('client',{'source_id':'different'}),
                ('client',{'tools':self.check.TOOLS+['review']}),
                ('server',{'protocol':'2026-07-28'}),('server',{'successful_calls':4}),
                ('server',{'external_host_verified':True}),('server',{'errors':False}),
                ('server',{'checks_complete':False}),('client',{'extra':'private-log'})]:
            pair = copy.deepcopy(first)
            pair[key].update(change)
            with self.subTest(key=key,fields=list(change)), self.assertRaises(self.core.Problem):
                self.check.paired(pair)
        for omitted in list(first['client']):
            broken = copy.deepcopy(first)
            del broken['client'][omitted]
            with self.assertRaises(self.core.Problem):
                self.check.paired(broken)
        for raw in [b'{"private-log":0}',b'{"server":0,"server":1}',b'x'*4097,b'\xff',b'',a.encode()*2]:
            out = self.cli('--verify-pair',raw=raw,ok=False)
            self.assertNotIn('private-log',out)
            self.assertEqual(set(json.loads(out)),{'error'})

    def test_fixed_preview_never_opens_a_task_or_changes_settings(self):
        from unittest.mock import patch
        import hosts
        for name in hosts.HOSTS:
            original = hosts.preview(name,'smoke',self.folder)
            fragment = hosts.fixture_preview(name)
            self.assertIn(self.core.dumps(str(ROOT/'tests/host_session.py')),fragment)
            self.assertNotIn(str(self.folder),fragment)
            self.assertNotIn('--state',fragment)
            self.assertNotIn('run.py',fragment)
            self.assertEqual(fragment, original.replace(
                self.core.dumps(['-I','-S','-B',str(ROOT/'run.py'),'--state',str(self.folder),'mcp','smoke']),
                self.core.dumps(hosts.fixture_args())))
        self.assertEqual(self.cli('--preview','codex'),hosts.fixture_preview('codex'))
        with patch.object(hosts,'__file__',str(self.folder/'app/hosts.py')):
            with self.assertRaisesRegex(self.core.Problem,'host_fixture_unavailable'):
                hosts.fixture_preview('generic')

    def test_bad_client_order_or_extra_call_never_completes(self):
        script = [*CMD[:-1],str(ROOT/'tests/host_session.py')]
        meta = {'io.modelcontextprotocol/protocolVersion':'2026-07-28',
                'io.modelcontextprotocol/clientCapabilities':{}}
        def req(number, method, **params):
            params['_meta'] = meta
            return dict(id=number,method=method,params=params,jsonrpc='2.0')
        discover = req(1,'tools/list')
        calls = [req(i,'tools/call',name=n,arguments=args)
                 for i,(n,args) in enumerate(self.check.CALLS,2)]
        for packets in [[*calls,discover],[discover,calls[1],calls[0],calls[2]],
                        [discover,*calls,req(5,'tools/call',name='sources')],
                        [discover,calls[0],calls[0],*calls[1:]]]:
            p = subprocess.run(script,input=''.join(json.dumps(m)+'\n' for m in packets).encode(),
                               cwd=self.folder,capture_output=True,timeout=15,check=True)
            receipt = json.loads(p.stderr)
            self.assertFalse(receipt['checks_complete'] or receipt['external_host_verified'])
            self.assertIsNone(receipt['observation_sha256'])
            self.assertNotIn('probe_mark',receipt)
        self.assertFalse(list(self.folder.iterdir()))

    def test_invalid_pipes_stop_before_any_tools_are_called(self):
        import io
        from types import SimpleNamespace
        from unittest.mock import patch
        for bad,code in [
                (dict(id=True,jsonrpc='2.0',result={}), 'host_check_framing'),
                (dict(id=1,jsonrpc='2.0',result={},error={}), 'host_check_framing'),
                (dict(id=1,jsonrpc='2.0',result={'resultType':'input_required'}),'host_check_protocol'),
                (dict(id=1,jsonrpc='2.0',method='approve'),'host_check_framing')]:
            pipe = SimpleNamespace(stdin=io.BytesIO())
            client = self.check.Client(pipe,'2026-07-28')
            with patch.object(client,'read_line',return_value=bad), self.assertRaisesRegex(self.core.Problem,code):
                client.session()
            self.assertNotIn(b'tools/call',pipe.stdin.getvalue())

    def test_timeout_and_file_changes_stop_the_probe(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        with patch.object(self.check.portable,'pipe_ready',return_value=False):
            with self.assertRaisesRegex(self.core.Problem,'host_check_timeout'):
                self.check.Client(SimpleNamespace(stdout=None),'2025-11-25').read_line()
        with patch.object(self.check.Client, 'session', side_effect=OSError('private-log')), \
                self.assertRaisesRegex(self.core.Problem,'^host_check_stopped$'):
            self.check.check('2025-11-25')
        (self.folder/'unexpected').write_text('marker')
        with self.assertRaisesRegex(self.core.Problem,'host_check_files'):
            self.check.exercise(self.folder,'2025-11-25')


class IsolatedFixture(unittest.TestCase):
    """Portable checks on the macOS command boundary. Never invoke a host or sandbox here."""
    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location('probe_fixture', ROOT/'tests/probe_macos.py')
        cls.probe = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(cls.probe)

    def setUp(self):
        from unittest.mock import patch
        tmp = testenv.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(tmp.cleanup)
        self.base = Path(tmp.name)
        self.entry = self.base/'client'
        from pathlib import PurePosixPath
        runtime = PurePosixPath('/Applications/Xcode.app/Contents/Developer/Library/Frameworks/'
                       'Python3.framework/Versions/test/bin/python3')
        for replacement in (patch.object(self.probe,'PY',runtime),
                            patch.object(self.probe,'host_binary',return_value=(self.entry,[]))):
            replacement.start()
            self.addCleanup(replacement.stop)

    def fixture(self,name='codex'):
        return self.probe.Probe(self.base,name,self.entry,fixture_only=True)

    def test_no_host_in_sandbox_and_only_exact_fixture_commands(self):
        from unittest.mock import patch
        probe = self.probe
        target = self.fixture()
        self.assertIsNone(target.argv)
        self.assertNotIn(str(self.entry),' '.join(target.prefix))
        self.assertIn('HOST='+str(probe.PY),target.prefix)
        self.assertIn('(deny network*)',probe.PROFILE)
        self.assertTrue(all(str(target.work) in target.env[k] for k in
                            ('TMPDIR','CODEX_HOME','CLAUDE_CONFIG_DIR','HOME')))
        py = [str(probe.PY),'-I','-S','-B']
        check = py+[str(target.app/'run.py'),'host-check']
        with patch.object(probe.subprocess,'Popen') as launch:
            for args in [[str(self.entry),'--version'], py+['-c','pass'], py+['untrusted.py'],
                         check+['--preview','claude'], check+['--state','untrusted'],
                         py+['-c',probe.GUARD,'outside','12345']]:
                with self.assertRaisesRegex(probe.Blocked,'fixture_command_required'), target.child(args):
                    self.fail('unexpected process')
            launch.assert_not_called()

    def test_signature_and_isolation_stops_are_final(self):
        from unittest.mock import patch
        probe = self.probe
        with self.assertRaisesRegex(probe.Blocked,'native_signature_required'):
            self.fixture('cursor')
        probe.host_binary.assert_not_called()
        probe.host_binary.side_effect = probe.Blocked('host_signature_unverified')
        with patch.object(probe.subprocess,'Popen') as launch:
            with self.assertRaisesRegex(probe.Blocked,'host_signature_unverified'):
                self.fixture()
            launch.assert_not_called()
        probe.host_binary.side_effect = None
        self.assertFalse(list(self.base.iterdir()))
        target = self.fixture('claude')
        with patch.object(target,'run',return_value=(1,'','')) as attempt:
            with self.assertRaisesRegex(probe.Blocked,'isolation_failed'):
                target.check()
        self.assertEqual(attempt.call_count,1)
        self.assertEqual(attempt.call_args.args[0][4:6],['-c',probe.GUARD])
        self.assertFalse(target.app.exists())

    def test_only_a_complete_offline_report_can_pass(self):
        from unittest.mock import patch
        probe = self.probe
        raw = subprocess.check_output(CMD+['host-check'],timeout=75,text=True,encoding='utf-8')
        self.assertEqual(probe.verify_fixture_report(raw),(5,15))
        for change in [dict(external_hosts_tested=0),dict(live_connections=1),dict(ok=1),
                       dict(sessions=json.loads(raw)['sessions'][:-1]),dict(extra='redacted')]:
            invalid = json.dumps(dict(json.loads(raw),**change),sort_keys=True)+'\n'
            with self.assertRaisesRegex(probe.Blocked,'unexpected_fixture_report'):
                probe.verify_fixture_report(invalid)
        target = self.fixture('claude')
        target.transport = dict(command=str(probe.PY),
                                args=['-I','-S','-B',str(target.app/'tests/host_session.py')])
        preview = target.expected_config()+'\n'
        with patch.object(target,'guard'), patch.object(target,'run') as run:
            run.side_effect = [(0,preview+'more',probe.PREVIEW_WARNING)]
            with self.assertRaisesRegex(probe.Blocked,'unexpected_preview'):
                target.check()
            self.assertEqual(run.call_count,1)
            run.side_effect = [(0,preview,probe.PREVIEW_WARNING),(0,raw,'unexpected')]
            with self.assertRaisesRegex(probe.Blocked,'fixture_exercise_failed'):
                target.check()
            run.side_effect = [(0,preview,probe.PREVIEW_WARNING),(0,raw,'')]
            report = target.check()
        self.assertEqual((report['fixture_calls'],report['calls']),(15,0))
        self.assertFalse(report['host_started'] or report['external_hosts_tested'])
        self.assertNotIn(str(self.base),json.dumps(report))
        self.assertTrue((target.app/'tests/host_session.py').is_file())
        self.assertFalse(target.state.exists())


class Acceptance(unittest.TestCase):
    def test_bind_never_uses_reverse_dns(self):
        from unittest.mock import patch
        sys.path.insert(0, str(ROOT/'app'))
        self.addCleanup(sys.path.pop, 0)
        import desk
        with patch('socket.getfqdn',side_effect=AssertionError), \
                desk.Local(('127.0.0.1',0),desk.Page) as server:
            self.assertEqual(server.server_name,'127.0.0.1')
            self.assertGreater(server.server_port,0)

    def exercise(self,business,expected,*options):
        with testenv.TemporaryDirectory(dir=ROOT,prefix='.review.') as temp:
            state = Path(temp)/'unused'
            p = subprocess.Popen(CMD+['--state',str(state),'demo',business,*options],stderr=subprocess.PIPE,
                                 stdout=subprocess.DEVNULL,stdin=subprocess.DEVNULL)
            try:
                if not testenv.pipe_ready(p.stderr,5):
                    raise TimeoutError("desk_startup")
                url = urlsplit(p.stderr.readline().decode().strip())
                self.assertEqual(url.hostname,'127.0.0.1')
                def request(target='',data=None):
                    c = http.client.HTTPConnection('127.0.0.1',url.port,timeout=3)
                    try:
                        c.request('GET' if data is None else 'POST',url.path+target,
                                  None if data is None else urlencode(data,doseq=True),
                                  headers={'Origin':'http://'+url.netloc,'Content-Type':'application/x-www-form-urlencoded'})
                        with c.getresponse() as r:
                            self.assertEqual(r.status,200,target)
                            return r.read().decode()
                    finally:
                        c.close()
                page = request()
                self.assertIn('离线演示',page)
                self.assertIn('入选 '+str(expected)+' 条',page)
                self.assertIn('action="./review"',page)
                if options:
                    self.assertIn("panel=channels", page)
                    for lang, label in (("zh", "0 个线上连接"), ("en", "0 live connections"), ("ko", "실제 연결 0개")):
                        drawer = request("?ui="+lang+"&panel=channels")
                        self.assertIn(label, drawer)
                        self.assertEqual(drawer.count("<li><strong>"), 15)
                        self.assertIn("mapped_form_sheet", drawer)
                        self.assertIn("platform=tiktok", drawer)
                        self.assertNotIn("platform=youtube", drawer)
                        self.assertNotIn("platform=reddit", drawer)
                        self.assertNotIn("platform=x&", drawer)
                        self.assertNotIn("https://graph.", drawer)
                    result = json.loads(request("export?ui=en&platform=tiktok"))
                    self.assertEqual(result["total"], 1)
                else:
                    self.assertNotIn("panel=channels", page)
                token = re.search('name="csrf" value="([^"]+)"',page)[1]
                rows = json.loads(request('export?order=time&limit=2'))
                self.assertEqual(rows['total'],expected)
                ids = [i['id'] for i in rows['items']]
                self.assertEqual(len(ids),2)
                self.assertIn('审核记录',request('?id='+str(ids[0])))
                request('review',dict(ids=ids,expected='pending',status='approved',csrf=token))
                self.assertEqual(json.loads(request('export?status=approved'))['total'],2)
                sample=dict(platform='sample',text='GEO quote / freight quote',url='https://example.invalid/demo',
                            allowed='yes',csrf=token)
                request('select',sample)
                self.assertIn('duplicates&quot;: 1',request('select',sample))
                self.assertEqual(json.loads(request('export'))['total'],expected+1)
            finally:
                p.terminate()
                p.wait(timeout=4)
                p.stderr.close()
            self.assertFalse(state.exists())

    def test_read_only_host_session_observes_calls_without_trusting_client_identity(self):
        # A direct client can inspect the receipt, but cannot prove an external host ran.
        cli = [*CMD[:-1],str(ROOT/'tests/host_session.py')]
        def run(messages):
            with testenv.TemporaryDirectory(dir=ROOT,prefix='.review.') as d:
                p = subprocess.run(cli,cwd=d,env=testenv.child_env(d),
                                   text=True,encoding='utf-8',input=''.join(json.dumps(m)+'\n' for m in messages),
                                   capture_output=True,timeout=15)
                self.assertEqual(p.returncode,0,p.stderr)
                self.assertEqual(list(Path(d).iterdir()),[])
                self.assertNotIn('untrusted',p.stderr)
                return list(map(json.loads,p.stdout.splitlines())),json.loads(p.stderr)

        for modern in (False,True):
            client = dict(name='untrusted-test',version='untrusted-version')
            v='2026-07-28' if modern else '2025-11-25'
            meta = {'io.modelcontextprotocol/protocolVersion':v,
                    'io.modelcontextprotocol/clientInfo':client,
                    'io.modelcontextprotocol/clientCapabilities':{}}
            def call(i,method,**params):
                if modern:
                    params['_meta']=meta
                return dict(jsonrpc='2.0',id=i,method=method,params=params)
            messages = ([call(1,'server/discover')] if modern else [
                call(1,'initialize',clientInfo=client,protocolVersion=v,capabilities={}),
                dict(jsonrpc='2.0',method='notifications/initialized')])
            messages.append(call(2,'tools/list'))
            out,audit = run(messages)
            self.assertEqual(audit['successful_calls'],0)
            self.assertTrue(audit['discovered'])
            self.assertFalse(audit['checks_complete'])
            self.assertEqual(sorted(t['name'] for t in out[-1]['result']['tools']),
                             ['item','list_items','sources','task_info'])
            messages.extend([call(3,'tools/call',name='task_info'),
                             call(4,'tools/call',name='list_items',arguments={'region':'CA'}),
                             call(5,'tools/call',name='item',arguments={'id':4})])
            out,audit = run(messages)
            self.assertTrue(audit['checks_complete'])
            self.assertEqual(audit['successful_calls'],3)
            self.assertFalse(audit['external_host_verified'])
            self.assertEqual(json.loads(out[-1]['result']['content'][0]['text'])['score'],80)
            out,audit=run(messages+[call(6,'tools/call',name='review',arguments={'note':'untrusted-note'}),
                                    call(7,'tools/call',name='item',arguments={'id':9999})])
            self.assertEqual(out[-2]['error']['code'],-32602)
            self.assertTrue(out[-1]['result']['isError'])
            self.assertFalse(audit['checks_complete'])
            self.assertEqual((audit['successful_calls'],audit['errors']),(3,2))
        with testenv.TemporaryDirectory(dir=ROOT,prefix='.review.') as d:
            p=subprocess.run(cli+['--state','untrusted'],cwd=d,capture_output=True,timeout=10)
            self.assertEqual((p.returncode,list(Path(d).iterdir())),(2,[]))
            self.assertNotIn(b'untrusted',p.stderr)

    def test_host_probe_boundaries(self):
        # No host or host profile is involved in the regular suite.
        import importlib.util
        spec = importlib.util.spec_from_file_location('probe', ROOT/'tests/probe_macos.py')
        probe = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(probe)
        for name in ['codex', 'claude', 'cursor', 'other']:
            with self.subTest(name=name), self.assertRaises(probe.Blocked):
                probe.host_binary(name, Path(sys.executable))
            with self.subTest(name=name), self.assertRaisesRegex(probe.Blocked, 'absolute'):
                probe.host_binary(name, Path('codex'))
        from unittest.mock import patch
        from types import SimpleNamespace
        with testenv.TemporaryDirectory(dir=ROOT,prefix='.review.') as d:
            f = Path(d)/'profiles.json'
            f.write_text('{"geo":{"include":["private-customization"]}}')
            with self.assertRaisesRegex(ValueError,'invalid_fixture'):
                probe.probe_fixtures.pinned(Path(d),f.name)
            with self.assertRaisesRegex(ValueError,'invalid_fixture'):
                probe.probe_fixtures.pinned(ROOT,'README.md')
        home = Path('/private/synthetic-home')
        versions = home/'.local/share/claude/versions'
        bundle = versions/'bundles'/'2.1.349@aaaaaaaaaaaa.bbbbbbbb'/'claude.app/Contents/MacOS/claude'
        for candidate in (versions/'2.1.348',bundle):
            self.assertTrue(probe.claude_layout(home,candidate))
        for candidate in (home/'claude',versions/'current',bundle.with_name('other'),
                          Path(str(bundle).replace('aaaa','xxxx')),Path('/bin/claude')):
            self.assertFalse(probe.claude_layout(home,candidate))
        for name,(identifier,team) in probe.NATIVE.items():
            with patch.object(probe.subprocess,'run',return_value=SimpleNamespace(returncode=1)) as verifier:
                with self.assertRaisesRegex(probe.Blocked,'host_signature_unverified'):
                    probe.signed_host(name,bundle)
                args = verifier.call_args.args[0]
                self.assertEqual(args[:3],['/usr/bin/codesign','--verify','--strict'])
                self.assertTrue(all(t in args[3] for t in ('anchor apple generic',identifier,team)))
                self.assertEqual(args[4],str(bundle))
        self.assertEqual(probe.READ_ONLY, ['item','list_items','sources','task_info'])
        for wording, expected in [
                ('No MCP servers configured (expected in .cursor/mcp.json or ~/.cursor/mcp.json)', True),
                ('No MCP servers configured\nLogin required', False),
                ('Pending approval', False), ('local_review: ready', False)]:
            self.assertEqual(probe.no_project_servers(wording), expected)

    def test_host_probe_rejects_unsolicited_requests(self):
        import importlib.util
        import io
        from types import SimpleNamespace
        spec = importlib.util.spec_from_file_location('probe', ROOT/'tests/probe_macos.py')
        probe = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(probe)
        process = SimpleNamespace(stdin=io.BytesIO())
        rpc = probe.AppServer(process)
        rpc.buffer = b'{"method":"log"}\n{"id":1,"result":{"ok":true}}\n'
        self.assertTrue(rpc.request('initialize', {}, 1)['result']['ok'])
        rpc.buffer = b'{"id":2,"method":"approve","params":{}}\n'
        with self.assertRaisesRegex(probe.Blocked, 'host_request_stop'):
            rpc.request('mcpServerStatus/list', {}, 2)
        sent = [json.loads(line) for line in process.stdin.getvalue().splitlines()]
        self.assertEqual([m['method'] for m in sent], ['initialize', 'mcpServerStatus/list'])
        self.assertTrue(all('result' not in m for m in sent))

    def test_launcher(self):
        # Archive tools may strip the executable bit. The shell fallback needs no chmod.
        launcher=ROOT/'Demo.command'
        if os.name!='posix' or not Path('/usr/bin/python3').is_file():
            self.skipTest('The optional launcher requires /bin/sh and /usr/bin/python3')
        cmd=[str(launcher)] if os.access(launcher,os.X_OK) else ['/bin/sh',str(launcher)]
        p=subprocess.Popen(cmd,stdin=subprocess.DEVNULL,
                           stdout=subprocess.DEVNULL,stderr=subprocess.PIPE,cwd=ROOT/'tests')
        try:
            self.assertTrue(testenv.pipe_ready(p.stderr,6))
            url=urlsplit(p.stderr.readline().decode().strip())
            self.assertEqual(url.hostname,'127.0.0.1')
            c=http.client.HTTPConnection('127.0.0.1',url.port,timeout=3)
            try:
                c.request('GET',url.path+'export?author_ref=channel_a&order=arrival')
                with c.getresponse() as r:
                    self.assertEqual(json.loads(r.read())['total'],2)
            finally:
                c.close()
        finally:
            p.terminate()
            p.wait(timeout=4)
            p.stderr.close()

    def test_geo(self):
        self.exercise('geo',5)

    def test_logistics(self):
        self.exercise('logistics',3)

    def test_synthetic_channels(self):
        for business in ('geo','logistics'):
            with self.subTest(business=business):
                self.exercise(business,8,'--channel','all')

    def test_offline_storage_and_errors(self):
        with testenv.TemporaryDirectory(dir=ROOT,prefix='.review.') as temp:
            def cli(*args, code=0):
                p = subprocess.run(CMD+['--state',temp,*args],timeout=5,capture_output=True)
                self.assertEqual(p.returncode,code,p.stderr)
                return json.loads(p.stderr if code else p.stdout)
            self.assertEqual(cli('feed','one','x','--policy','missing',code=2)['error'],'offline_build')
            self.assertEqual(cli('sources')['connected'],[])
            cli('create','one','geo')
            args = ('feed-file','one','local',str(ROOT/'examples/synthetic.xml'),'--basis','synthetic')
            self.assertEqual(cli(*args)['added'],2)
            self.assertEqual(cli(*args)['duplicates'],2)
            self.assertEqual(cli('list','one')['total'],1)
            self.assertEqual(cli('import','one',str(ROOT/'examples/demo.json'),'--basis','fixture')['added'],9)
            self.assertEqual(cli('info','one')['total'],11)


class Snapshot(unittest.TestCase):
    def setUp(self):
        temp = testenv.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.source = self.base/('原始 DB #1%' if testenv.WINDOWS else '原始 DB #1?')
        self.copy = self.base/'备份 DB'
        testenv.mkdir(self.copy)

    def cli(self, state, *args, error=None):
        p = subprocess.run(CMD+['--state',str(state),*map(str,args)],timeout=10,capture_output=True)
        self.assertEqual(p.returncode, 2 if error else 0, (args,p.stderr))
        self.assertEqual(p.stdout if error else p.stderr,b'')
        response = json.loads(p.stderr if error else p.stdout)
        if error:
            self.assertEqual(response['error'],error)
        return response

    def test_independent_copy(self):
        self.cli(self.source,'create','one','geo')
        self.cli(self.source,'create','two','logistics')
        self.cli(self.source,'import','one',ROOT/'examples/demo.json','--basis','synthetic')
        self.cli(self.source,'review','one','approved',4,'--note','sample')
        before = self.cli(self.source,'show','one',4)
        (self.source/'ignore.txt').write_text('not in the database')
        receipt = self.cli(self.source,'snapshot',self.copy)
        self.assertEqual(receipt,dict(tasks=2,items=9,reviews=1))
        self.assertEqual([f.name for f in self.copy.iterdir()],['local.sqlite'])
        saved = self.copy/'local.sqlite'
        self.assertFalse(saved.samefile(self.source/'local.sqlite'))
        self.assertFalse(testenv.mode(saved) & 0o077)
        self.assertEqual(self.cli(self.copy,'tasks'),['one','two'])
        self.assertEqual(self.cli(self.copy,'show','one',4),before)
        self.cli(self.copy,'review','one','pending',4,'--expected','approved')
        self.assertEqual(self.cli(self.source,'show','one',4),before)
        self.cli(self.source,'snapshot',self.copy,error='snapshot_not_empty')
        self.assertEqual(self.cli(self.copy,'show','one',4)['status'],'pending')

    def test_snapshot_boundaries(self):
        self.cli(self.source,'snapshot',self.copy,error='missing_database')
        self.assertFalse(self.source.exists())
        self.cli(self.source,'create','one','geo')
        self.cli(self.source,'snapshot',self.source,error='snapshot_not_empty')
        testenv.share(self.copy)
        self.cli(self.source,'snapshot',self.copy,error='private_state_required')
        testenv.share(self.copy,False)
        alias = self.base/'alias'
        alias.symlink_to(self.copy,target_is_directory=True)
        self.cli(self.source,'snapshot',alias,error='private_state_required')
        self.assertEqual(list(self.copy.iterdir()),[])
        reserved = self.copy/'keep'
        reserved.write_text('untouched')
        self.cli(self.source,'snapshot',self.copy,error='snapshot_not_empty')
        self.assertEqual(reserved.read_text('utf-8'),'untouched')
        self.assertEqual(list(self.copy.iterdir()),[reserved])

    def test_only_creation_can_bootstrap_a_task_store(self):
        for args in [('tasks',), ('list','one'), ('selection-log','one'), ('info','one'),
                     ('show','one','1'), ('mcp','one'), ('mcp','one','--allow-review'),
                     ('desk','one'), ('desk','one','--allow-browser-stop'),
                     ('import','one','-','--basis','synthetic'),
                     ('review','one','approved','1'), ('browser-runs','one')]:
            with self.subTest(action=args):
                self.cli(self.source,*args,error='missing_database')
                self.assertFalse(self.source.exists())
        testenv.mkdir(self.source)
        self.cli(self.source,'info','unknown',error='missing_database')
        self.assertEqual(list(self.source.iterdir()),[])

    def test_invalid_source_and_links(self):
        testenv.mkdir(self.source)
        db = self.source/'local.sqlite'
        db.write_bytes(b'invalid')
        db.chmod(0o600)
        self.cli(self.source,'snapshot',self.copy,error='invalid_input_or_storage')
        self.assertEqual(list(self.copy.iterdir()),[])
        self.assertEqual(db.read_bytes(),b'invalid')
        linked = self.base/'linked'
        os.link(db,linked)
        self.cli(self.source,'snapshot',self.copy,error='unsafe_database')
        self.cli(self.source,'tasks',error='unsafe_database')
        db.unlink()
        db.symlink_to(linked)
        self.cli(self.source,'snapshot',self.copy,error='unsafe_database')
        self.assertEqual(list(self.copy.iterdir()),[])
        self.assertEqual(linked.read_bytes(),b'invalid')


if __name__=='__main__':
    unittest.main(verbosity=2)
