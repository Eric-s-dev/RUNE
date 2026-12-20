"""Operator-provided public notice projections and bounded, unsigned API contracts."""
from dataclasses import replace
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler
import json
from socketserver import TCPServer
from threading import Thread
from urllib.parse import parse_qs, urlsplit
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
sys.path.insert(0, str(ROOT / 'app'))
import adapters
from adapters import wire
import core
import handoff
import selection
import site_policy
import eforms
import feeds
import ports

SAMPLE = (ROOT/'examples/notice.xml').read_bytes()
TITLE = b'Request for a freight quote for reusable crates'
CLI = [sys.executable, '-I', '-S', '-B', str(ROOT / 'run.py')]


class Procurement(unittest.TestCase):
    def setUp(self):
        for name in ('socket.getaddrinfo', 'socket.create_connection', 'socket.socket'):
            guard = patch(name, side_effect=AssertionError('network_attempt'))
            guard.start()
            self.addCleanup(guard.stop)
        self.db = core.database(':memory:')
        self.addCleanup(self.db.close)
        profiles = core.decode((ROOT/'profiles.json').read_text('utf-8'))
        for business in ['geo', 'logistics']:
            core.create(self.db, business, core.task_config(profiles, business,discard_unmatched=True))

    def ingest(self, xml=SAMPLE, language='ENG'):
        return eforms.receive(self.db, 'logistics', xml, language, synthetic=True)

    def test_projection_replay_and_review(self):
        self.assertEqual(self.ingest()['added'], 1)
        self.assertEqual(self.ingest()['duplicates'], 1)
        core.review(self.db, 'logistics', [1], 'approved')
        self.assertEqual(self.ingest()['duplicates'], 1)
        record = core.get(self.db, 'logistics', 1)
        self.assertEqual(record['score'], 100)
        self.assertEqual(record['origin'], 'ted-eforms')
        self.assertEqual(record['basis'], 'synthetic')
        self.assertEqual(record['status'], 'approved')
        self.assertEqual(record['history'][0]['previous'], 'pending')
        self.assertIsNone(record['published_utc'])
        r = record['evidence']
        self.assertEqual(r['text'], TITLE.decode())
        self.assertEqual(r['language'], 'ENG')
        self.assertEqual(r['source_id'], '00000000-2026:ENG')
        self.assertIn('2026-10-09+02:00', r['context'])
        self.assertIn('cpv=60000000', r['context'])
        self.assertNotIn('published', r)
        self.assertNotIn('region', r)
        self.assertIn('.invalid/', r['url'])
        self.assertEqual(eforms.receive(self.db,'geo',SAMPLE,'ENG',True)['filtered'], {'off_topic': 1})
        self.assertEqual(self.ingest(SAMPLE.replace(TITLE, TITLE+b' - revised'))['added'], 1)

    def test_title_language_and_excluded_fields(self):
        self.assertIn('Demande de devis', eforms.extract(SAMPLE, 'FRA', True)['text'])
        self.assertEqual(self.ingest(language='FRA')['filtered'], {'off_topic': 1})
        for lang in ('DEU', 'EN', 'eng', "x']", 23, None):
            with self.assertRaises(core.Problem):
                self.ingest(language=lang)
        extra = (b'<cac:Contact><cbc:Name>PRIVATE_MARKER</cbc:Name></cac:Contact>'
                 b'<cac:ProcurementProjectLot><cac:ProcurementProject>'
                 b'<cbc:Name languageID="ENG">IGNORED_LOT</cbc:Name>'
                 b'</cac:ProcurementProject></cac:ProcurementProjectLot>')
        self.ingest(SAMPLE.replace(b'</ContractNotice>', extra+b'</ContractNotice>'))
        data = core.dumps(core.get(self.db, 'logistics', 1))
        for word in ('PRIVATE_MARKER', 'IGNORED_LOT', 'Demande de devis'):
            self.assertNotIn(word, data)

    def test_permission_and_id_scopes(self):
        nonzero = SAMPLE.replace(b'00000000-2026', b'99999999-2026')
        for xml, flags in [(SAMPLE, {}), (SAMPLE, dict(permission_ref='fixture', synthetic=True)),
                           (SAMPLE, dict(permission_ref='fixture')), (nonzero, dict(synthetic=True)),
                           (nonzero, dict(permission_ref='untrusted/../text'))]:
            with self.assertRaises(core.Problem):
                eforms.receive(self.db, 'logistics', xml, 'ENG', **flags)
        self.assertEqual(core.details(self.db, 'logistics')['total'], 0)
        result = eforms.receive(self.db, 'logistics', nonzero, 'ENG', permission_ref='synthetic-check')
        self.assertEqual(result['added'], 1)
        record = core.get(self.db, 'logistics', 1)
        self.assertEqual(record['basis'], 'cleared-nonpersonal:synthetic-check')
        self.assertEqual(record['evidence']['url'], 'https://ted.europa.eu/en/notice/-/detail/99999999-2026')

    def test_notice_fields_and_conflicts(self):
        for a, b in [
                (b'schema:xsd:ContractNotice-2', b'schema:xsd:ContractAwardNotice-2'),
                (b'CommonBasicComponents-2', b'ForeignBasicComponents-2'),
                (b'cn-standard', b'can-standard'), (b'competition', b'result'),
                (b'2.3', b'3.0'), (b'ojs-notice-id', b'unknown'),
                (b'00000000-2026', b'../../'), (b'00000000-2026', b'00000000-2027'),
                (b'2026-10-09+02:00', b'2026-02-29'), (b'+02:00', b'+14:59'),
                (b'60000000', b'1234'), (b'listName="cpv"', b'listName="other"'),
                (b'languageID="FRA"', b'languageID="ENG"'),
                (b'</ContractNotice>', b'<cac:ProcurementProject/></ContractNotice>'),
                (b'</efac:Publication>', b'</efac:Publication><efac:Publication/>'),
                (TITLE, b'<i>nested</i>'), (TITLE, b' '), (TITLE, b'freight login required'),
                (TITLE, b'sample@site.invalid'), (TITLE, b'https://example.invalid/other'),
                (TITLE, b'X'*513)]:
            self.assertIn(a, SAMPLE)
            with self.subTest(mutation=a), self.assertRaises(core.Problem):
                self.ingest(SAMPLE.replace(a,b))
        self.assertEqual(core.details(self.db, 'logistics')['total'], 0)

    def test_xml_limits_and_entity_safety(self):
        for raw, error in [
                (b'', 'size_limit'), (b' '*(feeds.CAP+1), 'size_limit'),
                (b'<a>'*33+b'</a>'*33, 'xml_limit'),
                (b'<a>'+b'<b/>'*5000+b'</a>', 'xml_limit'),
                (b'<a '+b' '.join(b'x%d="1"'%i for i in range(41))+b'/>', 'xml_limit'),
                (b'<a>\0</a>', 'unsafe_xml'), (b'<a>', 'invalid_xml'),
                (b'<!DOCTYPE x [<!ENTITY x SYSTEM "file:///fixture.invalid">]><x>&x;</x>', 'unsafe_xml'),
                (b'<!ENTITY bogus "x">', 'unsafe_xml')]:
            with self.subTest(error=error), self.assertRaisesRegex(core.Problem, '^'+error+'$'):
                self.ingest(raw)
        self.assertEqual(core.details(self.db, 'logistics')['total'], 0)

    def test_real_cli_uses_only_synthetic_stdin(self):
        with testenv.TemporaryDirectory(prefix='.review.', dir=ROOT) as tmp:
            def call(args, raw=b'', expected=0):
                p = subprocess.run(CLI+['--state',tmp]+args, input=raw, capture_output=True, timeout=6)
                self.assertEqual(p.returncode,expected,p.stderr)
                return json.loads(p.stdout if not expected else p.stderr)
            call(['create','rfq','logistics'])
            args = ['notice-file','rfq','-','--language','ENG','--synthetic']
            self.assertEqual(call(args, SAMPLE)['added'], 1)
            self.assertEqual(call(args, SAMPLE)['duplicates'], 1)
            self.assertEqual(call(args,b'<bad>',2),dict(error='invalid_xml'))
            self.assertEqual(call(['list','rfq','--platform','ted'])['total'],1)
            self.assertIn('ted_eforms_file',call(['sources'])['inputs'])

