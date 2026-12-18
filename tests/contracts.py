"""No vendor traffic. Real serializers and parsers, fabricated wire shapes only."""
from copy import deepcopy
from pathlib import Path
import json
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "app"))
import adapters
import core
import feeds
import ledger
import mcp
import ports
import rehearsal
from adapters import CONTRACTS, demo_rows, example, lookup, report

CLI = [sys.executable, "-I", "-S", "-B", str(ROOT / "run.py")]


def paged(platform):
    return lookup(platform, "authorized_videos" if platform in ("tiktok", "kuaishou") else None)


def fixture(platform):
    return example(paged(platform))


def body(data, i=0):
    return data["pages"][i]["body"]


def parsed(platform, data):
    a = lookup(platform, data["capability"])
    return adapters._replay(a, data)[1]


class Rehearsal(unittest.TestCase):
    def setUp(self):
        for name in ('socket.getaddrinfo','socket.create_connection','socket.socket'):
            guard = patch(name,side_effect=AssertionError('unexpected_network'))
            guard.start()
            self.addCleanup(guard.stop)

    def exercise(self, platform='wechat', capability=None, business='geo'):
        lab = rehearsal.Exercise(lookup(platform,capability),business)
        self.addCleanup(lab.close)
        return lab

    def assert_empty(self,lab):
        self.assertFalse(lab.db.in_transaction)
        self.assertFalse(lab.db.execute('SELECT * FROM checkpoints').fetchall())
        self.assertEqual(core.details(lab.db,rehearsal.TASK)['total'],0)
        self.assertEqual([row['action'] for row in ledger.events(lab.db,rehearsal.TASK)],['create'])

    def test_all_routes_end_to_end_and_separate_permissions(self):
        with patch('subprocess.Popen',side_effect=AssertionError('external_process')):
            summary = rehearsal.rehearse()
        self.assertEqual(summary['schema'],'rune.rehearsal.v1')
        self.assertEqual((summary['contracts'],summary['business_runs']),(15,14))
        self.assertTrue(summary['synthetic'])
        for k in ('network','connected','persisted','authorization_verified','outreach','external_hosts_tested'):
            self.assertFalse(summary[k])
        self.assertEqual({(r['platform'],r['capability']) for r in summary['routes']},set(adapters.INDEX))
        self.assertEqual({(r['platform'],r['capability']) for r in summary['routes'] if r['runs']},
                         set(rehearsal.PINNED))
        for row in summary['routes']:
            a = lookup(row['platform'],row['capability'])
            if a.kind not in ('form','inquiry') or a.isolated:
                self.assertEqual((row['path'],row['runs']),('contract_only',[]))
                with self.assertRaisesRegex(core.Problem,'contract_only'):
                    rehearsal.Exercise(a,'geo')
                continue
            self.assertEqual([b['business'] for b in row['runs']],['geo','logistics'])
            for run in row['runs']:
                self.assertEqual(run['score'],sum(run['points'].values()))
                self.assertEqual(run['score'],50 if a.platform=='kuaishou' else 100)
                self.assertEqual((run['added'],run['approved_before_hold'],run['visible_after_hold'],
                                  run['erased_in_memory'],run['committed_windows']),(1,1,0,1,3))
                self.assertTrue(run['duplicate_delivery_skipped'] and run['duplicate_record_skipped'])
                self.assertTrue(run['replay_after_erasure_blocked'] and run['revoked_grant_blocked'])
                self.assertFalse(run['external_host_verified'])
        for private in ('fixture-service','demo-operator','service_request','demo-0',
                        'fixture-owner','looking for','报价','https://','fixture-sheet'):
            self.assertNotIn(private,core.dumps(summary).lower())

    def test_grant_binds_all_dimensions_and_rules(self):
        from dataclasses import replace
        lab = self.exercise('facebook')
        changes = dict(route=('tiktok','mapped_form_sheet'),resource='other',business='logistics',
                       fields=('all',), records=('601',), permissions=(), app='other',
                       owner='another',region='KR',purpose='outreach')
        for key,value in changes.items():
            lab.grant.scope = replace(lab.scope,**{key:value})
            with self.subTest(field=key),self.assertRaisesRegex(core.Problem,'grant_mismatch'):
                lab.deliver(1)
            self.assert_empty(lab)
        lab.grant.scope = lab.scope
        with lab.db:
            lab.db.execute("UPDATE tasks SET config='{}'")
        with self.assertRaisesRegex(core.Problem,'grant_mismatch'):
            lab.deliver(1)
        self.assert_empty(lab)

    def test_expiry_and_revocation_are_rechecked_under_write_lock(self):
        for platform in ('wechat','tiktok'):
            for reason in ('grant_expired','grant_revoked','fixture_budget_exhausted'):
                lab = self.exercise(platform)
                def under_lock():
                    if lab.db.in_transaction:
                        if reason=='grant_revoked':
                            lab.grant.revoked=True
                        elif reason=='fixture_budget_exhausted':
                            lab.grant.item_budget=1
                        else:
                            return lab.grant.expires
                    return lab.grant.issued
                lab.clock=under_lock
                with self.subTest(platform=platform,reason=reason),self.assertRaisesRegex(core.Problem,reason):
                    lab.deliver(1)
                self.assert_empty(lab)

    def test_budget_gaps_duplicate_ack_and_checkpoint_conflict(self):
        lab = self.exercise('facebook')
        with self.assertRaisesRegex(core.Problem,'delivery_gap'):
            lab.deliver(2)
        with self.assertRaisesRegex(core.Problem,'invalid_delivery'):
            lab.deliver(True)
        self.assert_empty(lab)
        lab.grant.page_budget=2
        lab.deliver(1)
        audit = ledger.events(lab.db,rehearsal.TASK)
        self.assertEqual(lab.deliver(1),{'replayed':True,'added':0})
        self.assertEqual(ledger.events(lab.db,rehearsal.TASK),audit)
        with self.assertRaisesRegex(core.Problem,'fixture_budget_exhausted'):
            lab.deliver(2)
        with lab.db:
            lab.db.execute("UPDATE checkpoints SET digest='different'")
        with self.assertRaisesRegex(core.Problem,'checkpoint_conflict'):
            lab.deliver(1)
        self.assertEqual(len(lab.db.execute('SELECT * FROM checkpoints').fetchall()),1)
        self.assertEqual(core.details(lab.db,rehearsal.TASK)['total'],1)

    def test_checkpoint_rolls_back_with_storage_and_audit_failures(self):
        for platform in ('xiaohongshu','kuaishou','facebook','wechat'):
            lab = self.exercise(platform)
            real = rehearsal.intake._apply
            def fail_after_rows(*args,**kwargs):
                real(*args,**kwargs)
                self.assertTrue(lab.db.in_transaction)
                self.assertTrue(lab.db.execute("SELECT * FROM leads").fetchone())
                self.assertTrue(lab.db.execute("SELECT * FROM checkpoints").fetchone())
                raise core.Problem('simulated_write_failure')
            with patch.object(rehearsal.intake,'_apply',side_effect=fail_after_rows), \
                    self.assertRaisesRegex(core.Problem,'simulated_write_failure'):
                lab.deliver(1)
            self.assert_empty(lab)
            with patch.object(ledger,'log',side_effect=core.Problem('audit_unavailable')), \
                    self.assertRaisesRegex(core.Problem,'audit_unavailable'):
                lab.deliver(1)
            self.assert_empty(lab)
            self.assertEqual(lab.deliver(1)['added'],1)
            self.assertEqual(lab.db.execute("SELECT count(*) FROM checkpoints").fetchone()[0],1)

    def test_unreviewed_or_incomplete_inputs_stop_before_checkpoint(self):
        lab = self.exercise('facebook')
        data = example(lab.adapter)
        data['pages'][1]['body']['data'][0]['field_data'][0]['values']=['different request']
        with patch.object(adapters,'example',return_value=data),self.assertRaisesRegex(core.Problem,'fixture_changed'):
            lab.deliver(1)
        result,items = adapters._replay(lab.adapter,example(lab.adapter))
        with self.assertRaisesRegex(core.Problem,'permission_missing'):
            rehearsal.project(lab.scope,items[:1])
        for change in [dict(continuation=True),dict(skipped=1)]:
            with patch.object(adapters,'_replay',return_value=(dict(result,**change),items)), \
                    self.assertRaisesRegex(core.Problem,'incomplete_window'):
                lab.deliver(1)
        self.assert_empty(lab)

    def test_distinct_wechat_routes_and_local_hold_after_revocation(self):
        refs,sources=set(),set()
        for cap in ('wechat_customer_service','official_account_inbox','mini_program_inbox'):
            lab = self.exercise('wechat',cap)
            lab.deliver(1)
            evidence = lab.reader.invoke('item',dict(id=1))['evidence']
            ref = evidence['source_id']
            refs.add(ref)
            sources.add(evidence['platform'])
            core.review(lab.db,rehearsal.TASK,[1],'approved')
            lab.grant.revoked = True
            with self.assertRaisesRegex(core.Problem,'grant_revoked'):
                lab.deliver(2)
            self.assertEqual(lab.withdraw(ref)['approved_hidden'],1)
            lab._empty(1)
        self.assertEqual((len(refs),len(sources)),(3,3))

    def test_cli_never_opens_existing_state_and_mcp_has_no_rehearsal_write(self):
        with tempfile.TemporaryDirectory(dir=ROOT,prefix='.review.') as folder:
            root=Path(folder)
            marker=root/'private-state'
            marker.write_bytes(b'untouched')
            args=CLI+['--state',str(marker),'rehearse']
            for extra in [[],['wechat','--capability','official_account_inbox','--business','geo'],
                          ['instagram'],['tiktok','--capability','authorized_videos']]:
                child=subprocess.run(args+extra,capture_output=True,timeout=20,check=True,cwd=root,
                                     input=b'untrusted-marker',env={'HOME':folder,'TMPDIR':folder,'PATH':'/usr/bin:/bin'})
                self.assertFalse(child.stderr)
                self.assertNotIn(b'untrusted-marker',child.stdout)
                self.assertNotIn(str(ROOT).encode(),child.stdout)
                report=json.loads(child.stdout)
                self.assertEqual(report['business_runs'],14 if not extra else int(extra[0]=='wechat'))
            for extra in [['unknown'],['all','--capability','own_mentions'],['wechat','--capability','personal'],
                          ['facebook','--synthetic-json','-'],['xiaohongshu','--live']]:
                child=subprocess.run(args+extra,capture_output=True,timeout=10,cwd=root,stdin=subprocess.DEVNULL)
                self.assertEqual((child.returncode,child.stdout),(2,b''))
            self.assertEqual((list(root.iterdir()),marker.read_bytes()),([marker],b'untouched'))
        self.assertNotIn('rehearse',mcp.catalog(True,True,True))


