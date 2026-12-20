"""CI diagnostics for synthetic tests only. Never run commands from the report."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
import verify


def checkout():
    with tempfile.TemporaryDirectory() as tmp:
        subprocess.run(['git','-c','core.autocrlf=true','checkout-index','--all',
                        '--prefix='+Path(tmp).as_posix()+'/'],cwd=ROOT,check=True)
        entries = subprocess.check_output(['git','ls-files','--stage','-z'],cwd=ROOT)
        count = 0
        for entry in entries.split(b'\0')[:-1]:
            meta,name = entry.split(b'\t',1)
            expected = meta.split()[1].decode('ascii')
            path = Path(tmp)/name.decode('utf-8')
            data = path.read_bytes()
            if path.suffix == '.cmd':
                data = data.replace(b'\r\n',b'\n')
                if data.replace(b'\n',b'\r\n') != path.read_bytes():
                    raise ValueError('Expected CRLF in '+path.name)
            blob = b'blob %d\0'%len(data)+data
            if hashlib.sha1(blob).hexdigest() != expected:
                raise ValueError('Checkout changed '+path.name)
            count += 1
        print(count, 'tracked files matched the index')


def trace(name):
    with tempfile.TemporaryDirectory() as home:
        cmd = [sys.executable,'-ISB','-X','utf8',str(ROOT/'tests'/(name+'.py')),'-v']
        try:
            result = subprocess.run(cmd, cwd=ROOT, env=verify.portable.child_env(home),
                                    stdin=subprocess.DEVNULL, capture_output=True, timeout=540)
            log = result.stderr
        except subprocess.TimeoutExpired as exc:
            log = (exc.stderr or b'')+b'\nSuite timed out'
        return name+'\n'+re.sub(r'http://127\.0\.0\.1:\d+/[\w-]+','[loopback]',log.decode('utf-8','replace'))


def failures(report):
    rows = report.get('suites') if isinstance(report, dict) else None
    if not isinstance(rows, list) or not rows:
        return list(verify.QUICK)
    return [name for name in verify.QUICK if any(
            isinstance(row,dict) and row.get('suite') == name and not row.get('ok') for row in rows)]


def retry():
    try:
        report = json.loads((Path(os.environ['RUNNER_TEMP'])/'rune.json').read_text('utf-8-sig'))
    except (OSError,ValueError):
        report = None
    failed = failures(report)
    with ThreadPoolExecutor(max_workers=4) as pool:
        for result in pool.map(trace,failed):
            print(result,flush=True)


if __name__=='__main__':
    verify.portable.stdio()
    {'checkout':checkout,'retry':retry}[sys.argv[1]]()
