"""End-to-end rehearsal on seven pinned inbound fixtures. No user files, credentials or transports."""
from contextlib import closing
from dataclasses import dataclass
import hashlib
from pathlib import Path

import adapters
from adapters import readiness
from adapters.samples import SECONDS
import core
from core import require
import exports
import intake
import ledger
import lifecycle
import mcp
import support


# A source-level decision for each *synthetic* item. No inference from text,
# account ownership, form submission, fixture flags or a positive score.
# Anchor the complete envelopes too, so a new payload requires a new review.
PINNED = {
    ('kuaishou', 'miniapp_submit'):
        ('6ddfcccd8da3b72828051f2e99f0c45c1bed7dddcdb44ef7f11d7b438d3d4fe9', ('demo-0','demo-1')),
    ('tiktok', 'mapped_form_sheet'):
        ('3e3eba10ad68786d143019eb79a9b6acd3efbfb1d87cacfb0edd1b9a2daf7aaf', ('demo-0','demo-1')),
    ('facebook', 'form_leads'):
        ('96f083e78f1a2834a41801ab7346efe22a81b9fc529420aa9f775db1707a5baa', ('601','602')),
    ('xiaohongshu', 'inbound_consultation'):
        ('5ab51340e5f89c69201b71d4d178b46f79583d2148ccef5aaeb6428fb7f991db', ('m0','m1')),
    ('wechat', 'wechat_customer_service'):
        ('0b5d746652c031de710a6ec1dbb652ebf1419301b18054f185547b321a623482', ('k0','k1')),
    ('wechat', 'official_account_inbox'):
        ('b759f584e5198963782211068b54cc6346bebe5714cbb94f408e44131a0b269d', ('k0','k1')),
    ('wechat', 'mini_program_inbox'):
        ('80e58bb30a6a2486883112ee72405a1ad71fb126f2e0ff2ffa2aab50532639ab', ('k0','k1')),
}
PROFILES = '1820f054888bb5da2cda959216b3b34d106a77582f187192f03bccab75bafe60'
TASK = 'rehearsal'
BASIS = 'synthetic-only'
SCHEMA = 'rune.rehearsal.v1'


def profile(business):
    require(business in ('geo','logistics'), 'unknown_profile')
    path = Path(__file__).resolve().parents[1]/'profiles.json'
    require(path.is_file() and path.resolve()==path and path.stat().st_size<=65536, 'fixture_changed')
    data = path.read_bytes().replace(b'\r\n', b'\n')
    require(hashlib.sha256(data).hexdigest()==PROFILES, 'fixture_changed')
    return core.task_config(core.decode(data.decode('utf-8')),business,discard_unmatched=True)


@dataclass(frozen=True)
class Scope:
    """Synthetic grant bound to the business, application, owner, resource and exact projection."""
    route: tuple
    resource: str
    business: str
    fields: tuple
    records: tuple
    permissions: tuple
    app: str = 'fixture-app'
    owner: str = 'fixture-owner'
    region: str = 'ZZ'
    purpose: str = 'offline_rehearsal'


def scope_for(a, business):
    route = (a.platform, a.capability)
    require(route in PINNED and not a.isolated, 'contract_only')
    kind = readiness.preparation(a)['offline_path']
    require(kind in ('form','support'), 'contract_only')
    require(business in ('geo','logistics'), 'unknown_profile')
    fields = ('submission_ref','permission','service_request','published') if kind == 'form' else (
              'ticket_ref','permission','revision','turn','role','message','published')
    return Scope(route, a.resource, business, fields, PINNED[route][1], a.requirements)


@dataclass
class Grant:
    """A deterministic test clock and local batch budget. No provider entitlement."""
    scope: Scope
    issued: int = SECONDS
    expires: int = SECONDS+60
    revoked: bool = False
    page_budget: int = 24
    item_budget: int = 16

    def check(self, expected, now, pages, items):
        require(self.revoked is False, 'grant_revoked')
        require(self.scope == expected, 'grant_mismatch')
        require(all(type(v) is int for v in (now,self.issued,self.expires))
                and self.issued <= now < self.expires <= self.issued+60, 'grant_expired')
        require(type(self.page_budget) is int and type(self.item_budget) is int
                and 0 < pages <= self.page_budget <= 24 and 0 < items <= self.item_budget <= 16,
                'fixture_budget_exhausted')


