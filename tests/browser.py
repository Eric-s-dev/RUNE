"""Synthetic browser handoff, CLI, transport and local UI tests. No external sites."""
import concurrent.futures
from contextlib import closing
import http.client
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import threading
import unittest
from unittest.mock import patch
from urllib.parse import urlencode

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
sys.path.insert(0, str(ROOT / 'app'))
import browser_client as client
import browser_demo
import core
import desk
import handoff as flow
import mcp
import selection
import storage

TASK = 'briefs'
SAMPLE = browser_demo.sample('examples/browser-policy.json')
TEXT = 'Looking for an AI search specialist. Can we get a quote?'
BASIC = dict(url=SAMPLE['url'], platform='site', text=TEXT)
OWNED = dict(SAMPLE, url='https://partner.example.edu/notices', basis='written',
             valid_until='2031-01-01T00:00:00Z')
PROFILE = core.task_config(browser_demo.sample('profiles.json'), 'geo',discard_unmatched=True)
CLI = [sys.executable, '-I', '-S', '-B', str(ROOT / 'run.py')]
MAC = sys.platform == 'darwin' and Path('/usr/bin/osascript').is_file()


def form(plan):
    return {k: plan[k] for k in ('ticket', 'url', 'section')}


def visible(fields):
    return dict(fields, outcome='visible', review='permitted_nonpersonal', text=TEXT)


def meta():
    return {mcp.PREFIX+'protocolVersion': mcp.MODERN, mcp.PREFIX+'clientCapabilities': {}}


class State(unittest.TestCase):
    def setUp(self):
        self.addCleanup(os.umask, os.umask(0o077))
        self.space = testenv.TemporaryDirectory(prefix='.review.', dir=ROOT)
        self.addCleanup(self.space.cleanup)
        self.root = Path(self.space.name)
        self.store = self.root/'private'
        self.dbfile = storage.database_path(self.store)
        self.db = core.database(self.dbfile)
        self.addCleanup(self.db.close)
        core.create(self.db, TASK, PROFILE)
        core.create(self.db, 'other', PROFILE)
        self.time = 1_800_000_000_000
        clock = patch.object(flow, 'now_ms', side_effect=lambda: self.time)
        clock.start()
        self.addCleanup(clock.stop)

    def grant(self, policy=SAMPLE):
        self.run_id = flow.start(self.db, TASK, policy, True)['run']
        return self.run_id

    def op(self, action, data=None):
        return flow.operate(self.db, TASK, self.run_id, action, data)

    def reserve(self):
        return form(self.op('next'))

    def start_read(self):
        fields = self.reserve()
        self.assertEqual(self.op('check', dict(fields, access='public_no_login'))['action'],
                         'read_visible_text_once')
        return fields

    def count(self):
        return core.details(self.db, TASK)['total']