class Contracts(unittest.TestCase):
    def setUp(self):
        for name in ("socket.socket", "socket.getaddrinfo", "socket.create_connection", "subprocess.Popen"):
            guard = patch(name, side_effect=AssertionError("no I/O"))
            guard.start()
            self.addCleanup(guard.stop)

    def denied(self, data, code, platform=None, capability=None):
        with self.assertRaisesRegex(core.Problem, "^"+code+"$"):
            report(platform or data["platform"], capability or data["capability"], data)

    def test_registry_is_offline_and_all_samples_are_executable(self):
        self.assertEqual(set(adapters.NAMES), {"xiaohongshu", "wechat", "douyin", "kuaishou", "tiktok",
                                             "facebook", "instagram", "threads", "reddit", "x", "youtube"})
        self.assertEqual(len(CONTRACTS), len(adapters.INDEX))
        for a in CONTRACTS:
            with self.subTest(a=a.capability):
                sample = example(a)
                result = report(a.platform, a.capability, sample)
                self.assertFalse(any(result[k] for k in ("network", "live", "persisted", "authorization_verified")))
                self.assertTrue(result["synthetic"])
                self.assertEqual(result["received"], result["unique"] + result["duplicates"] + result["skipped"])
                self.assertGreater(result["unique"], 0)
                self.assertEqual(result["duplicates"], 1 if a.event else 0)
                self.assertEqual(result, ports.sources(a.platform, a.capability)["contract"])
                self.assertFalse(result["continuation"])
                self.assertEqual(ports.sources()["connected"], [])
                with self.assertRaisesRegex(core.Problem, "adapter_not_connected"):
                    ports.platform_status(a.platform, a.capability)

    def test_fixture_claims_never_enable_another_scope(self):
        for a in CONTRACTS:
            for k, v, error in [
                    ("purpose", "commercial_outreach", "synthetic_only"),
                    ("region", "KR", "region_not_enabled"), ("format", "live", "synthetic_only"),
                    ("resource", "other", "resource_mismatch"), ("platform", "other", "resource_mismatch"),
                    ("capability", "any", "resource_mismatch"), ("requirements", [], "scope_mismatch"),
                    ("requirements", list(a.requirements)*2, "scope_mismatch"),
                    ("url", "https://example.invalid/", "unexpected_envelope"),
                    ("pages", [], "empty_fixture"), ("pages", [{}]*9, "page_limit")]:
                with self.subTest(adapter=a.platform, field=k):
                    sample = example(a)
                    sample[k] = v
                    self.denied(sample, error, a.platform, a.capability)
        with self.assertRaisesRegex(core.Problem, "unsupported_scope"):
            report("instagram", "search_all")
        with self.assertRaisesRegex(core.Problem, "unknown_platform"):
            report("web")

    def test_reject_metadata_and_nested_credentials(self):
        for a in CONTRACTS:
            data = example(a)
            data["pages"][0]["headers"] = {}
            self.denied(data, "unexpected_exchange", a.platform, a.capability)
            for field in ("access-token", "Cookie", "Authorization", "headers", "client_secret", "api_key",
                          "EncodingAESKey", "appSecret", "Sign", "msg_signature", "ＡＰＩ‐ＫＥＹ",
                          "encrypted_data", "SessionKey", "x.api-key", "access token"):
                data = example(a)
                body(data)["extra_field"] = [dict(nested={field: "ignored"})]
                self.denied(data, "credential_field", a.platform, a.capability)
            data = example(a)
            data["pages"][0]["body"] = []
            self.denied(data, "invalid_payload", a.platform, a.capability)
            data = example(a)
            child = body(data)
            for _ in range(25):
                child["extra_field"] = {}
                child = child["extra_field"]
            self.denied(data, "payload_too_deep", a.platform, a.capability)

    def test_http_failures_never_retry_or_follow_redirects(self):
        for a in CONTRACTS:
            if a.event:
                continue
            for status, error in [(True, "invalid_http_status"), (204, "unexpected_http_status"),
                                  (301, "redirect_blocked"), (307, "redirect_blocked"),
                                  (401, "authorization_required"), (402, "payment_required"),
                                  (403, "permission_denied"), (404, "resource_not_found"),
                                  (429, "rate_limited"), (500, "upstream_unavailable")]:
                with self.subTest(platform=a.platform, status=status):
                    data = example(a)
                    data["pages"][0] = dict(status=status, body={})
                    self.denied(data, error, a.platform, a.capability)

    def test_page_sequence_and_limits(self):
        for a in CONTRACTS:
            if a.event:
                continue
            data = example(a)
            data["pages"].append(deepcopy(data["pages"][0]))
            self.denied(data, "unexpected_page", a.platform, a.capability)
            data = example(a)
            if a.capability == "mapped_form_sheet":
                continue
            data["pages"] = data["pages"][:1]
            self.assertTrue(report(a.platform, a.capability, data)["continuation"])
            data["pages"] *= 2
            self.denied(data, "cursor_loop", a.platform, a.capability)
            with self.assertRaises(core.Problem):
                a.parse(a.resource, {})
        for name in ("x", "facebook", "instagram", "threads", "tiktok", "douyin", "kuaishou", "youtube"):
            data = fixture(name)
            listing = body(data)
            if name == "tiktok":
                listing = listing["data"]["videos"]
            elif name == "douyin":
                listing = listing["data"]["data"]["list"]
            else:
                listing = listing[{"youtube": "items", "kuaishou": "video_list"}.get(name, "data")]
            listing *= 21
            self.denied(data, "page_limit")

    def test_request_projection_for_every_paged_contract(self):
        expected = {
            "douyin": ("open.douyin.com", "/api/apps/v1/item/list_comment/", "cursor", 1),
            "kuaishou": ("open.kuaishou.com", "/openapi/photo/list", "cursor", "older"),
            "facebook": ("graph.facebook.com", "/v27.0/90001/leads", "after", "more"),
            "instagram": ("graph.instagram.com", "/v27.0/90002/comments", "after", "more"),
            "threads": ("graph.threads.com", "/v1.0/90003/replies", "after", "more"),
            "tiktok": ("open.tiktokapis.com", "/v2/video/list/", "cursor", 1767225600000),
            "youtube": ("youtube.googleapis.com", "/youtube/v3/commentThreads", "pageToken", "fixturePage"),
            "x": ("api.x.com", "/2/users/90004/mentions", "pagination_token", "012ab"),
        }
        for name, (host, path, field, cursor) in expected.items():
            a = paged(name)
            first = a.build(a.resource, None)
            page = a.parse(a.resource, body(fixture(name)))
            self.assertEqual(page.cursor, cursor)
            second = a.build(a.resource, page.cursor)
            self.assertEqual(first.route, second.route)
            self.assertEqual(second.route, "https://" + host + path)
            self.assertEqual(first.method, "POST" if name == "tiktok" else "GET")
            self.assertEqual((second.body if name == "tiktok" else second.query)[field], cursor)
            self.assertNotIn("access_token", first.query)
            self.assertNotIn("key", first.query)
            self.assertEqual(first.public()["headers"], {"Content-Type": "application/json"}
                             if name in ("douyin", "tiktok") else {})
            if name != "douyin":
                self.assertNotIn(field, first.query)
                self.assertNotIn(field, first.body)
        plan = report("douyin")["first_plan"]
        self.assertIn("item_id=%40fixture%2B%2F%3D", plan["query"])
        self.assertEqual(parse_qs(plan["query"])["cursor"], ["0"])
        self.assertEqual(report("tiktok", "authorized_videos")["first_plan"]["body"], dict(max_count=20))
        self.assertIn("textFormat=plainText", report("youtube")["first_plan"]["query"])
        self.assertIn("tweet.fields=created_at", report("x")["first_plan"]["query"])
        self.assertIn("reverse=false", report("threads")["first_plan"]["query"])

    def test_xiaohongshu_time_message_binding_and_conflicting_redelivery(self):
        data = fixture("xiaohongshu")
        self.assertEqual(parsed("xiaohongshu", data)[0].published, "2026-01-01T00:00:00+00:00")
        body(data)["ToAppId"] = "different"
        self.denied(data, "resource_mismatch")
        for key, value, error in [
                ("MsgType", "image", "unsupported_event"), ("FromOpenId", None, "invalid_identifier"),
                ("CreateTime", True, "invalid_number"), ("CreateTime", 2**62, "invalid_time"),
                ("Content", "changed", "identity_conflict")]:
            data = fixture("xiaohongshu")
            body(data)[key] = value
            self.denied(data, error)

    def test_wechat_channels_are_not_interchangeable(self):
        for capability, channel in [
                ("wechat_customer_service", "WeChat Customer Service"),
                ("official_account_inbox", "WeChat Official Account"),
                ("mini_program_inbox", "WeChat Mini Program")]:
            a = lookup("wechat", capability)
            data = example(a)
            self.assertEqual(body(data)["ChannelType"], channel)
            self.assertEqual(a.parse(channel, body(data, 1)).items[0].published, "2026-01-01T00:00:00.001000+00:00")
            for k, v, error in [
                    ("ChannelType", "SDK", "resource_mismatch"), ("Event", "Human.AgentSendMsg", "unsupported_event"),
                    ("Event", "ChatBot.RobotSendMsg", "unsupported_event"),
                    ("IsContactUser", True, "outbound_blocked"), ("CallbackCommand", "Other", "unsupported_event"),
                    ("MsgBody", [dict(MsgType="TIMImageElem")], "unsupported_event")]:
                data = example(a)
                body(data)[k] = v
                self.denied(data, error, capability=capability)

    def test_douyin_outer_and_nested_errors(self):
        for code, error in [(28001003, "authorization_required"), (28001008, "authorization_expired"),
                            (28001014, "permission_denied"), (28001019, "application_disabled"),
                            (28003017, "quota_exhausted"), (28001005, "upstream_unavailable"),
                            (999, "upstream_error")]:
            for key in ("err_no", "error_code", "sub_error_code"):
                data = fixture("douyin")
                payload = body(data)
                target = payload if key == "err_no" else payload["data"]["extra"]
                target[key] = code
                self.denied(data, error)
        for key, value, error in [("cursor", 0, "cursor_loop"), ("cursor", -1, "invalid_number"),
                                  ("has_more", 1, "invalid_pagination")]:
            data = fixture("douyin")
            body(data)["data"]["data"][key] = value
            self.denied(data, error)

    def test_catalogs_are_not_leads(self):
        data = fixture("kuaishou")
        body(data)["video_list"][0]["comment_count"] = 100000
        self.assertEqual(report("kuaishou", "authorized_videos", data)["unique"], 2)
        body(data)["result"] = True
        self.denied(data, "upstream_error")
        for code, error in [("access_token_invalid", "authorization_required"),
                            ("scope_not_authorized", "permission_denied"),
                            ("rate_limit_exceeded", "rate_limited"), ("other", "upstream_error")]:
            data = fixture("tiktok")
            body(data)["error"]["code"] = code
            self.denied(data, error)
        self.assertEqual(parsed("tiktok", fixture("tiktok"))[0].published, "2026-01-01T00:00:00+00:00")

    def test_facebook_only_whitelisted_form_question_survives(self):
        data = fixture("facebook")
        row = body(data)["data"][0]
        row["field_data"].extend([dict(name=k, values=["redacted"]) for k in ("phone_number", "email", "full_name")])
        item = parsed("facebook", data)[0]
        self.assertEqual(item.text, "GEO quote for a multilingual catalog")
        self.assertEqual(item.published, "2026-01-01T00:00:00+00:00")
        original = row["field_data"].pop(0)
        self.assertEqual(report("facebook", fixture=data)["skipped"], 1)
        row["field_data"].extend([original, original])
        self.denied(data, "ambiguous_field")
        row["form_id"] = "001"
        self.denied(data, "resource_mismatch")

    def test_context_incomplete_pages_and_error_after_valid_page(self):
        for a in CONTRACTS:
            with self.subTest(platform=a.platform, capability=a.capability):
                data = example(a)
                if a.event:
                    data["pages"][0]["context"]["subredditName"] = "elsewhere"
                    self.denied(data, "context_mismatch")
                else:
                    data["pages"][-1] = dict(status=429, body={})
                    self.denied(data, "rate_limited")
                data = example(a)
                data["pages"][-1]["body"] = {}
                with self.assertRaises(core.Problem):
                    report(a.platform, a.capability, data)
        data = example(lookup("wechat"))
        del body(data)["IsContactUser"]
        self.denied(data, "outbound_blocked")
        data = example(lookup("wechat"))
        body(data)["CustomerServiceId"] = "other"
        self.denied(data, "resource_mismatch")

    def test_shape_mutations_never_escape_protocol_errors_or_echo_payloads(self):
        def routes(value):
            if isinstance(value, dict):
                indices = value.keys()
            elif isinstance(value, list):
                indices = range(len(value))
            else:
                return
            for index in indices:
                yield (index,)
                for tail in routes(value[index]):
                    yield (index, *tail)

        count = 0
        for a in CONTRACTS:
            sample = example(a)
            for path in routes(body(sample)):
                for bad in (None, True, {}, [], -1, 0.125, "untrusted-sentinel"):
                    data = deepcopy(sample)
                    current = body(data)
                    for key in path[:-1]:
                        current = current[key]
                    current[path[-1]] = bad
                    try:
                        result = core.dumps(report(a.platform, a.capability, data))
                    except core.Problem as problem:
                        result = str(problem)
                    self.assertNotIn("untrusted-sentinel", result)
                    count += 1
        self.assertGreater(count, 800)

    def test_graph_errors_and_pagination_do_not_leak(self):
        for name in ("instagram", "facebook", "threads"):
            for code, error in [(4, "rate_limited"), (10, "permission_denied"), (190, "authorization_required"),
                                (202, "permission_denied"), (341, "rate_limited"),
                                (368, "application_disabled"), (999, "upstream_error")]:
                data = fixture(name)
                body(data)["error"] = dict(code=code, message="ignored")
                self.denied(data, error)
            data = fixture(name)
            body(data)["paging"]["next"] = "http://example.invalid/do-not-follow"
            self.assertNotIn("do-not-follow", core.dumps(report(name, fixture=data)))
            del body(data)["paging"]["cursors"]
            self.denied(data, "invalid_payload")
            data = fixture(name)
            del body(data)["paging"]["next"]
            self.denied(data, "unexpected_page")
            data = fixture(name)
            row = body(data, 1)["data"][0]
            row["id"] = body(data)["data"][0]["id"]
            self.denied(data, "identity_conflict")
        data = fixture("instagram")
        body(data)["data"][0]["timestamp"] = "2026-01-01T08:00:00+0800"
        self.assertEqual(parsed("instagram", data)[0].published, "2026-01-01T00:00:00+00:00")

    def test_threads_reply_to_self_nested_or_missing_ownership(self):
        data = fixture("threads")
        row = body(data)["data"][0]
        row["is_reply_owned_by_me"] = True
        self.assertEqual(report("threads", fixture=data)["skipped"], 1)
        del row["is_reply_owned_by_me"]
        self.denied(data, "invalid_reply")
        row["replied_to"] = dict(id="321")
        self.denied(data, "resource_mismatch")

    def test_youtube_quota_and_video_identity(self):
        data = fixture("youtube")
        data["pages"][0] = dict(status=403, body=dict(error=dict(code=403, errors=[dict(reason="quotaExceeded")])))
        self.denied(data, "quota_exhausted")
        data = fixture("youtube")
        thread = body(data)["items"][0]
        thread["replies"] = dict(comments=[dict(id="extra")])
        self.assertEqual(report("youtube", fixture=data)["unique"], 1)
        thread["snippet"]["topLevelComment"]["snippet"]["videoId"] = "other"
        self.denied(data, "resource_mismatch")

    def test_x_partial_response_metadata_and_cursor(self):
        data = fixture("x")
        body(data)["errors"] = [dict(detail="incomplete")]
        self.denied(data, "partial_or_failed_response")
        data = fixture("x")
        body(data)["meta"]["result_count"] = 2
        self.denied(data, "count_mismatch")
        data = fixture("x")
        body(data)["meta"]["next_token"] = "https://example.invalid"
        self.denied(data, "invalid_pagination")

    def test_reddit_create_only_and_post_scope(self):
        data = fixture("reddit")
        body(data)["type"] = "CommentSubmit"
        self.denied(data, "unsupported_event")
        data = fixture("reddit")
        body(data)["comment"]["postId"] = "t3_other"
        self.denied(data, "resource_mismatch")
        data = fixture("reddit")
        del body(data)["comment"]
        self.denied(data, "invalid_payload")

    def test_isolated_rows_do_not_reach_review_or_keep_text(self):
        for a in CONTRACTS:
            if a.isolated:
                with self.assertRaisesRegex(core.Problem, "isolated_contract"):
                    demo_rows(a.platform, a.capability)
                self.assertTrue(all(not row.text for row in adapters._replay(a, example(a))[1]))

    def test_no_platform_feed_fallback(self):
        for domain in ("x.com", "api.x.com", "old.reddit.com", "threads.net", "graph.threads.com",
                       "t.co", "twitter.com", "open.tiktokapis.com", "sheets.googleapis.com", "youtube.googleapis.com"):
            with self.assertRaisesRegex(core.Problem, "platform_not_feed"):
                feeds.endpoint("https://" + domain + "/feed")

    def test_mapping_range_headers_no_formulas_and_no_extra_fields(self):
        data = example(lookup("tiktok"))
        info = report("tiktok")["first_plan"]
        self.assertIn("/values/Inbound!A1:B21", info["route"])
        self.assertEqual(parse_qs(info["query"])["majorDimension"], ["ROWS"])
        for key, bad in [("range", "Other!A1:B21"), ("majorDimension", "COLUMNS")]:
            data = example(lookup("tiktok"))
            body(data)[key] = bad
            self.denied(data, "resource_mismatch")
        data = example(lookup("tiktok"))
        rows = body(data)["values"]
        rows[0].reverse()
        self.denied(data, "unexpected_form_fields")
        rows[0].reverse()
        rows[1].append("extra")
        self.denied(data, "unexpected_form_fields")
        rows[1].pop()
        rows[1][0] = "unknown"
        self.denied(data, "invalid_form_ref")
        rows[1][0] = "demo-0"
        rows[1][1] = "  =ignored"
        self.denied(data, "unsafe_cell")
        rows.extend([["demo-1", "value"]]*20)
        self.denied(data, "page_limit")
        data = example(lookup("kuaishou"))
        body(data)["detail"]["value"]["contact"] = "ignored"
        self.denied(data, "unexpected_form_fields")
        data = example(lookup("kuaishou"))
        body(data)["detail"]["value"]["submission_ref"] = "demo-1"
        self.denied(data, "identity_conflict")

    def test_synthetic_evidence_review_and_dedup_both_profiles(self):
        profiles = core.decode((ROOT/"profiles.json").read_text(encoding="utf-8"))
        db = core.database(":memory:")
        self.addCleanup(db.close)
        rows = [r for name in adapters.DEMO_NAMES for r in demo_rows(name)]
        self.assertEqual(len(rows), 16)
        for t in ("geo", "logistics"):
            core.create(db, t, core.task_config(profiles, t))
            result = core.ingest(db, t, rows, "fixture", "synthetic")
            self.assertEqual((result["added"], result["unmatched"],result["filtered"]), (16,8,{}))
            for name in adapters.DEMO_NAMES:
                records = core.search(db, t, platform=name)
                self.assertEqual(records["total"], 1)
                item = core.get(db, t, records["items"][0]["id"])
                self.assertEqual(item["basis"], "synthetic")
                self.assertEqual(item["status"], "pending")
                self.assertIn(lookup(name).capability, item["evidence"]["context"])
                self.assertEqual(item["reasons"]["points"]["topics"], 50)
                core.review(db, t, [item["id"]], "approved")
            self.assertEqual(core.ingest(db, t, rows, "fixture", "synthetic")["duplicates"], 16)
            self.assertEqual(core.search(db, t, status="approved")["total"], 8)

    def test_mcp_sources_is_read_only_and_accepts_no_file_or_response(self):
        db = core.database(":memory:")
        self.addCleanup(db.close)
        core.create(db, "sample", core.task_config(dict(geo=dict(topics=["GEO"], intent=["quote"], exclude=[])), "geo"))
        server = mcp.Server(db, "sample")
        for a in CONTRACTS:
            payload = server.call(dict(name="sources", arguments=dict(platform=a.platform, capability=a.capability)))
            self.assertFalse(payload["isError"])
            data = core.decode(payload["content"][0]["text"])
            self.assertEqual(data, ports.sources(a.platform, a.capability))
            self.assertEqual(data["contract"]["kind"], a.kind)
            self.assertFalse(data["network"])
        for key in ("path", "url", "body", "pages", "token", "license_key", "plan", "payment"):
            with self.assertRaises(mcp.Fault):
                server.call(dict(name="sources", arguments={key: "blocked"}))
        self.assertTrue(server.call(dict(name="sources", arguments=dict(platform="other")))["isError"])
        self.assertEqual(core.details(db, "sample")["total"], 0)


