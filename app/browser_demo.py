"""Rehearse the handoff against a fixed, non-executable HTML fixture only."""
from contextlib import closing
import hashlib
from pathlib import Path
import re

import core
from handoff import FIXTURE_URL, operate, start

ROOT = Path(__file__).resolve().parents[1]
HTML_SHA256 = 'e3dc3cb194e83728e896afaa20a9a2b69ec7c57e749f1214e47f94fe5721bc25'


def fixture_html():
    source = ROOT/'examples/browser-page.html'
    core.require(source.is_file() and not source.is_symlink() and source.stat().st_size < 4096, 'fixture_changed')
    html = source.read_bytes()
    core.require(hashlib.sha256(html).hexdigest() == HTML_SHA256, 'fixture_changed')
    return html.decode('utf-8')


def sample(name):
    return core.decode((ROOT / name).read_text(encoding='utf-8'))


def fixture(db, task, run):
    status = operate(db, task, run, 'status')
    core.require(status['basis'] == 'fixture', 'fixture_only')
    slot = operate(db, task, run, 'next')
    if slot['action'] != 'check_open_page':
        return slot
    fields = {k: slot[k] for k in ('ticket', 'section', 'url')}
    if slot['url'] != FIXTURE_URL:
        return operate(db, task, run, 'submit', dict(ticket=slot['ticket'], outcome='redirect'))
    check = operate(db, task, run, 'check', dict(fields, access='public_no_login'))
    if check.get('action') != 'read_visible_text_once':
        return check
    # This lookup is intentionally limited to a known bundled sample. It is
    # neither a visibility test nor a general HTML parser for user input.
    try:
        page = fixture_html()
    except (core.Problem, OSError):
        operate(db, task, run, 'stop')
        raise
    lines = re.findall(r'<p id="' + re.escape(slot['section']) + r'">([^<]+)</p>', page)
    if len(lines) != 1:
        return operate(db, task, run, 'submit', dict(ticket=slot['ticket'], outcome='missing'))
    return operate(db, task, run, 'submit',
                   dict(fields, outcome='visible', review='permitted_nonpersonal', text=lines[0]))


def demo(business, webkit=False, show_desk=False):
    policy = sample('examples/browser-policy.json')
    if business == 'logistics':
        policy['sections'] = ['freight']
    if show_desk:
        # Leave a second permitted section unrequested for the operator stop exercise.
        policy['sections'].append('other')
    task = policy['task']
    with closing(core.database(':memory:')) as db:
        core.create(db, task, core.task_config(sample('profiles.json'), business))
        run = start(db, task, policy, True)['run']
        if webkit:
            import browser_client
            import local_webkit

            def call(name, arguments):
                return operate(db, task, run, name[8:], arguments)

            with local_webkit.page(policy) as page:
                receipt = browser_client.step(policy, call, page)
            core.require(receipt.get('state') == ('ready' if show_desk else 'complete'),
                         'webkit_sample_failed')
        else:
            receipt = fixture(db, task, run)
        if show_desk:
            import desk
            demo_info = dict(receipt['result'], engine='local_webkit' if webkit else 'text_fixture')
            return desk.serve(db, task, 'synthetic', True, demo_info, allow_stop=True)
        return dict(source='bundled_html', engine='local_webkit' if webkit else 'text_fixture',
                    live_browser=False, network=False, business=business,
                    receipt=receipt, audit=operate(db, task, run, 'audit'), page=core.search(db, task))
