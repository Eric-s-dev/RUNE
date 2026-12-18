"""Single-page, fail-closed browser handoff. No browser driver or network calls.

The host must independently check permission and attest to page state. This
module can stop issuing work and reject receipts. It cannot police another app.
"""
from datetime import datetime, timezone
import hmac
import re
import secrets
import ledger
import sqlite3
import time

from core import (SessionTask, Problem, clean, config, decode, digest, dumps, ingest_transaction,
                  instant, require, tag)
import selection
from site_policy import BLOCKED, excluded


ACTIVE = ('ready', 'reserved', 'reading')
ACCESS = 'public_no_login'
VISIBLE = 'visible'
REVIEW = 'permitted_nonpersonal'
STOPS = ('login_required', 'access_denied', 'challenge', 'rate_limited', 'redirect',
         'scope_changed', 'missing', 'sensitive', 'revoked', 'cancelled', 'host_error')
DAY = 86_400_000
WINDOW = 60_000
MAX_CHARS = 2000
MAX_DAILY = 20
FIXTURE_URL = 'https://fixture.example.invalid/brief'


def now_ms():
    return time.time_ns() // 1_000_000


def iso(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat(timespec='milliseconds')


def scope(policy, task, now):
    fields = {'task', 'basis', 'permission_ref', 'purpose', 'url', 'sections',
              'ttl_seconds', 'min_interval_seconds'}
    require(isinstance(policy, dict) and fields <= set(policy) <= fields | {'valid_until', 'region', 'language'}
            and policy['task'] == task and policy['purpose'] == 'nonpersonal_review'
            and policy['basis'] in ('fixture', 'owner', 'written'), 'invalid_policy')
    tag(policy['permission_ref'])
    if 'region' in policy:
        region = selection.excerpt(policy['region'], 32)
        require(re.fullmatch(r'[\w .-]{1,32}', region) and region == region.strip(), 'invalid_policy')
    if 'language' in policy:
        require(re.fullmatch('[a-z]{2,3}(?:-[A-Za-z0-9]{2,8}){0,2}', clean(policy['language'], 16)),
                'invalid_policy')
    u = selection.url(policy['url'])
    require(re.fullmatch(r'/[a-zA-Z0-9_./~-]{0,200}', u.path), 'unsafe_url')
    seconds, interval = policy['ttl_seconds'], policy['min_interval_seconds']
    require(type(seconds) is int and 60 <= seconds <= 3600 and type(interval) is int
            and 60 <= interval <= 3600, 'invalid_window')
    parts = policy['sections']
    require(isinstance(parts, list) and 1 <= len(parts) <= 10
            and len({tag(v) for v in parts}) == len(parts), 'invalid_sections')
    require((len(parts) - 1) * interval < seconds, 'invalid_window')
    if policy['basis'] == 'fixture':
        require(policy['url'] == FIXTURE_URL and 'valid_until' not in policy, 'fixture_only')
    else:
        require(not excluded(u.hostname),
                'excluded_host')
        require('valid_until' in policy, 'permission_expiry_required')
        until = datetime.fromisoformat(instant(policy['valid_until'])).timestamp() * 1000
        require(until >= now + seconds * 1000, 'permission_expires')
    return u.hostname, now + seconds * 1000


def _log(db, r, now, event, **info):
    db.execute('INSERT INTO browser_events(run,at_ms,event,slot,summary) VALUES(?,?,?,?,?)',
               (r['run'], now, event, r['position'] + 1, dumps(info)))
    ledger.log(db,r['task'],'browser_'+event,receipt=digest(r['run']))


def _end(db, r, now, reason):
    state = 'complete' if reason == 'complete' else 'stopped'
    db.execute('UPDATE browser_runs SET state=?,reason=?,ticket_hash=NULL,deadline=NULL WHERE run=?',
               (state, reason, r['run']))
    _log(db, r, now, state, reason=reason)
    r.update(state=state, reason=reason, deadline=None, ticket_hash=None)
    # A risk signal also suspends future reservations for this host across tasks.
    if reason in ('challenge', 'rate_limited', 'login_required', 'access_denied',
                  'redirect', 'revoked', 'scope_changed', 'sensitive'):
        db.execute('UPDATE browser_rate SET next_ms=max(next_ms,?) WHERE host=?', (now + DAY, r['host']))


def _lookup(db, task, run):
    require(isinstance(run, str) and re.fullmatch('[0-9a-f]{24}', run), 'invalid_run')
    item = db.execute('SELECT * FROM browser_runs WHERE task=? AND run=?', (tag(task), run)).fetchone()
    require(item, 'unknown_run')
    return dict(item)


def _expire(db, r, now):
    if r['state'] not in ACTIVE:
        return
    last = db.execute('SELECT max(at_ms) FROM browser_events WHERE run=?', (r['run'],)).fetchone()[0]
    if now < last:
        _end(db, r, now, 'clock_rollback')
    elif now >= r['expires']:
        _end(db, r, now, 'expired')
    elif r['deadline'] is not None and now >= r['deadline']:
        _end(db, r, now, 'ticket_expired')


def _status(r):
    p = decode(r['policy'])
    return dict(run=r['run'], task=r['task'], state=r['state'], reason=r['reason'],
                basis=p['basis'], permission_ref=p['permission_ref'], policy_hash=digest(p),
                expires=iso(r['expires']), ticket_expires=iso(r['deadline']) if r['deadline'] else None,
                processed=r['position'], total=len(p['sections']), network=False)


def start(db, task, policy, confirmed):
    """Operator control only. This function is never exposed as an MCP tool."""
    require(confirmed is True, 'permission_required')
    with db:
        db.execute('BEGIN IMMEDIATE')
        task = SessionTask(db, task)
        now = now_ms()
        host, expires = scope(policy, task, now)
        active = db.execute("""SELECT * FROM browser_runs WHERE host=?
            AND state IN ('ready','reserved','reading')""", (host,)).fetchone()
        if active:
            current = dict(active)
            _expire(db, current, now)
            require(current['state'] not in ACTIVE, 'host_busy')
        run = secrets.token_hex(12)
        db.execute("""INSERT INTO browser_runs(run,task,host,policy,started,expires,state)
                   VALUES(?,?,?,?,?,?,'ready')""", (run, task, host, dumps(policy), now, expires))
        r = _lookup(db, task, run)
        _log(db, r, now, 'granted', permission_ref=policy['permission_ref'], basis=policy['basis'],
             scope=digest(policy), url_hash=digest(policy['url']), task_identity=task.identity)
        return _status(r)


def _reserve(db, r, p, now):
    if r['state'] != 'ready':
        return dict(_status(r), action='hold')
    previous = db.execute('SELECT next_ms,last_ms FROM browser_rate WHERE host=?', (r['host'],)).fetchone()
    if previous:
        if now < previous[1]:
            _end(db, r, now, 'clock_rollback')
            return dict(_status(r), action='halt')
        release = max(previous[0], previous[1] + p['min_interval_seconds'] * 1000)
        if now < release:
            wait = (release - now + 999) // 1000
            # Bound audit growth even if a client ignores wait and calls repeatedly.
            if not db.execute("SELECT 1 FROM browser_events WHERE run=? AND slot=? AND event='deferred'",
                              (r['run'], r['position'] + 1)).fetchone():
                _log(db, r, now, 'deferred', retry_after_seconds=wait)
            return dict(_status(r), action='wait', retry_after_seconds=wait)
    count = db.execute("""SELECT count(*) FROM browser_events AS e JOIN browser_runs AS b
        ON b.run=e.run WHERE b.host=? AND e.event='reserved' AND e.at_ms>?""",
                       (r['host'], now - DAY)).fetchone()[0]
    if count >= MAX_DAILY:
        _end(db, r, now, 'daily_limit')
        return dict(_status(r), action='halt')
    db.execute('INSERT OR REPLACE INTO browser_rate(host,next_ms,last_ms) VALUES(?,?,?)',
               (r['host'], now + p['min_interval_seconds'] * 1000, now))
    ticket = secrets.token_urlsafe(32)
    r.update(state='reserved', deadline=min(r['expires'], now + WINDOW))
    db.execute("UPDATE browser_runs SET state='reserved',ticket_hash=?,deadline=? WHERE run=?",
               (digest(ticket), r['deadline'], r['run']))
    _log(db, r, now, 'reserved')
    # A reservation permits checking the existing page, never opening it.
    return dict(_status(r), action='check_open_page', navigate=False, url=p['url'],
                section=p['sections'][r['position']], ticket=ticket, max_chars=MAX_CHARS)


def _ticket(r, args):
    value = args.get('ticket')
    require(isinstance(value, str) and re.fullmatch('[A-Za-z0-9_-]{43}', value) and r['ticket_hash']
            and hmac.compare_digest(digest(value), r['ticket_hash']), 'invalid_ticket')


def _match(p, r, args):
    require(args.get('url') == p['url'] and args.get('section') == p['sections'][r['position']],
            'scope_changed')


def _receipt(db, r, p, now, action, args):
    require(isinstance(args, dict), 'bad_receipt')
    _ticket(r, args)
    if action == 'submit' and args.get('outcome') in STOPS:
        # A stop signal takes priority. Never record caller-provided details.
        _end(db, r, now, args['outcome'])
        return _status(r)
    _match(p, r, args)
    if action == 'check':
        require(r['state'] == 'reserved' and set(args) == {'ticket', 'url', 'section', 'access'}
                and args['access'] == ACCESS, 'check_failed')
        db.execute("UPDATE browser_runs SET state='reading' WHERE run=?", (r['run'],))
        r['state'] = 'reading'
        db.execute('UPDATE browser_rate SET next_ms=max(next_ms,?),last_ms=? WHERE host=?',
                   (now + p['min_interval_seconds'] * 1000, now, r['host']))
        _log(db, r, now, 'checked')
        return dict(_status(r), action='read_visible_text_once', navigate=False, max_chars=MAX_CHARS)
    require(r['state'] == 'reading' and set(args) == {'ticket', 'url', 'section', 'outcome', 'text', 'review'}
            and args['outcome'] == VISIBLE and args['review'] == REVIEW, 'bad_receipt')
    text = selection.excerpt(args['text'], MAX_CHARS)
    barrier = selection.barrier(text)
    if barrier:
        _end(db, r, now, barrier)
        return dict(_status(r), action='halt', error=barrier)
    db.execute('UPDATE browser_rate SET next_ms=max(next_ms,?),last_ms=? WHERE host=?',
               (now + p['min_interval_seconds'] * 1000, now, r['host']))
    row = dict(platform='site', url=p['url'], text=text,
               source_id=digest([p['url'], args['section']]))
    row.update({k: p[k] for k in ('language', 'region') if k in p})
    result = ingest_transaction(db, r['task'], [row], 'authorized-browser',
                                p['basis'] + '/' + p['permission_ref'] + '/' + r['run'])
    _log(db, r, now, 'received', input_hash=digest(row), added=result['added'],
         duplicates=result['duplicates'], filtered=result['filtered'])
    db.execute("""UPDATE browser_runs SET state='ready',ticket_hash=NULL,deadline=NULL,
                  position=position+1 WHERE run=?""", (r['run'],))
    if r['position'] + 1 == len(p['sections']):
        _end(db, r, now, 'complete')
    r.update(position=r['position'] + 1, ticket_hash=None, deadline=None)
    if r['state'] == 'reading':
        r['state'] = 'ready'
    return dict(_status(r), result=result)


def operate(db, task, run, action, args=None):
    """One serialized state transition. A rejected receipt invalidates the run."""
    require(action in ('next', 'check', 'submit', 'stop', 'status', 'audit'), 'unknown_action')
    with db:
        db.execute('BEGIN IMMEDIATE')
        now = now_ms()
        task = SessionTask(db, task)
        r = _lookup(db, task, run)
        grant = db.execute("SELECT summary FROM browser_events WHERE run=? AND event='granted' LIMIT 1",
                           (run,)).fetchone()
        require(grant and decode(grant[0]).get('task_identity',task.identity)==task.identity,
                'task_changed_reconnect')
        p = decode(r['policy'])
        _expire(db, r, now)
        if action == 'audit':
            events = db.execute("""SELECT at_ms,event,slot,summary FROM browser_events
                         WHERE run=? ORDER BY id""", (run,))
            return dict(_status(r), events=[dict(at=iso(t), event=e, slot=n, summary=decode(s))
                                            for t, e, n, s in events])
        if action == 'stop' and r['state'] in ACTIVE:
            _end(db, r, now, 'operator_stop')
        if action in ('stop', 'status'):
            return _status(r)
        if r['state'] not in ACTIVE:
            return dict(_status(r), action='halt', error='run_closed')
        if action == 'next':
            return _reserve(db, r, p, now)
        db.execute('SAVEPOINT receipt')
        try:
            result = _receipt(db, r, p, now, action, args)
            db.execute('RELEASE receipt')
            return result
        except Problem as err:
            db.execute('ROLLBACK TO receipt')
            db.execute('RELEASE receipt')
            reason = str(err)
            if reason == 'sensitive_or_markup':
                reason = 'sensitive'
            if reason not in ('check_failed', 'bad_receipt', 'invalid_ticket', 'scope_changed', 'sensitive'):
                reason = 'bad_receipt'
            _end(db, r, now, reason)
            return dict(_status(r), action='halt', error=reason)


def has_history(db, task):
    return bool(db.execute("""SELECT 1 FROM browser_runs WHERE task=?
                      UNION ALL SELECT 1 FROM selections WHERE task=? LIMIT 1""", (task, task)).fetchone())


def panel(db, task):
    """Read only. Present deadline information without changing state on HTTP GET."""
    config(db, task)
    now, entries = now_ms(), []
    rows = db.execute("""SELECT * FROM browser_runs WHERE task=?
        ORDER BY state IN ('ready','reserved','reading') DESC,rowid DESC LIMIT 20""", (task,))
    for row in rows:
        status = _status(row)
        if row['state'] in ACTIVE and (now >= row['expires'] or row['deadline'] and now >= row['deadline']):
            status.update(state='elapsed')
        events = db.execute("""SELECT event,at_ms,slot FROM browser_events
            WHERE run=? ORDER BY id DESC LIMIT 8""", (row['run'],))
        entries.append(dict(status, events=[dict(event=name, at=iso(at), slot=slot)
                                            for name, at, slot in events]))
    return entries


def recent(db, task):
    config(db, task)
    with db:
        db.execute('BEGIN IMMEDIATE')
        now, results = now_ms(), []
        for row in db.execute('SELECT * FROM browser_runs WHERE task=? ORDER BY rowid DESC LIMIT 100', (task,)):
            r = dict(row)
            _expire(db, r, now)
            results.append(_status(r))
        return results


def freeze_copy(saved):
    """Never clone active permissions when backing up locally."""
    if not saved.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='browser_runs'").fetchone():
        return
    saved.row_factory = sqlite3.Row
    try:
        with saved:
            live = saved.execute("SELECT * FROM browser_runs WHERE state IN ('ready','reserved','reading')")
            for r in live.fetchall():
                _end(saved, dict(r), now_ms(), 'snapshot')
    finally:
        saved.row_factory = None