class LocalHTTP(unittest.TestCase):
    """Only the target, headers and body travel over loopback. Ignore the planned origin."""
    def setUp(self):
        self.inbox = []

        class Receiver(BaseHTTPRequestHandler):
            def do_GET(server):
                payload = server.rfile.read(int(server.headers.get('Content-Length', '0')))
                self.inbox.append((server.command, server.path, server.headers, payload))
                status, media, raw = self.reply
                server.send_response(status)
                server.send_header('Content-Type', media)
                server.send_header('Content-Length', str(len(raw)))
                if 300 <= status < 400:
                    server.send_header('Location','https://fixture.example.invalid/never')
                server.end_headers()
                server.wfile.write(raw)

            do_POST = do_GET

            def log_message(server, *_):
                pass

        self.srv = TCPServer(('127.0.0.1', 0), Receiver)
        self.addCleanup(self.srv.server_close)
        worker = Thread(target=self.srv.serve_forever, kwargs={'poll_interval': 0.01}, daemon=True)
        worker.start()
        self.addCleanup(worker.join, 3)
        self.addCleanup(self.srv.shutdown)

    def exchange(self, request, raw, status=200, media='application/json; charset=UTF-8'):
        self.reply = status, media, raw
        host, port = self.srv.server_address
        self.assertEqual(host, '127.0.0.1')
        count = len(self.inbox)
        client = HTTPConnection(host, port, timeout=3)
        try:
            client.request(request.method, request.target, body=request.payload or None,
                           headers=dict(request.headers))
            with client.getresponse() as response:
                self.assertEqual(len(self.inbox), count+1)
                method, target, headers, payload = self.inbox[-1]
                self.assertEqual((method, target, payload), (request.method, request.target, request.payload))
                self.assertEqual(headers['Host'], '127.0.0.1:' + str(port))
                self.assertIsNone(headers.get('Cookie'))
                self.assertIsNone(headers.get('Authorization'))
                self.assertEqual(headers['Accept'], 'application/json')
                return wire.response(response.status, response.headers['Content-Type'],
                                     response.read(wire.MAX_RESPONSE+1))
        finally:
            client.close()

    def test_loopback_for_every_page_of_all_http_contracts(self):
        checked = set()
        for a in adapters.CONTRACTS:
            if a.event:
                continue
            checked.add((a.platform, a.capability))
            data = adapters.example(a)
            cursor = None
            for page in data['pages']:
                req = wire.prepare(a, cursor)
                with self.subTest(name=a.capability, page=page['status']):
                    raw = core.dumps(page['body']).encode()
                    decoded = self.exchange(req, raw)
                    self.assertEqual(decoded, page)
                    parsed = adapters.parse_exchange(a, decoded)
                    cursor = parsed.cursor
                    self.assertNotIn('example.invalid', req.target)
                    self.assertTrue(req.target.startswith('/'))
                    self.assertNotIn('access_token', req.target)
                    if req.method == 'POST':
                        self.assertEqual(dict(req.headers)['Content-Length'], str(len(req.payload)))
                        self.assertEqual(json.loads(req.payload)['max_count'], 20)
                    else:
                        self.assertEqual(req.payload, b'')
            self.assertIsNone(cursor)
        self.assertEqual(checked, set(wire.READS))
        self.assertEqual((len(checked), len(self.inbox)), (9, 17))

    def test_failures_redirect_auth_quota_and_bad_media_stop(self):
        a = adapters.lookup('youtube')
        req = wire.prepare(a)
        for status, media, raw, code in [
                (301, 'text/html', b'denied', 'redirect_blocked'),
                (307, 'application/json', b'{}', 'redirect_blocked'),
                (401, 'application/json', b'', 'authorization_required'),
                (402, 'application/json', b'{}', 'payment_required'),
                (403, 'text/plain', b'denied', 'permission_denied'),
                (403, 'application/json', b'{"error":{"errors":[{"reason":"quotaExceeded"}]}}', 'quota_exhausted'),
                (429, 'text/plain', b'', 'rate_limited'),
                (500, 'application/json', b'{}', 'upstream_unavailable'),
                (200, 'text/html', b'login', 'unexpected_content_type'),
                (200, 'application/json', b'{}{}', 'invalid_json'),
                (200, 'application/json', b'{"a":1,"a":2}', 'invalid_json'),
                (200, 'application/json', b'[]', 'invalid_payload'),
                (200, 'application/json', b'{"authORization":"synthetic"}', 'credential_field'),
                (200, 'application/json', b'\xff', 'invalid_encoding')]:
            before = len(self.inbox)
            with self.subTest(status=status, code=code), self.assertRaisesRegex(core.Problem,'^'+code+'$'):
                adapters.parse_exchange(a, self.exchange(req, raw, status, media))
            self.assertEqual(len(self.inbox), before+1)

    def test_strict_headers_and_byte_bound(self):
        for kind in ('identity, gzip', 'gzip', 'br', None):
            with self.assertRaisesRegex(core.Problem,'unexpected_encoding'):
                wire.response(200, 'application/json', b'{}', kind)
        for media in ['application/json;CHARSET="UTF-8', 'application/json; charset=latin1',
                      'application/json\n', 'text/plain', 'application/json;text/html', None, 12]:
            with self.assertRaisesRegex(core.Problem,'unexpected_content_type'):
                wire.response(200, media, b'{}')
        with self.assertRaisesRegex(core.Problem, 'size_limit'):
            wire.response(200,'application/json', b' '*(wire.MAX_RESPONSE+1))
        self.assertEqual(wire.response(200,'application/json; charset="utf-8"', b'{}')['body'], {})


