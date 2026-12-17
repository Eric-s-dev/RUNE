"""Optional local verification using the macOS browser engine, never a profile."""
from contextlib import contextmanager
import json
from pathlib import Path
import select
import subprocess
import sys
import tempfile
import time

import browser_client as client
from core import decode, digest, require
from browser_demo import HTML_SHA256, fixture_html
from handoff import FIXTURE_URL

ROOT = Path(__file__).resolve().parents[1]


class _Fixture:
    def __init__(self, child, policy):
        self.process = child
        self.scope = digest(policy)
        self.done = False

    def _exchange(self, command):
        self.process.stdin.write((command+'\n').encode('ascii'))
        self.process.stdin.flush()
        raw = bytearray()
        end = time.monotonic() + 6
        while not raw.endswith(b'\n'):
            if len(raw) > 16384 or not select.select([self.process.stdout], [], [],
                                                    max(0, end - time.monotonic()))[0]:
                raise client.Halt('host_error')
            part = self.process.stdout.read(4096)
            if not part:
                raise client.Halt('host_error')
            raw.extend(part)
        return decode(raw.decode())

    def permitted(self, policy_hash):
        return policy_hash == self.scope and self.process.poll() is None

    def observe(self):
        if self._exchange('inspect') != {'safe': True}:
            raise client.Halt('scope_changed')
        # This is the synthetic provenance label. The engine checks about:blank.
        return client.View(FIXTURE_URL, HTML_SHA256, 'public_no_login')

    def read_visible(self, document, section, max_chars):
        if self.done or document != HTML_SHA256 or section not in ('search', 'freight', 'other'):
            raise client.Halt('missing')
        self.done = True
        value = self._exchange(section).get('text')
        if not value or len(value) > max_chars:
            raise client.Halt('missing')
        return value


@contextmanager
def page(policy):
    require(sys.platform == 'darwin' and Path('/usr/bin/osascript').is_file(), 'webkit_unavailable')
    require(policy['basis'] == 'fixture' and policy['url'] == FIXTURE_URL, 'fixture_only')
    html = fixture_html()
    with tempfile.TemporaryDirectory(dir=ROOT, prefix='.review.') as space:
        env = dict(HOME=space, TMPDIR=space, PATH='/usr/bin:/bin', LANG='en_US.UTF-8')
        script = (ROOT/'app/fixture.js').read_text(encoding='utf-8')
        marker = 'const sample = null;'
        require(script.count(marker) == 1, 'fixture_changed')
        script = script.replace(marker, 'const sample = ' + json.dumps(html) + ';')
        cmd = ['/usr/bin/osascript', '-l', 'JavaScript', '-e', script]
        with subprocess.Popen(cmd, cwd=space, env=env, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                              stderr=subprocess.DEVNULL, bufsize=0) as child:
            try:
                yield _Fixture(child, policy)
            finally:
                try:
                    child.stdin.write(b'close\n')
                except BrokenPipeError:
                    pass
                child.stdin.close()
                try:
                    child.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    child.kill()
                    child.wait()