def _ref(scope, key):
    # Stable per channel and resource, independent of credentials and revisions.
    h = core.digest([scope.route,scope.app,scope.owner,scope.resource,key])
    return 'r'+'x'.join(h[i:i+8] for i in range(0,32,8))


def project(scope, items):
    require(tuple(item.key for item in items)==scope.records, 'permission_missing')
    rows = []
    for item in items:
        ref = _ref(scope,item.key)
        if 'ticket_ref' in scope.fields:
            row = dict(ticket_ref=ref, permission='allowed', revision='1', turn='1', role='customer',
                       message=item.text, published=item.published)
        else:
            row = dict(submission_ref=ref, permission='allowed', service_request=item.text,
                       published=item.published)
        require(tuple(row)==scope.fields, 'field_mismatch')
        rows.append(row)
    return rows


class Exercise:
    """An isolated store and checkpoint per fixture, with no state-directory argument."""
    def __init__(self, adapter, business):
        self.adapter = adapter
        self.business = business
        self.scope = scope_for(adapter,business)
        self.grant = Grant(self.scope)
        self.clock = lambda: SECONDS+1
        self.source = 'demo-' + adapter.platform + '-' + core.digest(self.scope.route)[:8]
        self.batch = support.Batch if adapter.kind == 'inquiry' else intake.Batch
        cfg = profile(business)
        self.rules = core.digest(cfg)
        self.db = core.database(':memory:')
        try:
            ledger.bind(self.db,'demo-operator','cli')
            core.create(self.db,TASK,cfg)
            self.db.execute("""CREATE TABLE checkpoints(
                delivery INTEGER PRIMARY KEY, digest TEXT NOT NULL,
                pages INTEGER NOT NULL, items INTEGER NOT NULL)""")
            self.reader = mcp.Server(self.db,TASK,allow_export=True)
        except Exception:
            self.db.close()
            raise

    def close(self):
        self.db.close()

    def _guard(self, delivery, identifier, pages, count):
        require(type(delivery) is int and delivery > 0, 'invalid_delivery')
        current = scope_for(self.adapter,self.business)
        require(current == self.scope and core.digest(core.config(self.db,TASK)) == self.rules,
                'grant_mismatch')
        now = self.clock()
        self.grant.check(current,now,pages,count)
        last, used, rows = self.db.execute("""SELECT coalesce(max(delivery),0),
            coalesce(sum(pages),0), coalesce(sum(items),0) FROM checkpoints""").fetchone()
        if delivery <= last:
            prior = self.db.execute('SELECT digest FROM checkpoints WHERE delivery=?',(delivery,)).fetchone()
            require(prior and prior[0] == identifier,'checkpoint_conflict')
            return False
        require(delivery == last+1, 'delivery_gap')
        self.grant.check(current,now,used+pages,rows+count)
        return True

    def deliver(self, delivery):
        """One synthetic window. All pages validate before the database transaction."""
        spec = self.adapter
        self.grant.check(scope_for(spec,self.business),self.clock(),1,1)
        fixture = adapters.example(spec)
        pinned = PINNED[self.scope.route][0]
        require(core.digest(fixture) == pinned, 'fixture_changed')
        summary, items = adapters._replay(spec,fixture)
        require(not summary['continuation'] and not summary['skipped'], 'incomplete_window')
        pages, count = summary['pages'], summary['received']
        identifier = core.digest([self.scope.route,self.business,delivery,pinned])
        if not self._guard(delivery,identifier,pages,count):
            return dict(replayed=True,added=0)
        batch = self.batch(core.dumps(project(self.scope,items)), 'json')
        plan = batch.run(self.db,TASK,self.source,BASIS)

        def before_write():
            # This callback runs after BEGIN IMMEDIATE and the plan comparison.
            # An insertion failure *after* this point must roll back the checkpoint too.
            require(self.db.in_transaction, 'transaction_required')
            require(self._guard(delivery,identifier,pages,count), 'checkpoint_conflict')
            self.db.execute('INSERT INTO checkpoints VALUES(?,?,?,?)',(delivery,identifier,pages,count))
            ledger.log(self.db,TASK,'fixture_window',amount=count,receipt=identifier)

        return batch.run(self.db,TASK,self.source,BASIS,expected=plan['plan_id'],before_write=before_write)

    def withdraw(self, ref):
        # The local hold can still be applied when upstream reads are blocked.
        key = 'ticket_ref' if self.batch is support.Batch else 'submission_ref'
        batch = self.batch(core.dumps([{key:ref,'permission':'withdrawn'}]), 'json')
        preview = batch.run(self.db,TASK,self.source,BASIS)
        require(preview['new_holds']==1 and preview['approved_to_hide']==1, 'withdrawal_mismatch')
        return batch.run(self.db,TASK,self.source,BASIS,expected=preview['plan_id'],confirm_holds=True)

    def _empty(self, ident):
        visible = self.reader.invoke('list_items',{})['total']
        require(visible == 0
                and self.reader.invoke('export_approved',{})['total'] == 0
                and exports.approved(self.db,TASK,{})['total'] == 0,'withdrawal_mismatch')
        try:
            self.reader.invoke('item',dict(id=ident))
        except core.Problem as exc:
            require(str(exc)=='not_found', 'withdrawal_mismatch')
        else:
            raise core.Problem('withdrawal_mismatch')
        return visible

    def run(self):
        first = self.deliver(1)
        retry = self.deliver(1)
        repeated = self.deliver(2)
        require(first['added']==1 and retry.get('replayed') and repeated['duplicates']==1,
                'replay_mismatch')
        visible = self.reader.invoke('list_items',{})
        require(visible['total']==1 and not exports.approved(self.db,TASK,{})['total'], 'review_mismatch')
        item = self.reader.invoke('item',dict(id=visible['items'][0]['id']))
        ident = item['id']
        require(item['status']=='pending' and sum(item['reasons']['points'].values())==item['score']
                and not core.PROFILE_FIELDS.intersection(item['evidence']), 'review_mismatch')
        core.review(self.db,TASK,[ident],'approved')
        exported = exports.approved(self.db,TASK,{})
        require(exported['total']==1 and exported==self.reader.invoke('export_approved',{}),
                'export_mismatch')
        self.withdraw(item['evidence']['source_id'])
        remaining = self._empty(ident)
        plan = lifecycle.purge(self.db,TASK,'withdrawn')
        require(plan['would_erase']==1, 'purge_mismatch')
        erased = lifecycle.purge(self.db,TASK,'withdrawn',expected=plan['plan_id'],confirm=True)
        require(erased['erased']==1 and not self.db.execute('SELECT 1 FROM leads').fetchone(),
                'purge_mismatch')
        late = self.deliver(3)
        require(late['added']==0 and late['filtered'].get('withheld')==1, 'replay_mismatch')
        self._empty(ident)
        self.grant.revoked = True
        try:
            self.deliver(4)
        except core.Problem as exc:
            require(str(exc)=='grant_revoked', 'revoke_mismatch')
        else:
            raise core.Problem('revoke_mismatch')
        audits = ledger.events(self.db,TASK)
        windows = self.db.execute('SELECT count(*) FROM checkpoints').fetchone()[0]
        require(sum(row['action']=='fixture_window' for row in audits)==windows==3
                and all(row['operator']=='demo-operator' for row in audits), 'audit_mismatch')
        return dict(business=self.business, added=first['added'], score=item['score'],
                    points=item['reasons']['points'], duplicate_delivery_skipped=retry['replayed'],
                    duplicate_record_skipped=repeated['duplicates']==1, approved_before_hold=exported['total'],
                    visible_after_hold=remaining, erased_in_memory=erased['erased'],
                    replay_after_erasure_blocked=late['filtered']['withheld']==1, revoked_grant_blocked=True,
                    committed_windows=windows, audit_events=len(audits), external_host_verified=False)


def rehearse(platform='all', capability=None, business='both'):
    require(platform!='all' or capability is None, 'choose_one_platform')
    require(business in ('geo','logistics','both'), 'unknown_profile')
    businesses = ('geo','logistics') if business=='both' else (business,)
    specs = adapters.CONTRACTS if platform=='all' else (adapters.lookup(platform,capability),)
    routes = []
    for spec in specs:
        report = adapters.report(spec.platform,spec.capability)
        path = report['preparation']['offline_path']
        runs = []
        if path!='contract_only':
            for chosen in businesses:
                with closing(Exercise(spec,chosen)) as exercise:
                    runs.append(exercise.run())
        routes.append(dict(platform=spec.platform,capability=spec.capability,path=path,
                           received=report['received'],unique=report['unique'],runs=runs))
    return dict(schema=SCHEMA, synthetic=True, network=False, connected=[], persisted=False,
                authorization_verified=False, outreach=False, external_hosts_tested=False,
                contracts=len(routes), business_runs=sum(len(r['runs']) for r in routes), routes=routes)