class ProcessBoundary(unittest.TestCase):
    def setUp(self):
        work = tempfile.TemporaryDirectory(dir=ROOT,prefix='.review.')
        self.addCleanup(work.cleanup)
        self.work = Path(work.name)
        self.state = self.work / "unused"

    def cli(self, *args, stdin=None, error=None):
        proc = subprocess.run(CLI+["--state", str(self.state), *args], input=stdin, cwd=self.work,
                              capture_output=True, text=True, timeout=10)
        self.assertEqual(proc.returncode, 2 if error else 0, proc.stderr)
        self.assertEqual(proc.stdout if error else proc.stderr, "")
        self.assertFalse(self.state.exists())
        answer = json.loads(proc.stderr if error else proc.stdout)
        if error:
            self.assertEqual(answer, {"error": error})
        return answer

    def test_offline_cli_discovery_and_closed_access(self):
        self.assertEqual(self.cli("contract"), adapters.reports())
        self.assertEqual(self.cli("sources", "wechat", "--capability", "mini_program_inbox"),
                         ports.sources("wechat", "mini_program_inbox"))
        self.cli("contract", "all", "--example", error="choose_one_platform")
        self.cli("contract", "web", error="unknown_platform")
        self.cli("sources", "--capability", "form", error="missing_platform")
        self.cli("contract", "tiktok", "--capability", "business_lead_export", error="unsupported_scope")
        self.cli("check", "tiktok", "business_lead_export", error="adapter_not_connected")
        self.cli("demo", "geo", "--channel", "tiktok", "--capability", "authorized_videos",
                 error="isolated_contract")

    def test_all_adapters_are_free_without_credentials_or_host_configuration(self):
        # Start every command with an empty home and no inherited keys or subscription.
        env = dict(PATH="/usr/bin:/bin", HOME=str(self.work), TMPDIR=str(self.work), LANG="en_US.UTF-8")
        expected = dict(license="GPL-3.0-only", project_fee=0, platform_paywall=False,
                        project_registration_required=False, offline_api_key_required=False,
                        offline_model_required=False, hosting_required=False,
                        third_party_costs="provider_dependent",
                        guides={"zh": "docs/costs.md", "en": "docs/costs.en.md", "ko": "docs/costs.ko.md"})
        with patch.dict("os.environ", env, clear=True):
            inventory = self.cli("sources", stdin="")
            self.assertEqual(inventory["access"], expected)
            self.assertEqual(set(inventory["unavailable"]), set(adapters.NAMES))
            for a in CONTRACTS:
                with self.subTest(platform=a.platform, capability=a.capability):
                    reply = self.cli("sources", a.platform, "--capability", a.capability, stdin="")
                    self.assertEqual(reply["access"], expected)
                    self.assertEqual(reply["connected"], [])
                    self.assertIs(reply["network"], False)
                    self.assertEqual(reply["contract"], report(a.platform, a.capability))
                    self.assertEqual(reply["contract"]["isolated"], a.isolated)
        self.assertEqual(list(self.work.iterdir()), [])

    def test_stdio_contract_discovery_no_import(self):
        state = self.work/"state"
        cmd = CLI + ["--state", str(state)]
        subprocess.run(cmd+["create", "sample", "logistics"], capture_output=True, timeout=10, check=True)
        meta = {mcp.PREFIX+"protocolVersion": mcp.MODERN, mcp.PREFIX+"clientCapabilities": {}}
        requests = [
            dict(method="tools/list", params=dict(_meta=meta)),
            dict(method="tools/call", params=dict(name="sources", _meta=meta, arguments=dict(platform="tiktok"))),
            dict(method="tools/call", params=dict(name="sources", _meta=meta, arguments=dict(pages=[]))),
            dict(method="tools/call", params=dict(name="task_info", _meta=meta))]
        stream = "".join(json.dumps(dict(req, jsonrpc="2.0", id=i))+"\n" for i, req in enumerate(requests))
        proc = subprocess.run(cmd+["mcp", "sample"], input=stream, text=True,
                              capture_output=True, timeout=10, check=True)
        self.assertEqual(proc.stderr, "")
        result = [json.loads(line) for line in proc.stdout.splitlines()]
        self.assertEqual([r["id"] for r in result], list(range(4)))
        self.assertEqual(len(result[0]["result"]["tools"]), 4)
        receipt = json.loads(result[1]["result"]["content"][0]["text"])
        self.assertEqual(receipt, self.cli("sources", "tiktok"))
        self.assertFalse(receipt["connected"])
        self.assertEqual(receipt["contract"]["capability"], "mapped_form_sheet")
        self.assertEqual(result[2]["error"]["code"], -32602)
        self.assertEqual(json.loads(result[3]["result"]["content"][0]["text"])["total"], 0)

    def test_replay_stdin_file_and_output_redaction(self):
        data = self.cli("contract", "facebook", "--example")
        extra = "sensitive-placeholder"
        body(data)["data"][0]["field_data"][0]["values"] = [extra]
        body(data)["paging"]["next"] = "https://example.invalid/" + extra
        raw = json.dumps(data)
        args = ("contract", "facebook", "--synthetic-json")
        result = self.cli(*args, "-", stdin=raw)
        self.assertNotIn(extra, json.dumps(result))
        self.assertEqual(result["unique"], 2)
        temp = self.work / "示例 1.json"
        temp.write_text(raw, encoding="utf-8")
        self.assertEqual(self.cli(*args, str(temp)), result)
        (self.work/"link").symlink_to(temp)
        self.cli(*args, "link", error="expected_regular_file")
        self.cli(*args, "-", stdin='{"a":1,"a":2}', error="invalid_json")
        self.cli(*args, "-", stdin=" "*(2**20+1), error="size_limit")
        self.cli(*args, "-", stdin="null", error="unexpected_envelope")
        self.cli(*args, "-", stdin="{}", error="unexpected_envelope")
        body(data)["error"] = dict(code=190, message=extra)
        self.cli(*args, "-", stdin=json.dumps(data), error="authorization_required")


if __name__ == "__main__":
    unittest.main(verbosity=2)