class Selections(State):
    def test_manual_hash_audit_no_text_or_second_record(self):
        for action in ('added', 'duplicates'):
            self.assertEqual(selection.receive(self.db, TASK, BASIC, 'synthetic')[action], 1)
        selection.receive(self.db, TASK, dict(BASIC, text='Unrelated'), 'synthetic')
        events = selection.log(self.db, TASK)
        self.assertEqual([event['outcome'] for event in events], ['off_topic', 'duplicate', 'added'])
        self.assertEqual(events[1]['input_hash'], events[2]['input_hash'])
        self.assertEqual(events[0]['basis_hash'], core.digest('synthetic'))
        for s in (TEXT, SAMPLE['url'], 'synthetic'):
            self.assertNotIn(s, str(events))
        self.assertEqual([], selection.log(self.db, 'other'))
        self.assertEqual(core.get(self.db, TASK, 1)['origin'], 'browser')
        self.assertEqual(flow.recent(self.db, TASK), [])

    def test_manual_rejects_credentials_fields_and_bulk(self):
        bad = [None, [BASIC], dict(BASIC, script='inert'), dict(BASIC, cookie=''),
               dict(BASIC, url=''), dict(BASIC, text='\u202eAB'), dict(BASIC, text='x'*4001),
               dict(BASIC, text='API_KEY=placeholder'), dict(BASIC, context='<iframe>'),
               dict(BASIC, text='微信号：synthetic'), dict(BASIC, text='연락처: sample'),
               dict(BASIC, text='电话000-0000-0000'), dict(BASIC, text='号码００００００００００'),
               dict(BASIC, platform='No spaces'), dict(BASIC, alias='sample')]
        bad += [dict(BASIC, url=url) for url in (
            'file:///local', 'https://a.invalid?q=hidden', 'https://a.invalid/../sign',
            'https://a.invalid/#x', 'https://a.invalid:443/', 'https://a.invalid/login',
            'https://a.invalid//brief', 'https://a.invalid/%23', 'https://user@a.invalid/')]
        for row in bad:
            with self.assertRaises(core.Problem):
                selection.receive(self.db, TASK, row, 'sample')
        self.assertEqual(self.count(), 0)
        self.assertEqual(selection.log(self.db, TASK), [])

    def test_manual_permission_and_local_json_form(self):
        # Run each local HTTP request in a thread. SQLite stays on this thread.
        def request(enabled, fields, origin=True):
            with desk.server(self.db, TASK, 'fixture' if enabled else '', False) as s:
                def client_request():
                    conn = http.client.HTTPConnection(s.host, timeout=3)
                    try:
                        payload = dict(csrf=s.token, allowed='yes', payload=core.dumps(BASIC))
                        payload.update(fields)
                        conn.request('POST', s.prefix + '/selection-json', urlencode(payload),
                                     {'Content-Type': 'application/x-www-form-urlencoded',
                                      'Origin': 'http://' + s.host if origin else 'null'})
                        response = conn.getresponse()
                        page = response.read().decode()
                        self.assertNotIn(TEXT, page)
                        return response.status
                    finally:
                        conn.close()
                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    reply = pool.submit(client_request)
                    s.timeout = 4
                    s.handle_request()
                    return reply.result()
        self.assertEqual(request(False, {}), 403)
        self.assertEqual(request(True, {}, False), 403)
        # Send more than the handler's buffered reader can prefetch.
        self.assertEqual(request(True, {'payload':'x'*60000}, False), 403)
        self.assertEqual(request(True, {'csrf': 'no'}), 403)
        for extra in ({'allowed': 'no'}, {'token': 'no'}, {'payload': '[]'},
                      {'payload': '{"a":1,"a":2}'}, {'ids': '1'}):
            self.assertEqual(request(True, extra), 400)
        for language in ('zh', 'en', 'ko'):
            self.assertEqual(request(True, {'ui': language}), 200)
        self.assertEqual(self.count(), 1)
        self.assertEqual(len(selection.log(self.db, TASK)), 3)

    def test_error_close_bounds(self):
        import socket
        from unittest.mock import Mock
        client = Mock()
        client.gettimeout.return_value = 4
        client.recv.side_effect = lambda n: b'x'*n
        desk.finish_rejection(client, 0)
        client.shutdown.assert_called_once_with(socket.SHUT_WR)
        self.assertGreater(client.recv.call_count,0)
        self.assertLessEqual(sum(call.args[0] for call in client.recv.call_args_list),desk.intake_desk.MAX_BODY)
        client.settimeout.assert_called_with(0)

    def test_manual_atomic_log_insertion(self):
        self.db.execute("""CREATE TRIGGER no_log BEFORE INSERT ON selections
                           BEGIN SELECT RAISE(ABORT,'synthetic'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            selection.receive(self.db, TASK, BASIC, 'fixture')
        self.assertEqual(self.count(), 0)
        self.assertEqual(selection.log(self.db, TASK), [])


class Handoff(State):
    def test_replacement_invalidates_sessions_even_with_matching_stamp(self):
        run = self.grant()
        server = mcp.Server(self.db,TASK,'synthetic',True,allow_export=True)
        browser = mcp.Server(self.db,TASK,browser_run=run)
        with desk.server(self.db,TASK,'synthetic',True) as web, closing(core.database(self.dbfile)) as peer:
            with peer:
                peer.execute('PRAGMA defer_foreign_keys=1')
                peer.execute("UPDATE tasks SET name='old' WHERE name=?", (TASK,))
                peer.execute("UPDATE audit_events SET task='old' WHERE task=?", (TASK,))
                peer.execute("INSERT INTO tasks SELECT ?,config,created FROM tasks WHERE name='old'",(TASK,))
            self.assertFalse(peer.execute('PRAGMA foreign_key_check').fetchall())
            core.ingest(peer,TASK,[BASIC],'json','demo')
            for name,args in [('task_info',{}),('list_items',{}),('item',dict(id=1)),
                              ('export_approved',{}),('add_selection',BASIC),
                              ('review',dict(id=1,status='approved',expected='pending'))]:
                with self.subTest(name=name), self.assertRaisesRegex(core.Problem,'reconnect'):
                    server.invoke(name,args)
            with self.assertRaisesRegex(core.Problem,'reconnect'):
                browser.invoke('browser_next',{})
            with self.assertRaisesRegex(core.Problem,'reconnect'):
                flow.operate(peer,TASK,run,'next')
            with self.assertRaisesRegex(core.Problem,'reconnect'):
                desk.render(web.db,web.task,{},web.token,web.basis,True)
            self.assertEqual(mcp.Server(self.db,TASK).invoke('item',dict(id=1))['status'],'pending')
            self.assertFalse(peer.execute('SELECT * FROM selections').fetchall())

    def test_explicit_grant_narrow_scope_and_no_network(self):
        for enabled in (None, 1, 'yes', False):
            with self.assertRaisesRegex(core.Problem, 'permission_required'):
                flow.start(self.db, TASK, SAMPLE, enabled)
        for changes in (
            {'basis': 'public'}, {'basis': 'owner'}, {'purpose': 'other'}, {'task': 'other'},
            {'permission_ref': 'bad permission'}, {'url': 'https://other.invalid/brief'},
            {'language': 'a'*20}, {'cookie': 'declined'}, {'allow': True},
            {'ttl_seconds': 59}, {'ttl_seconds': 3601}, {'ttl_seconds': True},
            {'min_interval_seconds': 59}, {'min_interval_seconds': '60'}, {'sections': []},
            {'sections': ['one', 'one']}, {'sections': ['main *']}, {'sections': ['#id']},
            {'sections': ['x'+str(i) for i in range(11)]}, {'sections': ['a', 'b'], 'ttl_seconds': 60},
        ):
            with self.subTest(changes=changes), self.assertRaises(core.Problem):
                self.grant(dict(SAMPLE, **changes))
        for expiry in ('2020-01-01T00:00:00Z', None, '2027-01-15', '2027-01-15T08:00:30Z'):
            with self.assertRaises(core.Problem):
                self.grant(dict(OWNED, valid_until=expiry))
        with patch('socket.getaddrinfo', side_effect=AssertionError), \
                patch('socket.socket', side_effect=AssertionError):
            self.grant(OWNED)
            self.assertEqual(self.op('status')['state'], 'ready')
            self.assertEqual(self.op('submit', visible(self.start_read()))['state'], 'complete')
            self.assertEqual(core.get(self.db, TASK, 1)['basis'], 'written/sample-owner/'+self.run_id)
            self.grant(dict(OWNED, basis='owner'))

    def test_excluded_domains_and_unsafe_urls(self):
        for host in flow.BLOCKED:
            for prefix in ('', 'a.b.'):
                with self.subTest(host=host, prefix=prefix), self.assertRaises(core.Problem):
                    self.grant(dict(OWNED, url='https://'+prefix+host+'/news'))
        for url in ('http://site.edu/post', 'https://127.0.0.1/', 'https://localhost/',
                    'https://[::1]/', 'https://site.edu/%2f', 'https://xn--test.edu/',
                    'https://site.edu/a/../b', 'https://site.edu:443/', 'https://a@site.invalid/a',
                    'https://site.edu/?q=1', 'https://site.edu/abc#test', 'https://site.edu./',
                    'https://site.edu/auth/path', 'https://site.edu/path//other',
                    'https://site.edu/'+'x'*201, 'https://site.edu/<script>'):
            with self.subTest(url=url), self.assertRaises(core.Problem):
                self.grant(dict(OWNED, url=url))
        self.assertFalse(flow.recent(self.db, TASK))

    def test_success_fingerprint_replay_and_redacted_audit(self):
        self.grant()
        with self.assertRaisesRegex(core.Problem, 'unknown_run'):
            flow.operate(self.db, 'other', self.run_id, 'audit')
        fields = self.start_read()
        result = self.op('submit', visible(fields))
        self.assertEqual((result['processed'], result['result']['added'], result['state']), (1, 1, 'complete'))
        audit = self.op('audit')
        self.assertEqual([e['event'] for e in audit['events']],
                         ['granted', 'reserved', 'checked', 'received', 'complete'])
        for private in (fields['ticket'], fields['url'], TEXT, 'ticket_hash'):
            self.assertNotIn(private, core.dumps(audit))
            self.assertNotIn(private, core.dumps(flow.recent(self.db, TASK)))
        self.assertEqual(self.op('submit', visible(fields))['error'], 'run_closed')
        self.assertEqual(self.op('next')['action'], 'halt')
        self.assertEqual(self.op('stop')['state'], 'complete')
        self.assertEqual(self.op('audit'), audit)
        item = core.get(self.db, TASK, 1)
        self.assertEqual((item['origin'], item['status'], item['score']), ('authorized-browser', 'pending', 100))
        self.assertEqual(item['evidence']['source_id'], core.digest([fields['url'], 'search']))
        self.assertEqual(selection.log(self.db, TASK), [])
        self.time += 60000
        self.grant()
        self.assertEqual(self.op('submit', visible(self.start_read()))['result']['duplicates'], 1)
        self.assertEqual(self.count(), 1)

    def test_local_browser_panel_read_only_expiry_and_no_ticket_disclosure(self):
        import views
        run = self.grant()
        fields = self.reserve()
        before = self.db.total_changes
        for lang in ('zh', 'en', 'ko'):
            q = dict(panel='browser', ui=lang)
            body = views.render(self.db, TASK, q, 'csrf', '', False)[0]
            self.assertIn(run, body)
            self.assertNotIn('action="./browser-stop"', body)
            self.assertNotIn(fields['ticket'], body)
            self.assertNotIn(fields['url'], body)
            writable = views.render(self.db, TASK, q, 'csrf', '', False, allow_stop=True)[0]
            self.assertIn('action="./browser-stop"', writable)
            self.assertNotIn('action="./review"', writable)
        self.time += flow.WINDOW
        self.assertEqual(flow.panel(self.db, TASK)[0]['state'], 'elapsed')
        self.assertEqual(self.db.total_changes, before)
        self.assertEqual(self.op('status')['reason'], 'ticket_expired')

    def test_lease_and_permission_timeouts_and_clock(self):
        self.grant()
        fields = self.reserve()
        self.assertEqual(self.op('next')['action'], 'hold')
        self.assertNotIn('ticket', self.op('next'))
        self.time += 60000
        self.assertEqual(self.op('submit', visible(fields))['reason'], 'ticket_expired')
        self.grant()
        self.time += 600000
        self.assertEqual(flow.recent(self.db, TASK)[0]['reason'], 'expired')
        self.grant()
        self.time -= 1
        self.assertEqual(self.op('next')['reason'], 'clock_rollback')
        self.assertEqual(self.count(), 0)

    def test_state_machine_rejects_bad_lease_check_scope_and_credentials(self):
        for change, expected in (
            ({'url': 'https://other.invalid/request'}, 'scope_changed'),
            ({'section': 'other'}, 'scope_changed'), ({'ticket': 'forged'}, 'invalid_ticket'),
            ({'text': 'x'*2001}, 'bad_receipt'), ({'text': 'Cookie: test-only'}, 'sensitive'),
            ({'review': 'no'}, 'bad_receipt'), ({'text': 1}, 'bad_receipt'),
            ({'outcome': 'other'}, 'bad_receipt'), ({'headers': {}}, 'bad_receipt')
        ):
            self.grant()
            payload = dict(visible(self.start_read()), **change)
            reply = self.op('submit', payload)
            self.assertEqual((reply['error'], reply['state']), (expected, 'stopped'))
            self.assertEqual(self.op('next')['action'], 'halt')
            self.time += flow.DAY
        self.grant()
        self.assertEqual(self.op('submit', visible(self.reserve()))['error'], 'bad_receipt')
        self.time += flow.DAY
        self.grant()
        self.assertEqual(self.op('check', dict(self.reserve(), access='authenticated'))['error'], 'check_failed')
        self.time += flow.DAY
        self.grant()
        fields = self.start_read()
        self.assertEqual(self.op('check', dict(fields, access='public_no_login'))['error'], 'check_failed')
        self.assertEqual(self.count(), 0)

    def test_all_guard_signals_terminate_and_do_not_store(self):
        for reason in flow.STOPS:
            self.grant()
            result = self.op('submit', dict(ticket=self.reserve()['ticket'], outcome=reason))
            self.assertEqual((result['state'], result['reason']), ('stopped', reason))
            self.assertEqual(self.op('next')['error'], 'run_closed')
            if reason == 'rate_limited':
                self.grant()
                self.assertEqual(self.op('next')['retry_after_seconds'], 86400)
                self.op('stop')
            self.time += flow.DAY
        self.assertEqual(self.count(), 0)

    def test_cross_task_cooldown_and_max_rolling_day(self):
        self.grant(dict(SAMPLE, min_interval_seconds=90))
        self.start_read()
        self.op('stop')
        other = flow.start(self.db, 'other', dict(SAMPLE, task='other'), True)['run']
        with self.assertRaisesRegex(core.Problem, 'host_busy'):
            self.grant()
        with closing(core.database(self.dbfile)) as db2:
            for _ in range(5):
                reply = flow.operate(db2, 'other', other, 'next')
                self.assertEqual((reply['action'], reply['retry_after_seconds']), ('wait', 90))
            audit = flow.operate(db2, 'other', other, 'audit')
            self.assertEqual(len(audit['events']), 2)
            flow.operate(db2, 'other', other, 'stop')
        self.time += 90000
        for _ in range(flow.MAX_DAILY-1):
            self.grant()
            self.assertEqual(self.op('next')['action'], 'check_open_page')
            self.op('stop')
            self.time += 60000
        self.grant()
        self.assertEqual(self.op('next')['reason'], 'daily_limit')
        self.time += flow.DAY
        self.grant()
        self.assertEqual(self.op('next')['action'], 'check_open_page')

    def test_unreported_access_barriers_never_reach_the_inbox(self):
        groups = {
            'challenge': ('CAPTCHA required', '请完成安全验证', '보안 문자 입력'),
            'login_required': ('Sign in to view', '登录后查看', '로그인이 필요합니다'),
            'rate_limited': ('Too many requests', '访问频繁', '요청 횟수 초과'),
            'access_denied': ('403 Forbidden', '无权访问', '접근이 제한되었습니다')
        }
        for reason, samples in groups.items():
            for value in samples:
                self.grant()
                result = self.op('submit', dict(visible(self.start_read()), text=TEXT+' '+value))
                self.assertEqual((result['state'], result['error']), ('stopped', reason))
                self.assertNotIn(value, str(self.op('audit')))
                self.time += flow.DAY
        self.assertEqual(self.count(), 0)

    def test_region_scope_and_language_are_explicit_not_inferred(self):
        policy = dict(SAMPLE, region='서울', language='ko-KR')
        self.grant(policy)
        result = self.op('submit', dict(visible(self.start_read()), text='AI 검색 견적을 부탁합니다'))
        self.assertEqual(result['result']['added'], 1)
        row = core.search(self.db, TASK, region='서울')['items'][0]
        self.assertEqual((row['language'], row['region']), ('ko-KR', '서울'))
        self.assertEqual(core.search(self.db, TASK, region='CA')['total'], 0)
        self.grant({k:v for k,v in SAMPLE.items() if k not in ('region','language')})
        self.time += flow.WINDOW
        self.op('submit', visible(self.start_read()))
        evidence = core.get(self.db, TASK, 2)['evidence']
        self.assertNotIn('region', evidence)
        self.assertNotIn('language', evidence)

    def test_fixture_substitution_fails_before_storage(self):
        self.grant()
        with patch.object(browser_demo, 'HTML_SHA256', 'changed'), self.assertRaisesRegex(core.Problem, 'fixture_changed'):
            browser_demo.fixture(self.db, TASK, self.run_id)
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.op('status')['state'], 'stopped')

    def test_multiple_slots_throttle_after_capture_and_filter(self):
        self.grant(dict(SAMPLE, sections=['search', 'other']))
        fields = self.start_read()
        self.time += 59000
        self.assertEqual(self.op('submit', visible(fields))['state'], 'ready')
        self.time += 59999
        self.assertEqual(self.op('next')['retry_after_seconds'], 1)
        self.time += 1
        fields = self.start_read()
        self.assertEqual(fields['section'], 'other')
        out = self.op('submit', dict(visible(fields), text='Unrelated words'))
        self.assertEqual((out['result']['filtered'], out['processed']), ({'off_topic': 1}, 2))
        self.assertEqual(self.count(), 1)

    def test_two_writers_get_one_lease_and_external_stop_persists(self):
        run_id = self.grant()
        barrier = threading.Barrier(2)

        def reserve(_):
            with closing(core.database(self.dbfile)) as db:
                barrier.wait(timeout=3)
                return flow.operate(db, TASK, run_id, 'next')

        with concurrent.futures.ThreadPoolExecutor(max_workers=2) as pool:
            replies = list(pool.map(reserve, range(2)))
        self.assertEqual(sorted(r['action'] for r in replies), ['check_open_page', 'hold'])
        lease = form(next(r for r in replies if 'ticket' in r))
        with closing(core.database(self.dbfile)) as db:
            flow.operate(db, TASK, run_id, 'stop')
        self.assertEqual(self.op('check', dict(lease, access='public_no_login'))['reason'], 'operator_stop')
        self.assertEqual(self.op('submit', visible(lease))['error'], 'run_closed')
        self.assertEqual(self.count(), 0)

    def test_receipt_transaction_rolls_back_with_audit_failure(self):
        self.grant()
        fields = self.start_read()
        self.db.execute("""CREATE TRIGGER bad_audit BEFORE INSERT ON browser_events
            WHEN new.event='received' BEGIN SELECT RAISE(ABORT,'synthetic'); END""")
        with self.assertRaises(sqlite3.IntegrityError):
            self.op('submit', visible(fields))
        self.assertEqual(self.count(), 0)
        self.assertEqual(self.op('status')['processed'], 0)
        self.assertEqual(self.op('stop')['state'], 'stopped')

    def test_snapshot_keeps_history_without_cloning_permission(self):
        self.grant()
        fields = self.start_read()
        dest = self.root/'copy'
        testenv.mkdir(dest)
        storage.snapshot(self.store, dest)
        with closing(core.database(storage.database_path(dest))) as copy:
            self.assertEqual(flow.operate(copy, TASK, self.run_id, 'status')['reason'], 'snapshot')
            self.assertEqual(flow.operate(copy, TASK, self.run_id, 'submit', visible(fields))['error'], 'run_closed')
            self.assertEqual(flow.operate(copy, TASK, self.run_id, 'audit')['events'][-1]['event'], 'stopped')
            self.assertIsNone(copy.execute('SELECT ticket_hash FROM browser_runs').fetchone()[0])
        self.assertEqual(self.op('submit', visible(fields))['state'], 'complete')


class FakePage:
    """Metadata-only checks and one visible read. No URL or ticket is opened."""
    def __init__(self, **custom):
        self.reads = []
        self.inspections = 0
        self.allowed = True
        self.view = client.View(SAMPLE['url'], 'document-1', 'public_no_login')
        self.text = TEXT
        self.after = None
        self.__dict__.update(custom)

    def observe(self):
        self.inspections += 1
        if self.after and self.reads:
            return self.after
        return self.view

    def permitted(self, fingerprint):
        return self.allowed and fingerprint == core.digest(SAMPLE)

    def read_visible(self, document, section, cap):
        self.reads.append((document, section, cap))
        return self.text


class Client(State):
    def call(self, name, arguments):
        self.assertIn(name, mcp.handoff_catalog())
        return self.op(name[8:], arguments)

    def test_step_and_read_once_without_receipt_or_page_credentials(self):
        self.grant()
        host = FakePage()
        result = client.step(SAMPLE, self.call, host)
        self.assertEqual((result['state'], result['result']['added']), ('complete', 1))
        self.assertEqual((host.inspections, host.reads), (3, [('document-1', 'search', 2000)]))
        self.assertEqual(client.step(SAMPLE, self.call, host)['action'], 'halt')
        self.assertEqual(len(host.reads), 1)
        self.grant()
        host = FakePage()
        self.assertEqual(client.step(SAMPLE, self.call, host)['action'], 'wait')
        self.assertEqual((host.inspections, host.reads), (0, []))

    def test_no_read_after_revocation_cancel_redirect_or_access_barrier(self):
        for before in (client.View(SAMPLE['url'], '1', 'challenge'),
                       client.View(SAMPLE['url'], '1', 'login_required'),
                       client.View(SAMPLE['url'], '1', 'unknown'),
                       client.View(SAMPLE['url']+'?query', '1', 'public_no_login'),
                       client.View(SAMPLE['url'], '', 'public_no_login')):
            self.grant()
            host = FakePage(view=before)
            self.assertEqual(client.step(SAMPLE, self.call, host)['state'], 'stopped')
            self.assertEqual(host.reads, [])
            self.time += flow.DAY
        for cancel in (True, False):
            self.grant()
            host = FakePage(allowed=cancel)
            self.assertEqual(client.step(SAMPLE, self.call, host, lambda: cancel)['state'], 'stopped')
            self.assertEqual(host.inspections, 0)
        self.assertEqual(self.count(), 0)

    def test_interrupt_and_guard_after_read_discards_text(self):
        for after in (client.View(SAMPLE['url'], 'document-2', 'public_no_login'),
                      client.View(SAMPLE['url'], 'document-1', 'rate_limited'),
                      client.View(SAMPLE['url']+'/', 'document-1', 'public_no_login')):
            self.grant()
            host = FakePage(after=after)
            result = client.step(SAMPLE, self.call, host)
            self.assertEqual((result['state'], len(host.reads)), ('stopped', 1))
            self.assertNotIn(TEXT, str(result))
            self.time += flow.DAY
        self.grant()
        host = FakePage()
        self.assertEqual(client.step(SAMPLE, self.call, host, lambda: bool(host.reads))['reason'], 'cancelled')
        self.time += flow.DAY
        self.grant()
        host = FakePage()
        with patch.object(host, 'read_visible', side_effect=KeyboardInterrupt), self.assertRaises(KeyboardInterrupt):
            client.step(SAMPLE, self.call, host)
        self.assertEqual(self.op('status')['state'], 'stopped')
        self.assertEqual(self.count(), 0)

    def test_host_error_injected_plan_and_secret_never_reach_storage(self):
        def broken(name, arguments):
            result = self.call(name, arguments)
            if name == 'browser_next':
                result['section'] = 'other'
            return result
        self.grant()
        host = FakePage()
        self.assertEqual(client.step(SAMPLE, broken, host)['reason'], 'scope_changed')
        self.assertEqual(host.inspections, 0)
        self.time += flow.DAY
        self.grant()
        secret = 'Cookie: synthetic-placeholder'
        self.assertEqual(client.step(SAMPLE, self.call, FakePage(text=secret))['reason'], 'sensitive')
        self.assertNotIn(secret, str(self.op('audit')))
        self.time += flow.DAY
        self.grant()
        with patch.object(host, 'observe', side_effect=RuntimeError(secret)):
            result = client.step(SAMPLE, self.call, host)
        self.assertEqual(result['reason'], 'host_error')
        self.assertNotIn(secret, str(result))
        self.assertEqual(self.count(), 0)
        def lost(name, arguments):
            raise OSError(secret)
        self.assertEqual(client.step(SAMPLE, lost, host), dict(action='halt', error='stop_unconfirmed'))

    def test_remote_stop_in_final_check_prevents_read(self):
        self.grant()
        host = FakePage()

        def stopping(name, arguments):
            if name == 'browser_status' and host.inspections:
                self.op('stop')
            return self.call(name, arguments)

        result = client.step(SAMPLE, stopping, host)
        self.assertEqual((result['state'], result['reason']), ('stopped', 'operator_stop'))
        self.assertEqual(host.reads, [])

    def test_barrier_discarded_before_submit_and_stop_ack_required(self):
        self.grant()
        receipts = []
        def report(name, args):
            if name == 'browser_submit':
                receipts.append(set(args))
            return self.call(name, args)
        result = client.step(SAMPLE, report, FakePage(text=TEXT+' 请先登录'))
        self.assertEqual(result['reason'], 'login_required')
        self.assertEqual(receipts, [{'ticket', 'outcome'}])
        self.assertEqual(self.count(), 0)
        def unavailable(name, args):
            return {'error': 'not_confirmed'}
        self.assertEqual(client.step(SAMPLE, unavailable, FakePage())['error'], 'stop_unconfirmed')

    def test_reservation_expired_before_read(self):
        self.grant()
        host = FakePage()

        def stale(name, arguments):
            data = self.call(name, arguments)
            if name == 'browser_check':
                self.time += flow.WINDOW
            return data

        result = client.step(SAMPLE, stale, host)
        self.assertEqual(result['reason'], 'ticket_expired')
        self.assertEqual(host.reads, [])
        self.assertEqual(self.count(), 0)


class BoundProtocol(State):
    def test_no_grants_or_ambient_data_in_bound_mode(self):
        run = self.grant()
        normal = mcp.Server(self.db, TASK)
        self.assertEqual(set(normal.tools), {'task_info', 'list_items', 'item', 'sources'})
        for basis, writable in (('yes', False), ('', True), ('yes', True)):
            with self.assertRaisesRegex(core.Problem, 'exclusive_browser_session'):
                mcp.Server(self.db, TASK, basis, writable, run)
        bound = mcp.Server(self.db, TASK, browser_run=run)
        self.assertEqual(set(bound.tools), {'browser_'+k for k in ('next','status','stop','audit','submit','check')})
        for name in ('review', 'browser_start', 'navigate', 'add_selection', 'list_items', 'item', 'sources'):
            with self.assertRaises(mcp.Fault):
                bound.call(dict(name=name, arguments={}))
        with self.assertRaises(mcp.Fault):
            bound.call(dict(name='browser_next', arguments={'url': SAMPLE['url']}))
        self.assertEqual(self.op('status')['state'], 'ready')
        self.reserve()
        with self.assertRaises(mcp.Fault):
            bound.call(dict(name='browser_submit', arguments={'headers': {}}))
        self.assertEqual(self.op('status')['state'], 'stopped')

    def test_bound_legacy_and_modern_calls_see_same_stop(self):
        run = self.grant()
        legacy = mcp.Server(self.db, TASK, browser_run=run)
        modern = mcp.Server(self.db, TASK, browser_run=run)
        initialized = legacy.request('initialize', dict(capabilities={}, protocolVersion=mcp.LEGACY[0],
                                                        clientInfo=dict(name='fixture', version='1')))
        self.assertEqual(initialized['protocolVersion'], mcp.LEGACY[0])
        self.assertIsNone(legacy.handle(b'{"jsonrpc":"2.0","method":"notifications/initialized"}'))
        first = legacy.request('tools/call', dict(name='browser_next'))
        fields = form(core.decode(first['content'][0]['text']))
        final = modern.request('tools/call', dict(name='browser_stop', _meta=meta()))
        self.assertFalse(final['isError'])
        self.assertTrue(legacy.request('tools/call', dict(name='browser_submit', arguments=visible(fields)))['isError'])
        self.assertEqual(self.count(), 0)


class Processes(unittest.TestCase):
    def setUp(self):
        self.space = testenv.TemporaryDirectory(dir=ROOT, prefix='.review.')
        self.addCleanup(self.space.cleanup)
        self.cmd = CLI + ['--state', str(Path(self.space.name)/'local')]
        self.cli('create', TASK, 'geo')

    def cli(self, *args, data='', error=None):
        p = subprocess.run(self.cmd+list(args), text=True,encoding='utf-8', capture_output=True, timeout=10,
                           input=data if isinstance(data, str) else core.dumps(data), cwd=ROOT)
        self.assertEqual(p.returncode, 2 if error else 0, (p.stdout[:100], p.stderr[:100]))
        self.assertEqual(p.stdout if error else p.stderr, '')
        reply = core.decode(p.stderr if error else p.stdout)
        if error:
            self.assertEqual(reply['error'], error)
        return reply

    def grant(self):
        return self.cli('browser-start', TASK, '--policy', 'examples/browser-policy.json',
                        '--confirm-permission')['run']

    def test_cli_fixture_selection_and_list(self):
        self.cli('browser-start', TASK, '--policy', 'examples/browser-policy.json', error='permission_required')
        run = self.grant()
        self.assertEqual(self.cli('browser-runs', TASK)[0]['run'], run)
        self.assertEqual(self.cli('browser-fixture', TASK, run)['state'], 'complete')
        self.cli('browser-fixture', TASK, run, error='run_closed')
        self.assertEqual(self.cli('browser-status', TASK, run)['state'], 'complete')
        self.assertEqual(self.cli('browser-audit', TASK, run)['events'][-1]['event'], 'complete')
        self.cli('select', TASK, '--basis', 'synthetic', data=dict(BASIC, text=TEXT+' Again.'))
        self.assertEqual(self.cli('selection-log', TASK)[0]['outcome'], 'added')
        items = self.cli('list', TASK)['items']
        self.assertEqual(len(items), 2)
        self.assertEqual([self.cli('show', TASK, str(i['id']))['origin'] for i in items],
                         ['browser', 'authorized-browser'])

    def test_cli_bad_json_halts_and_does_not_echo(self):
        run = self.grant()
        self.cli('browser-next', TASK, run)
        self.cli('browser-submit', TASK, run, data='{"invalid":"sensitive-value"', error='bad_receipt')
        result = self.cli('browser-status', TASK, run)
        self.assertEqual(result['state'], 'stopped')
        self.assertNotIn('sensitive-value', str(self.cli('browser-audit', TASK, run)))

    def test_parallel_cli_single_reservation_then_stop(self):
        run = self.grant()
        workers = [subprocess.Popen(self.cmd+['browser-next', TASK, run], cwd=ROOT,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE) for _ in range(2)]
        try:
            replies = [core.decode(worker.communicate(timeout=6)[0]) for worker in workers]
            self.assertEqual([worker.returncode for worker in workers], [0, 0])
        finally:
            for worker in workers:
                if worker.poll() is None:
                    worker.kill()
                    worker.communicate()
        self.assertEqual(sorted(r['action'] for r in replies), ['check_open_page','hold'])
        fields = form(next(r for r in replies if 'ticket' in r))
        ready = self.cli('browser-check', TASK, run, data=dict(fields, access='public_no_login'))
        self.assertEqual(ready['action'], 'read_visible_text_once')
        self.assertEqual(self.cli('browser-stop', TASK, run)['reason'], 'operator_stop')
        self.cli('browser-submit', TASK, run, data=visible(fields), error='run_closed')
        self.assertEqual(self.cli('list', TASK)['total'], 0)

    def test_guarded_stop_in_desk_cancels_real_lease(self):
        import select
        from urllib.parse import urlsplit
        run = self.grant()
        fields = form(self.cli('browser-next', TASK, run))
        for enabled in (False, True):
            cmd = self.cmd+['desk', TASK]+(['--allow-browser-stop'] if enabled else [])
            with subprocess.Popen(cmd, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                  stderr=subprocess.PIPE, cwd=ROOT) as server:
                try:
                    self.assertTrue(testenv.pipe_ready(server.stderr,4))
                    address = urlsplit(server.stderr.readline().decode().strip())
                    self.assertEqual(address.hostname, '127.0.0.1')
                    def request(target, data=None):
                        conn = http.client.HTTPConnection('127.0.0.1', address.port, timeout=4)
                        try:
                            if data is None:
                                conn.request('GET', address.path+target)
                            else:
                                conn.request('POST', address.path+target, urlencode(data),
                                             {'Content-Type':'application/x-www-form-urlencoded',
                                              'Origin':'http://'+address.netloc})
                            reply = conn.getresponse()
                            return reply.status, reply.read().decode()
                        finally:
                            conn.close()
                    status, body = request('?panel=browser')
                    self.assertEqual(status, 200)
                    self.assertIn(run, body)
                    self.assertEqual('action="./browser-stop"' in body, enabled)
                    self.assertNotIn(fields['ticket'], body)
                    self.assertEqual(request('browser-stop', dict(csrf='wrong', run=run))[0], 403)
                    if enabled:
                        token = re.search(r'name="csrf" value="([^"]+)"', body).group(1)
                        data = dict(csrf=token, run=run)
                        self.assertEqual(request('browser-stop', dict(data, url=SAMPLE['url']))[0], 400)
                        status, reply = request('browser-stop', data)
                        self.assertEqual(status, 200)
                        self.assertIn('operator_stop', reply)
                        self.assertNotIn('action="./browser-stop"', request('?panel=browser')[1])
                finally:
                    server.terminate()
                    server.wait(timeout=4)
        reply = self.cli('browser-submit', TASK, run, data=visible(fields), error='run_closed')
        self.assertEqual(reply['reason'], 'operator_stop')
        self.assertEqual(self.cli('info', TASK)['total'], 0)

    def test_actual_stdio_and_host_callback(self):
        run = self.grant()
        cmd = self.cmd+['mcp', TASK, '--browser-run', run]
        self.cli('mcp', TASK, '--browser-run', run, '--allow-review', error='exclusive_browser_session')
        with subprocess.Popen(cmd, text=True,encoding='utf-8', stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.PIPE, cwd=ROOT) as worker:
            import select
            sequence = []

            def call(name, arguments):
                sequence.append(name)
                request = dict(jsonrpc='2.0', method='tools/call', id=len(sequence),
                               params=dict(name=name, arguments=arguments, _meta=meta()))
                worker.stdin.write(core.dumps(request)+'\n')
                worker.stdin.flush()
                self.assertTrue(testenv.pipe_ready(worker.stdout,4))
                reply = core.decode(worker.stdout.readline())
                self.assertEqual(reply['id'], len(sequence))
                self.assertFalse(reply['result']['isError'])
                return core.decode(reply['result']['content'][0]['text'])

            try:
                result = client.step(SAMPLE, call, FakePage())
                self.assertEqual(result['state'], 'complete')
                self.assertEqual(sequence, ['browser_status','browser_next','browser_check','browser_status','browser_submit'])
                audit = call('browser_audit', {})
                self.assertNotIn(TEXT, str(audit))
            finally:
                worker.stdin.close()
                try:
                    worker.wait(timeout=4)
                except subprocess.TimeoutExpired:
                    worker.kill()
                    worker.wait()
            self.assertEqual((worker.returncode, worker.stdout.read(), worker.stderr.read()), (0, '', ''))
        self.assertEqual(self.cli('info', TASK)['counts']['pending'], 1)


class LocalSurfaces(unittest.TestCase):
    def test_offline_engines_share_record_and_use_no_remote_pages(self):
        for business in ('geo', 'logistics'):
            response = browser_demo.demo(business)
            self.assertEqual((response['network'], response['live_browser'], response['engine']),
                             (False, False, 'text_fixture'))
            self.assertEqual(response['page']['total'], 1)
            self.assertEqual(response['page']['items'][0]['score'], 100)
            self.assertEqual(response['receipt']['state'], 'complete')

    def test_static_preview_and_extension_permissions(self):
        folder = ROOT/'browser'
        manifest = core.decode((folder/'manifest.json').read_text('utf-8'))
        self.assertEqual(manifest['manifest_version'], 3)
        self.assertEqual(manifest['permissions'], ['contextMenus'])
        self.assertEqual(manifest['incognito'], 'not_allowed')
        for key in ('host_permissions', 'content_scripts', 'externally_connectable',
                    'optional_permissions', 'web_accessible_resources'):
            self.assertNotIn(key, manifest)
        page = (folder/'selection.html').read_text('utf-8')
        for source in (page, manifest['content_security_policy']['extension_pages']):
            self.assertIn("default-src 'none'", source)
            self.assertIn("connect-src 'none'", source)
        self.assertNotRegex(page, r'(?:src|href)="(?:https?:|//)')
        for path in folder.glob('*.js'):
            js = path.read_text('utf-8')
            self.assertNotRegex(js, r'fetch\(|XMLHttpRequest|WebSocket|sendBeacon|chrome\.(storage|scripting|cookies)'
                                    r'|navigator\.clipboard|localStorage|sessionStorage|innerHTML|eval\(')
        raw = (folder/'bounds.js').read_text('utf-8').split('const denied = [')[1].split(']')[0]
        self.assertEqual(tuple(re.findall(r'[a-z0-9.-]+', raw)), flow.BLOCKED)

    def jxa(self, *args, data=None):
        with testenv.TemporaryDirectory(prefix='.review.', dir=ROOT) as space:
            env = dict(HOME=space, TMPDIR=space, PATH='/usr/bin:/bin', LANG='en_US.UTF-8')
            process = subprocess.run(['/usr/bin/osascript', '-l', 'JavaScript', *args], cwd=space, env=env,
                                     input=data, capture_output=True, timeout=14, text=True,encoding='utf-8')
            self.assertEqual(process.returncode, 0, process.stderr[:300])
            return core.decode(process.stdout)

    @unittest.skipUnless(MAC, 'Requires the system JavaScript interpreter on macOS')
    def test_mv3_synthetic_messages_no_extension_installed(self):
        scripts = ['browser/bounds.js', 'tests/menu.js', 'browser/worker.js']
        js = '\n'.join((ROOT / path).read_text(encoding='utf-8') for path in scripts)
        self.assertGreater(self.jxa('-', data=js+'\ntest();\n')['passed'], 50)

    @unittest.skipUnless(MAC, 'Optional native macOS rendering')
    def test_native_review_page_select_synthetic_text_across_locales(self):
        for language, width in (('zh', 1150), ('en', 390), ('ko', 800)):
            result = self.jxa(str(ROOT/'tests/preview.js'), str(ROOT/'browser'), language, str(width))
            self.assertGreaterEqual(result['total'], 15)
            self.assertEqual(result['result'], BASIC)
            with closing(core.database(':memory:')) as db:
                core.create(db, TASK, PROFILE)
                self.assertEqual(selection.receive(db, TASK, result['result'], 'synthetic')['added'], 1)

    @unittest.skipUnless(MAC, 'Optional native macOS rendering')
    def test_native_one_visible_read_and_pinned_html(self):
        import local_webkit
        for business in ('geo', 'logistics'):
            data = browser_demo.demo(business, webkit=True)
            self.assertFalse(data['network'])
            self.assertEqual(data['engine'], 'local_webkit')
            self.assertEqual(data['page']['items'][0]['excerpt'],
                             browser_demo.demo(business)['page']['items'][0]['excerpt'])
            self.assertEqual([e['event'] for e in data['audit']['events']],
                             ['granted','reserved','checked','received','complete'])
        with patch.object(browser_demo, 'HTML_SHA256', 'changed'), self.assertRaisesRegex(core.Problem, 'fixture_changed'):
            with local_webkit.page(SAMPLE):
                self.fail('must refuse altered sample')
        with self.assertRaisesRegex(core.Problem, 'fixture_only'):
            with local_webkit.page(OWNED):
                self.fail('must refuse external URLs')


if __name__ == '__main__':
    unittest.main(verbosity=2)