class ChannelPaths(unittest.TestCase):
    def test_independent_first_page_scope_and_continuations(self):
        self.assertEqual(set(wire.SCOPES), set(wire.READS))
        for a in adapters.CONTRACTS:
            if a.event:
                continue
            with self.subTest(route=a.capability):
                original = a.build(a.resource, None)
                for alternate in (replace(a,resource='elsewhere'),replace(a,page_size=200)):
                    with self.assertRaisesRegex(core.Problem,'request_scope_changed'):
                        wire.prepare(alternate)
                for field in original.query:
                    def changed(resource,cursor):
                        plan = a.build(resource,cursor)
                        value = plan.query[field]
                        altered = value+',username' if type(value) is str else float(value)
                        return replace(plan,query=dict(plan.query,**{field:altered}))
                    with self.assertRaisesRegex(core.Problem,'request_scope_changed'):
                        wire.prepare(replace(a,build=changed))
                def drift(resource,cursor):
                    return replace(a.build(resource,cursor), json_content=not original.json_content)
                with self.assertRaisesRegex(core.Problem,'request_scope_changed'):
                    wire.prepare(replace(a,build=drift))
        a = adapters.lookup('instagram')
        def extra(resource,cursor):
            r = a.build(resource,cursor)
            return replace(r,query=dict(r.query,fields='id,text,timestamp,username'))
        for cursor in (None,'after'):
            with self.assertRaisesRegex(core.Problem,'request_scope_changed'):
                wire.prepare(replace(a,build=extra),cursor)
        a = adapters.lookup('tiktok','authorized_videos')
        with self.assertRaisesRegex(core.Problem,'request_scope_changed'):
            wire.prepare(replace(a,build=lambda r,c:replace(a.build(r,c),body={'max_count':20.0})))

    def test_each_fixed_event_has_an_independent_binding(self):
        from adapters import readiness
        self.assertEqual(set(readiness.ROUTES),set(adapters.INDEX))
        self.assertEqual(set(readiness.EVENTS),set(adapters.INDEX)-set(wire.READS))
        for a in adapters.CONTRACTS:
            prep = ports.sources(a.platform,a.capability)['contract']['preparation']
            self.assertTrue(prep['required_checks'])
            self.assertIn('withdrawal_and_erasure',prep['production_checks'])
            self.assertEqual(prep['fallback'],'stop')
            self.assertFalse(prep['live_ready'] or prep['authorization_verified'] or prep['live_transport'])
            if a.isolated or a.kind not in ('form','inquiry'):
                self.assertEqual(prep['offline_path'],'contract_only')
            if not a.event:
                continue
            original = a.build(a.resource,None)
            for change in [dict(resource='other'),dict(context=(('unexpected','context'),)),
                           dict(page_size=True),dict(build=lambda *_: replace(original,route='other')),
                           dict(build=lambda *_: replace(original,body={'fields':'additional'}))]:
                with self.assertRaisesRegex(core.Problem,'event_scope_changed'):
                    adapters.describe(replace(a,**change))
        with self.assertRaisesRegex(core.Problem,'unreviewed_route'):
            adapters.describe(replace(adapters.lookup('wechat'),capability='new_route'))

    def test_challenge_vector_is_not_an_encrypted_message(self):
        from adapters import callbacks
        result = adapters.builtin_trace('xiaohongshu')['callback_check']
        self.assertTrue(result['matched'])
        self.assertEqual(result['stage'],'get_challenge_only')
        for field in ('trusted_delivery_verified','decrypted','dispatched','body_authenticated','post_verified'):
            self.assertIs(result[field],False)
        self.assertNotIn('demo-challenge',core.dumps(result))
        for key,value in [('nonce','other'),('timestamp',123),('timestamp','1767225601'),
                          ('signature','a'*40),('echostr','changed'),('unexpected','ignored')]:
            with self.assertRaises(core.Problem):
                callbacks.challenge(dict(callbacks.XHS_GET,**{key:value}))
        for key in callbacks.XHS_GET:
            with self.assertRaises(core.Problem):
                callbacks.challenge({k:v for k,v in callbacks.XHS_GET.items() if k!=key})

    def test_tccc_time_window_delivery_and_body_binding(self):
        from adapters import callbacks
        from copy import deepcopy
        for a in [x for x in adapters.CONTRACTS if x.platform=='wechat']:
            pages = adapters.example(a)['pages']
            report = adapters.builtin_trace(a.platform,a.capability)['callback_check']
            self.assertEqual((report['checked'],report['unique_requests'],report['repeated_requests']),(3,2,1))
            self.assertFalse(report['trusted_delivery_verified'] or report['body_authenticated'])
            seen = {}
            def check(idx=0,delta=0,**change):
                return callbacks.message_check(a,dict(callbacks.TCCC_QUERY,**change),pages[idx],
                                               callbacks.EPOCH+delta,seen)
            for shift in [-61,61]:
                with self.assertRaisesRegex(core.Problem,'outside_callback_window'):
                    check(delta=shift)
            for key,val in [('Sign','b'*64),('RequestTime','1767225601'),('RequestID','other'),
                            ('RequestTime','not-seconds'),('SdkAppid','123'),('CallbackCommand','other')]:
                with self.assertRaises(core.Problem):
                    check(**{key:val})
            with self.assertRaisesRegex(core.Problem,'unknown_callback_fixture'):
                check(1)
            self.assertEqual(seen,{})
            self.assertTrue(check(0,-60))
            self.assertFalse(check(2,60))
            with self.assertRaisesRegex(core.Problem,'delivery_conflict'):
                check(1)
            with self.assertRaisesRegex(core.Problem,'outside_callback_window'):
                check(2,61)
            self.assertTrue(check(1,RequestID='demo-request-b'))
            self.assertEqual(len(seen),2)
            changed = deepcopy(pages[0])
            changed['body']['MsgBody'][0]['MsgContent']['Text']='unrelated'
            with self.assertRaisesRegex(core.Problem,'unknown_callback_fixture'):
                callbacks.message_check(a,callbacks.TCCC_QUERY,changed,callbacks.EPOCH,{})
            for private in ('demo-request-',callbacks.TCCC_QUERY['Sign'],callbacks.MATERIAL,
                            'fixture-service','MsgBody'):
                self.assertNotIn(private,core.dumps([report,list(seen.values())]))

    def test_each_path_has_a_source_and_a_stop_rule(self):
        self.assertEqual(set(ports.CHANNELS), set(adapters.NAMES))
        inventory = ports.sources()['unavailable']
        roadmap = (ROOT/'docs/roadmap.md').read_text('utf-8')
        for a in adapters.CONTRACTS:
            with self.subTest(contract=a.capability):
                detail = ports.sources(a.platform, a.capability)
                paths = detail['paths']
                self.assertEqual(paths, inventory[a.platform]['paths'])
                self.assertFalse(any(paths[k] for k in ('browser_automation', 'live_authorization',
                                                           'online_transport', 'account_access', 'outreach')))
                self.assertEqual(paths['user_selection'], 'only_cleared_nonpersonal_excerpts')
                self.assertEqual(paths['on_access_barrier'], 'stop')
                self.assertEqual(paths['live_quota'], 'unverified')
                self.assertEqual(paths['live_region'], 'unverified')
                self.assertEqual(paths['reference'], 'docs/roadmap.md#'+a.platform)
                self.assertIn('<a name="'+a.platform+'"></a>', roadmap)
                self.assertTrue((ROOT/paths['browser_reference']).is_file())
                self.assertEqual(detail['contract']['input_stage'],
                                 'decoded_event' if a.event else 'unsigned_request')
                self.assertEqual(detail['contract']['permitted_output'],
                                 'validation_only' if a.isolated else 'bundled_demo_only')
                with self.assertRaisesRegex(core.Problem, '^adapter_not_connected$'):
                    ports.platform_status(a.platform,a.capability)

    def test_every_known_platform_and_subdomain_excluded_from_feed_and_browser(self):
        for suffix in site_policy.SOCIAL:
            for domain in (suffix, 'sub.'+suffix):
                with self.subTest(domain=domain):
                    self.assertTrue(site_policy.excluded(domain))
                    self.assertIn(suffix, handoff.BLOCKED)
                    with self.assertRaisesRegex(core.Problem, 'platform_not_feed'):
                        feeds.endpoint('https://' + domain + '/feed.xml')
        self.assertFalse(site_policy.excluded('unrelated-example.edu'))

    def test_manual_barriers_before_storage(self):
        db = core.database(':memory:')
        self.addCleanup(db.close)
        core.create(db,'sample',core.task_config(core.decode((ROOT/'profiles.json').read_text('utf-8')),'geo'))
        signals = {'challenge':'安全验证', 'rate_limited':'Too many requests',
                   'access_denied':'403 Forbidden', 'login_required':'로그인이 필요합니다'}
        for name, example in signals.items():
            for field in ('text', 'context'):
                row = dict(platform='provided', url='https://example.invalid/entry', text='GEO quote')
                row[field] = 'GEO quote ' + example
                with self.subTest(name=name, field=field), self.assertRaisesRegex(core.Problem, name):
                    selection.receive(db,'sample',row,'synthetic')
        self.assertEqual(core.details(db,'sample')['total'], 0)
        self.assertEqual(selection.log(db,'sample'), [])

    def test_trace_cannot_be_combined_with_external_input(self):
        with testenv.TemporaryDirectory(prefix='.review.', dir=ROOT) as tmp:
            cmd = CLI + ['--state',str(Path(tmp)/'unused'),'contract']
            for args in [['douyin','--trace','--synthetic-json','-'],
                         ['wechat','--trace','--example'], ['--trace']]:
                p = subprocess.run(cmd+args, input=b'SYNTHETIC_MARKER',capture_output=True,timeout=4)
                self.assertEqual(p.returncode,2)
                self.assertFalse(p.stdout)
                self.assertNotIn(b'SYNTHETIC_MARKER',p.stderr)
            for name in ('xiaohongshu','douyin','wechat','instagram','reddit'):
                output = subprocess.check_output(cmd+[name,'--trace'],timeout=5)
                self.assertEqual(json.loads(output),adapters.builtin_trace(name))
            self.assertFalse(list(Path(tmp).iterdir()))

    def test_every_event_is_distinct_from_http(self):
        events = 0
        for a in adapters.CONTRACTS:
            activity = adapters.builtin_trace(a.platform, a.capability)
            self.assertEqual(len(activity['steps']), activity['pages'])
            for step in activity['steps']:
                self.assertFalse(step['dispatched'])
                self.assertEqual(step['method'], a.method)
                if a.event:
                    self.assertFalse(step['trusted_delivery_verified'])
                    self.assertNotIn('origin', step)
                    self.assertNotIn('target', step)
                    self.assertNotIn('body_utf8', step)
                else:
                    self.assertFalse(step['authentication'])
                    self.assertNotIn('event', step)
                    self.assertNotIn('access_token', core.dumps(step))
            if a.event:
                events += 1
                with self.assertRaisesRegex(core.Problem,'not_http_contract'):
                    wire.prepare(a)
        self.assertEqual(events,6)

    def test_fixed_hosts_paths_and_cursor_encoding(self):
        a = adapters.lookup('instagram')
        request = wire.prepare(a, 'A+/=:%')
        self.assertEqual(request.host,'graph.instagram.com')
        self.assertEqual(request.method,'GET')
        self.assertIn('after=A%2B%2F%3D%3A%25',request.target)
        self.assertEqual(parse_qs(urlsplit(request.target).query)['after'],['A+/=:%'])
        for bad in ('a&access_token=x','a?\r\nb',[],True,''):
            with self.assertRaises(core.Problem):
                wire.prepare(a,bad)
        for host, route in [('example.invalid', '/v27.0/90002/comments'),
                            ('graph.instagram.com', '/v27.0/90003/comments'),
                            ('graph.instagram.com', '/v27.0/90002/comments?token=x')]:
            with self.assertRaisesRegex(core.Problem,'endpoint_changed'):
                wire.prepare(replace(a,build=lambda *_: replace(a.build(a.resource,None),
                                                              route='https://'+host+route)))
        for patch_data, code in [
                (dict(query={'authorization':'synthetic'}),'unexpected_parameter'),
                (dict(body={'key':'synthetic'}),'unexpected_body'),
                (dict(method='DELETE'),'unexpected_method')]:
            with self.assertRaisesRegex(core.Problem,code):
                wire.prepare(replace(a,build=lambda *_: replace(a.build(a.resource,None),**patch_data)))
        with self.assertRaisesRegex(core.Problem,'request_scope_changed'):
            wire.prepare(replace(a,build=lambda resource,cursor:
                         a.build(resource,None) if cursor is None else
                         replace(a.build(resource,cursor),query={'fields':'unexpected'})), 'next')

    def test_custom_response_pagination_never_appears_in_diagnostics(self):
        a = adapters.lookup('facebook')
        fixture = adapters.example(a)
        fixture['pages'][0]['body']['paging'] = dict(cursors=dict(after='privateMarker'),
                                                   next='https://fixture.invalid/secretMarker')
        report = core.dumps(adapters.report(a.platform, a.capability, fixture))
        for word in ['privateMarker','secretMarker','service_request','steps']:
            self.assertNotIn(word, report)


if __name__ == '__main__':
    unittest.main(verbosity=2)
