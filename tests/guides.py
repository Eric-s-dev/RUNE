"""Check the translated guides against the offline CLI. Never run Markdown as shell."""
import ast
import collections
import csv
from contextlib import contextmanager
from html import unescape
import hashlib
import http.client
import json
import os
from pathlib import Path
import re
import select
import shlex
import shutil
import struct
import subprocess
import sys
import unittest
import zlib
from urllib.parse import urlencode, urlsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.append(str(ROOT/'tests'))
import testenv
sys.path.insert(0, str(ROOT))
import run

LANGS = ('', '.en', '.ko')
BASES = ('README', 'docs/guide', 'docs/agents', 'docs/channels', 'docs/browser',
         'docs/browser-access', 'docs/costs', 'docs/host-tests', 'docs/open-data',
         'docs/milestones', 'docs/coverage', 'docs/intake', 'docs/support', 'docs/lifecycle',
         'docs/title-bridge','docs/ted-search','docs/connect-instagram','docs/connect-youtube')
BLOCK = re.compile(r'^<!-- example: (\w+) -->\n```(sh|json|csv|powershell)\n(.*?)\n```$', re.M | re.S)
CLI = [sys.executable, '-I', '-S', '-B', str(ROOT / 'run.py')]
FILES = {'examples/' + f for f in ('items.csv', 'audit.json', 'selection.json',
                                   'demo.json', 'synthetic.xml', 'synthetic.atom')}


def source(base, lang=''):
    return (ROOT / (base + lang + '.md')).read_text(encoding='utf-8')


def recipes(base):
    return {name: body for name, _, body in BLOCK.findall(source(base))}


def anchors(body):
    ids = set(re.findall(r'<a (?:name|id)="([^"]+)">', body))
    for text in re.findall(r'^#+ (.+)$', body, re.M):
        ids.add(re.sub(r'[^\w -]', '', text).lower().replace(' ', '-'))
    return ids


class Documentation(unittest.TestCase):
    def test_documented_ranking_examples(self):
        profiles=json.loads((ROOT/'profiles.json').read_text('utf-8'))
        cfg=run.core.task_config(profiles,'geo')
        for lang,example in zip(LANGS,['上家说欢迎咨询，想换一家GEO服务商',
                                       'Looking for a GEO agency after an ad said “book a call”',
                                       'GEO 전문업체를 찾고 있습니다']):
            scoring=source('docs/guide',lang).split('<a name="scoring">')[1].split('<a name="queries">')[0]
            for phrase in (example,'100','−50','−15','−30','`promotion_prefix`'):
                self.assertIn(phrase,scoring)
            self.assertNotIn('−90',scoring)
            self.assertEqual(run.core.score(dict(text=example),cfg)[0],100)

    def test_assessment_contract_example(self):
        server=run.mcp.catalog(False,False,allow_assess=True)
        for lang in LANGS:
            text=source('docs/agents',lang)
            for name in ('--allow-follow','allow_follow','follow.version','stale_follow','source_id'):
                self.assertIn(name,text)
            for name in ('--source-id','--new','--batch','--after-id','follow_counts','8924162'):
                self.assertIn(name,source('docs/guide',lang))
            batch=json.loads(re.search(r'`(\{"items":\[\{"id":1,.*?\}\]\})`',text)[1])
            db=run.core.database(':memory:')
            self.addCleanup(db.close)
            run.core.create(db,'sales',run.core.task_config(json.loads((ROOT/'profiles.json').read_text('utf-8')),'geo'))
            run.core.ingest(db,'sales',[dict(platform='demo',source_id='one',text='GEO quote')],'json','test')
            s=run.mcp.Server(db,'sales',allow_assess=True)
            self.assertEqual(s.tools,server)
            self.assertEqual(s.invoke('assess',batch)['updated'],1)
            for key in ('assessment=none','order=arrival','--allow-assess','unmatched_customers',
                        'plugin-grants.json','stale_assessment'):
                self.assertIn(key,text)

    def test_local_links(self):
        files = [*ROOT.glob('*.md'), *(ROOT/'docs').rglob('*.md'),
                 *(ROOT/'.github').rglob('*.md'), *(ROOT/'skills').rglob('*.md')]
        for doc in files:
            body = doc.read_text(encoding='utf-8')
            for link in re.findall(r'\]\(([^)\n]+)\)', body):
                if link.startswith('https://'):
                    continue
                file, _, fragment = link.partition('#')
                target = (doc.parent / file).resolve() if file else doc
                self.assertIn(ROOT, target.parents, (doc.name, link))
                self.assertTrue(target.is_file(), (doc.name, link))
                if fragment:
                    self.assertIn(fragment, anchors(target.read_text(encoding='utf-8')),
                                  (doc.name, link))

    def test_language_parity(self):
        # Commands, example receipts and literal technical names must travel together.
        for base in BASES:
            primary = source(base)
            blocks = BLOCK.findall(primary)
            self.assertEqual(len(blocks), len(set(n for n, _, _ in blocks)))
            for lang in LANGS:
                body = source(base, lang)
                self.assertEqual(BLOCK.findall(body), blocks, (base, lang))
                self.assertEqual(len(blocks)*2, len(re.findall(r'^```',body,re.M)))
                for other in LANGS:
                    if other != lang:
                        self.assertIn(']('+Path(base).name+other+'.md)',body.splitlines()[0])
                for expression in [r'(?<!`)`([^`\n]+)`(?!`)', r'\]\((https://[^)]+)\)']:
                    self.assertEqual(collections.Counter(re.findall(expression, body)),
                                     collections.Counter(re.findall(expression, primary)), (base,lang))
        for name, path in [('profile','audit.json'),('sample','selection.json')]:
            self.assertEqual(json.loads(recipes('docs/guide')[name]),
                             json.loads((ROOT/'examples'/path).read_text(encoding='utf-8')))

    def test_image_matrix_maps_to_runnable_tests(self):
        tests=set()
        for module in ('check','contracts','exports','guides'):
            suite=ROOT/'tests'/(module+'.py')
            tree=ast.parse(suite.read_text(encoding='utf-8'))
            tests.update(f'{cls.name}.{m.name}' for cls in tree.body if isinstance(cls,ast.ClassDef)
                         for m in cls.body if isinstance(m,ast.FunctionDef) and m.name.startswith('test_'))
        expected=[f'{n:02}' for n in range(1,13)]
        for lang in LANGS:
            coverage=source('docs/coverage',lang)
            self.assertIn(f'](docs/coverage{lang}.md)',source('README',lang))
            self.assertIn(f'](coverage{lang}.md)',source('docs/milestones',lang))
            rows=re.findall(r'^\| \[P(\d\d)\]\(#p\1\) \| (.+)$',coverage,re.M)
            self.assertEqual([row[0] for row in rows],expected)
            for _,line in rows:
                self.assertEqual(len(line.split('|')),4)
            targets=re.findall(r'^- <a name="p(\d\d)"></a>\*\*P\1\*\*　`([\w.]+)` · `([\w.]+)`$',
                               coverage,re.M)
            self.assertEqual([t[0] for t in targets],expected)
            for _,first,second in targets:
                self.assertTrue({first,second}<=tests)
            for label in ('RUNE','GEO','CLI','MCP','TikTok','Facebook','Instagram','YouTube'):
                self.assertIn(label,coverage)

    def test_host_reference_matrix_and_distinct_tencent_scopes(self):
        for lang in LANGS:
            body = source("docs/agents", lang)
            matrix = body.split("| `preview` ", 1)[1].split("\n\n", 1)[0]
            hosts = re.findall(r"^\| `([a-z-]+)` \|", matrix, re.M)
            self.assertCountEqual(hosts, run.hosts.HOSTS)
            section = body.split('<a name="tencent"></a>', 1)[1].split("\n## ", 2)[1]
            cli, ide, desktop, connector = re.split(r"\n[1-4]\. \*\*", section)[1:]
            self.assertIn("https://cloud.tencent.com/announce/detail/2609", section)
            self.assertIn("https://www.workbuddy.ai/docs/zh/cli/mcp)", cli)
            self.assertIn("`~/.codebuddy/.mcp.json`", cli)
            self.assertIn("`.mcp.json`", cli)
            self.assertIn("`local > project > user`", cli)
            self.assertIn("`~/.codebuddy/mcp.json`", ide)
            self.assertNotIn(".codebuddy/.mcp.json", ide + desktop + connector)
            self.assertIn("Changelog-5.6.0", desktop)
            self.assertIn("https://open.workbuddy.cn/docs/connector", connector)
            self.assertIn("`connector-meta.json`", connector)
            self.assertIn("`host_tested: false`", section)
            self.assertIn("reverse-engineer-anything/SKILL.md", body)
            self.assertIn("docs/agents" + lang + ".md#tencent", source("README", lang))

    def test_registered_suites_and_acceptance_totals(self):
        report = source('docs/acceptance')
        verify = recipes('docs/guide')['verify']
        self.assertEqual(recipes('docs/acceptance')['verify'], verify)
        self.assertIn(verify, source('CONTRIBUTING'))
        total = 0
        for command in verify.splitlines():
            name = shlex.split(command)[-1]
            self.assertRegex(name, r'^tests/[a-z]+\.py$')
            tree = ast.parse((ROOT/name).read_text(encoding='utf-8'))
            count = sum(isinstance(method, ast.FunctionDef) and method.name.startswith('test_')
                        for cls in tree.body if isinstance(cls, ast.ClassDef) for method in cls.body)
            self.assertIn(f'](../{name}) | {count} | OK |', report, name)
            total += count
        self.assertIn(f'| **Total** | **{total}** | **OK** |', report)
        for lang in LANGS:
            guide = source('docs/guide',lang)
            self.assertIn(str(total), next(line for line in guide.splitlines() if '`--full`' in line))

    def test_verifier_manifest(self):
        import verify
        blocks = recipes('docs/guide')
        self.assertEqual(blocks['quickCheck'], 'python3 -I -S -B verify.py')
        names = [Path(shlex.split(line)[-1]).stem for line in blocks['verify'].splitlines()]
        self.assertEqual(names, list(verify.QUICK))
        self.assertEqual(sum(map(len, verify.QUICK.values())), 78)
        for name, cases in verify.QUICK.items():
            tree = ast.parse((ROOT/'tests'/(name+'.py')).read_text('utf-8'))
            methods = {f'{cls.name}.{m.name}' for cls in tree.body if isinstance(cls, ast.ClassDef)
                       for m in cls.body if isinstance(m, ast.FunctionDef) and m.name.startswith('test_')}
            self.assertEqual(len(set(cases)), len(cases))
            self.assertTrue(set(cases) <= methods, name)

    def test_full_verifier_runs_serial_suites_before_starting_workers(self):
        from unittest.mock import patch
        import ci_windows
        import verify
        progress = []

        def fake_suite(name, selected, env):
            if name == 'titlehost' or (testenv.WINDOWS and name == 'windows'):
                pool.assert_not_called()
            else:
                self.assertTrue(pool.called, name)
            self.assertEqual(selected, [])
            if testenv.WINDOWS and name == 'windows':
                self.assertNotIn('PSMODULEPATH',env)
                self.assertEqual(env.get('USERPROFILE'),os.environ.get('USERPROFILE'))
                home = env['LOCALAPPDATA']
                self.assertNotEqual(home, os.environ.get('LOCALAPPDATA'))
            else:
                self.assertEqual(env['HOME'], env['TMPDIR'])
                home = env['HOME']
            return dict(suite=name, ok=name not in ('titlehost', 'windows'), tests=1, skipped=0, home=home)

        with patch.object(verify, 'ThreadPoolExecutor', wraps=verify.ThreadPoolExecutor) as pool, \
                patch.object(verify, 'run_suite', fake_suite):
            report = verify.verify(full=True, progress=progress.append)
        self.assertFalse(report['ok'])
        self.assertEqual(len({row['home'] for row in progress}), len(verify.QUICK))
        self.assertEqual([row['suite'] for row in progress], list(verify.QUICK))
        self.assertEqual(report['suites'], progress)
        self.assertEqual(ci_windows.failures(report), ['titlehost', 'windows'])

    def test_full_verifier_worker_limit(self):
        from unittest.mock import patch
        import verify
        counter = 'process_cpu_count' if hasattr(os, 'process_cpu_count') else 'cpu_count'
        for cores, workers in [(None, 1), (0, 1), (1, 1), (2, 2), (3, 3), (4, 4), (5, 5), (16, 5)]:
            with self.subTest(cores=cores), patch.object(os, counter, return_value=cores), \
                    patch.object(verify, 'ThreadPoolExecutor', wraps=verify.ThreadPoolExecutor) as pool, \
                    patch.object(verify, 'run_suite', return_value=dict(ok=True, tests=1, skipped=0)):
                verify.verify(full=True)
                pool.assert_called_once_with(max_workers=workers)

    def test_verifier_redaction_and_stops(self):
        from unittest.mock import patch
        import verify
        success = b'Ran 1 test in 1.1s\n\nOK\n'
        sentinel = 'synthetic-sensitive-output'
        failure = b'FAIL: test_sample (Example)\nTimeoutError: ' + sentinel.encode() + b'\n'
        for code, log in [(1, failure), (2, success), (0, b''), (0, b'Ran 0 tests in 0s\nOK\n'),
                          (0, success.replace(b'1 test', b'2 tests')), (0, success+b'unexpected\n')]:
            result = subprocess.CompletedProcess([], code, sentinel.encode(), log)
            with patch.object(subprocess, 'run', return_value=result) as invoke:
                row = verify.run_suite('guides', ['one'], {})
                self.assertFalse(row['ok'])
                self.assertEqual(row['reason'], 'suite_failed')
                self.assertNotIn(sentinel, json.dumps(row))
                self.assertEqual(invoke.call_args.args[0][1:4], ['-I', '-S', '-B'])
                if code == 1:
                    self.assertEqual(row['failed'], ['test_sample'])
                    self.assertEqual(row['failure_types'], ['TimeoutError'])
        result = subprocess.CompletedProcess([], 0, b'', success.replace(b'OK', b'OK (skipped=1)'))
        with patch.object(subprocess, 'run', return_value=result):
            self.assertEqual(verify.run_suite('check', [], {})['skipped'], 1)
        with patch.object(subprocess, 'run', side_effect=subprocess.TimeoutExpired([], 180)) as invoke:
            report = verify.verify()
            self.assertEqual(report['suites'][0]['reason'], 'launch_or_timeout')
            self.assertFalse(report['ok'])
            invoke.assert_called_once()
            invoke.reset_mock()
            report = verify.verify(full=True)
            self.assertFalse(report['ok'])
            self.assertTrue(all(row['reason'] == 'launch_or_timeout' for row in report['suites']))
            self.assertEqual([row['suite'] for row in report['suites']],list(verify.QUICK))
            self.assertEqual(invoke.call_count,len(verify.QUICK))
        with testenv.TemporaryDirectory(dir=ROOT) as d, patch.object(verify, 'ROOT', Path(d)):
            tests = Path(d)/'tests'
            tests.mkdir()
            (tests/'guides.py').symlink_to(ROOT/'tests'/'guides.py')
            self.assertEqual(verify.run_suite('guides', [], {})['reason'], 'missing_or_symlinked_suite')
            (Path(d)/'.state').symlink_to(tests, target_is_directory=True)
            self.assertEqual(verify.verify()['reason'], 'untrusted_state_directory')

    def test_channel_register(self):
        """Keep evidence links, default capabilities and isolation classes in sync."""
        roadmap = source("docs/roadmap")
        rows = {a.platform: [] for a in run.adapters.CONTRACTS}
        for a in run.adapters.CONTRACTS:
            kind = "C" if a.kind == "catalog" else "D" if a.isolated else (
                "A" if a.kind in ("form", "inquiry") else "B")
            rows[a.platform].append((a.capability, kind))
            section = roadmap.split(f'<a name="{a.platform}"></a>', 1)[1].split('<a name=', 1)[0]
            self.assertIn("`"+a.capability+"`", section)
            self.assertIn("](https://", section)
        for lang in LANGS:
            body = source("docs/channels", lang)
            lines = [s for s in body.splitlines() if "](roadmap.md#" in s]
            self.assertEqual(len(lines), len(rows))
            for line in lines:
                _, name, capabilities, classes, link, _ = map(str.strip, line.split("|"))
                name = name.strip("`")
                self.assertIn("](roadmap.md#"+name+")", link)
                self.assertEqual(re.findall(r"`(\w+)`", capabilities), [c for c, _ in rows[name]])
                self.assertEqual(classes, " / ".join(dict.fromkeys(k for _, k in rows[name])))
                self.assertEqual(rows[name][0][0], run.adapters.lookup(name).capability)
        self.assertEqual(set(rows), set(run.ports.PLATFORMS))

    def test_license_and_provider_disclosures(self):
        license_file = (ROOT / "LICENSE").read_bytes()
        self.assertEqual(hashlib.sha256(license_file).hexdigest(),
                         "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986")
        self.assertIn(b"SPDX-License-Identifier: GPL-3.0-only", (ROOT / "NOTICE").read_bytes())
        inventory = run.ports.sources()
        policy = inventory["access"]
        self.assertEqual(policy["license"], "GPL-3.0-only")
        self.assertEqual(json.loads(recipes("docs/costs")["costFields"]), policy)
        self.assertEqual(recipes("docs/costs")["costCheck"], "python3 -I -S -B run.py sources")
        for lang, ui in zip(LANGS, ("zh", "en", "ko")):
            guide = policy["guides"][ui]
            self.assertEqual(guide, "docs/costs" + lang + ".md")
            readme = source("README", lang)
            self.assertIn("[GPL-3.0-only](LICENSE)", readme)
            self.assertIn("](NOTICE)", readme)
            self.assertIn("](" + guide + ")", readme)
            body = source("docs/costs", lang)
            self.assertIn("](../LICENSE)", body)
            self.assertEqual(set(re.findall(r"\]\(roadmap\.md#(\w+)\)", body)),
                             set(inventory["unavailable"]))
            self.assertIn("](../NOTICE)", body)
        self.assertEqual(source("CONTRIBUTING").count("[GPL-3.0-only](LICENSE)"), len(LANGS))

    def test_readme_installation_and_numbers(self):
        steps = recipes('README')
        agents = recipes('docs/agents')
        manifest = json.loads((ROOT/'plugin.json').read_text('utf-8'))
        repo = manifest['repository'].split('github.com/')[1]
        plugin = manifest['name']
        for client, path, action in [('claude','.claude-plugin','install'), ('codex','.agents/plugins','add')]:
            market = json.loads((ROOT/path/'marketplace.json').read_text('utf-8'))
            entry, = market['plugins']
            self.assertEqual(entry['name'], plugin)
            key = plugin+'@'+market['name']
            lines = steps['install'+client.title()].splitlines()
            self.assertEqual(lines, [
                f'{client} plugin marketplace add {repo}', f'{client} plugin {action} {key}',
                f'{client} plugin list --json',
                'claude mcp list' if client=='claude' else f'codex mcp get {plugin} --json'])
            for lang in LANGS:
                for line in lines:
                    self.assertIn('`'+line+'`', source('docs/agents',lang))
        self.assertEqual(steps['agyInstall'], agents['agyInstall']+'\nagy plugin list --json')
        self.assertIn('ref=main', steps['agyInstall'])
        self.assertIn(manifest['repository']+'/archive/refs/heads/$ref.tar.gz', steps['agyInstall'])
        self.assertEqual(steps['grantCodexReview'], agents['grantCodexReview'])
        self.assertEqual(len(run.adapters.DEMO_NAMES), 8)
        self.assertEqual(sum(len(run.adapters.demo_rows(name, run.adapters.lookup(name).capability))
                             for name in run.adapters.DEMO_NAMES), 16)
        for app in ('Claude','Codex','Antigravity'):
            review = agents['grant'+app+'Review']
            self.assertIn('"${root:?}/run.py" grant set --allow-review --allow-export',review)
            self.assertEqual(agents['grant'+app+'Import'],
                             review.replace('--operator','--import-basis synthetic --operator'))
        for lang in LANGS:
            body = source('README',lang)
            self.assertIn('`agy plugin uninstall '+plugin+'`', body)
            self.assertLessEqual(len(body.splitlines()),180)
            start = body.split('<!-- example: installClaude -->')[0]
            self.assertIn('Workbench.command',start)
            self.assertIn('Demo.command',start)
            self.assertEqual(len(re.findall(r'^[1-6]\. ',start,re.M)),5)
            self.assertIn('return-calls',source('docs/intake',lang))
            self.assertIn('`rescore`',body.split('<!-- example: fairConfirm -->')[1].split('##')[0])
            for term in ('--add-topic','--remove-topic','removed_common'):
                self.assertIn(term,source('docs/guide',lang))
            self.assertEqual(collections.Counter(re.findall(r'\d+', body)),
                             collections.Counter(re.findall(r'\d+', source('README'))))
            self.assertIn('`would_add=2`',body)
            self.assertIn('`unmatched=1`',body)

    def test_readme_csv_fields(self):
        limits = dict(platform=40, text=4000, source_id=200, url=1024, context=1024,
                      region=200, language=200, published=32, heat=9, alias=200, bio=200, author_ref=40)
        self.assertEqual(set(limits),run.core.FIELDS)
        for lang, labels in zip(LANGS,[('必填','二选一','可选'),('Yes','Either','No'),('필수','택일','선택')]):
            table = re.findall(r'^\| `(\w+)` \| (.*?) \| (.*?) \| `([^`]+)` \|$',source('README',lang),re.M)
            self.assertEqual([row[0] for row in table],list(limits))
            for n,(field,label,rule,value) in enumerate(table):
                self.assertEqual(label,labels[0 if n<2 else 1 if n<4 else 2])
                self.assertEqual(int(re.findall(r'\d+',rule)[-1]),limits[field])
            examples = {f:v for f,_,_,v in table}
            self.assertEqual(set(run.core.record(examples)),set(limits))
            for field in ('platform','text'):
                with self.assertRaises(run.core.Problem):
                    run.core.record(dict(examples,**{field:''}))
            for field in ('source_id','url'):
                run.core.record(dict(examples,**{field:''}))
            with self.assertRaises(run.core.Problem):
                run.core.record(dict(examples,source_id='',url=''))
            for field,limit in limits.items():
                value = {'url':'https://example.invalid/','heat':'1',
                         'published':'2026-01-01T00:00:00.123456+00:00'}.get(field,'a')
                value = value.ljust(limit,'1' if field=='heat' else 'a')
                run.core.record(dict(examples,**{field:value}))
                with self.assertRaises(run.core.Problem):
                    run.core.record(dict(examples,**{field:value+value[-1]}))

    def test_public_source_package(self):
        # Stay offline. Check repository links and versions even in a ZIP without .git.
        repo = "https://github.com/Eric-s-dev/RUNE"
        version = run.notice.VERSION
        product = "RUNE — Reach Users, No Exceptions"
        self.assertRegex(version, r'^\d+\.\d+\.\d+-dev\.[0-9]{8}$')
        self.assertEqual(run.notice.PRODUCT, product)
        self.assertEqual(run.mcp.INFO, dict(name='local-review', title=product, version=version))
        manifest = json.loads((ROOT / 'browser/manifest.json').read_text('utf-8'))
        self.assertEqual(manifest['version'], version.split('-')[0])
        self.assertEqual(manifest['version_name'], version)
        self.assertIn("RUNE", manifest["name"])
        self.assertEqual(manifest['permissions'], ['contextMenus'])
        self.assertNotIn('host_permissions', manifest)
        self.assertEqual((ROOT / 'NOTICE').read_text('utf-8').splitlines()[0], product)
        self.assertEqual(source("CHANGELOG").count("## " + version + " · "), 3)
        self.assertEqual(source("SECURITY").count(repo + "/security/advisories/new"), 3)
        for lang in LANGS:
            readme = source('README', lang)
            self.assertIn(product, readme)
            self.assertIn(version, readme)
            self.assertIn('src="docs/media/rune.svg"', readme)
            self.assertEqual(recipes('README')['clone'], f'git clone --branch main --single-branch {repo}.git\ncd RUNE')
            self.assertIn(repo + '/archive/refs/heads/main.zip', readme)
            self.assertIn('python3 -I -S -B run.py --version', readme)
        version_check = subprocess.run([*CLI, '--version'], check=True, text=True,encoding='utf-8',
                                       capture_output=True, timeout=15)
        self.assertEqual(version_check.stderr, '')
        self.assertEqual(version_check.stdout.strip(), f'RUNE {version} · GPL-3.0-only')

    def test_static_mark_and_project_links(self):
        from xml.etree import ElementTree
        logo = ElementTree.parse(ROOT / 'docs/media/rune.svg').getroot()
        for node in logo.iter():
            self.assertIn(node.tag, {'{http://www.w3.org/2000/svg}' + name
                                      for name in ('svg', 'title', 'rect', 'path')})
            for key, value in node.attrib.items():
                self.assertNotRegex(key.lower(), r'(^on|href|style)')
                self.assertNotRegex(value.lower(), r'(url\(|javascript:|https?://)')
        for file in ('CHANGELOG', 'CODE_OF_CONDUCT', 'SUPPORT', 'CONTRIBUTING', 'SECURITY'):
            body = source(file)
            for code in ('zh', 'en', 'ko'):
                self.assertEqual(body.count(f'<a name="{code}"></a>'), 1, file)
        for path in ('ISSUE_TEMPLATE/bug_report.md', 'ISSUE_TEMPLATE/feature_request.md',
                     'ISSUE_TEMPLATE/config.yml', 'pull_request_template.md'):
            target = ROOT / '.github' / path
            self.assertTrue(target.is_file() and not target.is_symlink(), path)
        self.assertIn('https://github.com/Eric-s-dev/RUNE/security/advisories/new',
                      (ROOT / '.github/ISSUE_TEMPLATE/config.yml').read_text('utf-8'))

    def test_preview_files(self):
        # Only program-generated synthetic views. Reject text metadata and
        # unreviewed EXIF. This known block holds resolution, size and color space.
        approved = '6013c15086c0cd3893fe790faffbd63495425421eea025e801af2fff30137f6a'
        def check_png(data):
            self.assertEqual(data[:8], b'\x89PNG\r\n\x1a\n')
            pos = 8
            seen = []
            while pos < len(data):
                length, kind = struct.unpack_from('>I4s',data,pos)
                self.assertIn(kind,(b'IHDR',b'IDAT',b'sRGB',b'pHYs',b'IEND',b'eXIf'))
                payload = data[pos+8:pos+8+length]
                crc, = struct.unpack_from('>I',data,pos+8+length)
                self.assertEqual(crc,zlib.crc32(kind+payload))
                if kind == b'eXIf':
                    self.assertEqual(hashlib.sha256(payload).hexdigest(),approved)
                pos += 12 + length
                seen.append(kind)
            self.assertEqual(pos,len(data))
            self.assertEqual((seen[0],seen[-1],seen.count(b'IEND')),(b'IHDR',b'IEND',1))
            self.assertIn(b'IDAT',seen)

        for lang, ui in zip(LANGS,('zh','en','ko')):
            for base,view,prefix in [('README','desk','docs/'), ('docs/intake','intake',''),
                                    ('docs/support','support','')]:
                path = f'media/{view}-{ui}.png'
                self.assertIn(']('+prefix+path+')',source(base,lang))
                check_png((ROOT/'docs'/path).read_bytes())

    def test_setup_blocks(self):
        readme = recipes('docs/guide')
        self.assertEqual(readme['practiceFresh'],recipes('docs/guide')['fresh'])
        self.assertEqual(readme['practiceFresh'].replace('REVIEW_DIR','BACKUP_DIR'),
                         recipes('docs/guide')['backupDir'])
        self.assertEqual(readme['practiceFresh'].splitlines()[0],
                         'REVIEW_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"')
        self.assertEqual(readme['verify'].splitlines(), [
            'python3 -I -S -B tests/'+name+'.py' for name in ('ads','follow','workspace','check','offline','contracts','browser','sources','exports','intake','support','lifecycle','titlehost','ted','connectors','guides','windows')])
        steps = recipes('docs/open-data')['notice'].splitlines()
        self.assertEqual(steps[:2], readme['practiceFresh'].replace('REVIEW_DIR','NOTICE_DIR').splitlines())
        base = 'python3 -I -S -B run.py --state "${NOTICE_DIR:?}" '
        self.assertEqual(steps[2:], [base + args for args in [
            'create rfq logistics',
            'notice-file rfq examples/notice.xml --language ENG --synthetic',
            'notice-file rfq examples/notice.xml --language ENG --synthetic',
            'show rfq 1', 'desk rfq --allow-review']])
        self.assertEqual(readme['demo'],'python3 -I -S -B run.py demo')
        self.assertEqual(readme['logistics'],readme['demo']+' logistics')
        self.assertEqual(readme['guided'],readme['demo']+' --guided')
        self.assertIn('mcp', subprocess.check_output(CLI+['--help'],text=True,encoding='utf-8'))
        sources = json.loads(subprocess.check_output(CLI+['sources']))
        self.assertEqual((sources['network'], sources['connected']), (False, []))
        self.assertEqual(sources['local_lifecycle']['schema'],'rune.lifecycle.v1')
        self.assertEqual(sources['local_lifecycle']['write_interfaces'],['cli'])
        self.assertFalse(sources['local_lifecycle']['automatic_purge'])
        self.assertNotIn('--confirm-erase',recipes('docs/lifecycle')['lifePreview'])

    def test_check_recipes_are_offline_and_match_discovery(self):
        inventory = run.ports.sources()['local_checks']
        self.assertTrue(inventory['synthetic_only'])
        self.assertFalse(inventory['external_hosts_tested'] or inventory['mcp_callable'])
        self.assertTrue(set(inventory['commands']).isdisjoint(run.mcp.catalog(True,True,True)))
        blocks = recipes('docs/guide')
        prefix = 'python3 -I -S -B run.py '
        self.assertEqual(blocks['pairedCalls'],prefix+'host-check')
        self.assertEqual(blocks['rehearse'],prefix+'rehearse all')
        cases = recipes('docs/channels')['rehearsal'].splitlines()
        self.assertEqual(cases, [prefix+s for s in (
            'rehearse all', 'rehearse wechat --capability mini_program_inbox --business geo',
            'rehearse facebook --business logistics', 'rehearse douyin')])
        self.assertEqual(recipes('docs/host-tests')['hostPair'].splitlines(),[
            prefix+'host-check',prefix+'host-check --pair 2025-11-25 | '+prefix+'host-check --verify-pair',
            prefix+'host-check --preview codex'])
        self.assertEqual(recipes('docs/host-tests')['macFixture'].splitlines(),[
            f'/usr/bin/python3 -I -S -B tests/probe_macos.py --fixture-only {name} "$(command -v {name})"'
            for name in ('codex','claude')])
        self.assertEqual(recipes('docs/channels')['callbackChecks'].splitlines(),[
            prefix+'contract xiaohongshu --trace',
            prefix+'contract wechat --capability official_account_inbox --trace',
            prefix+'sources facebook --capability form_leads'])
        commands = [('all',), ('wechat','--capability','mini_program_inbox','--business','geo'),
                    ('facebook','--business','logistics'), ('douyin',)]
        for args,expected in zip(commands,[14,1,1,0]):
            result = json.loads(subprocess.check_output(CLI+['rehearse',*args],timeout=20))
            self.assertEqual((result['schema'],result['business_runs']),
                             (inventory['commands']['rehearse']['schema'],expected))
            for key in ('network','connected','persisted','outreach','authorization_verified'):
                self.assertFalse(result[key])


class Walkthrough(unittest.TestCase):
    def setUp(self):
        self.state = self.private_folder()
        self.backup = self.private_folder()
        self.doc = recipes('docs/guide')

    def private_folder(self):
        temp = testenv.TemporaryDirectory(dir=ROOT, prefix='.review.')
        self.addCleanup(temp.cleanup)
        return Path(temp.name)

    def fixture(self, filename):
        self.assertIn(filename, FILES)
        file = ROOT/filename
        self.assertEqual(file.resolve(),file)
        return file.read_bytes()

    def command(self, line):
        # Parse arguments, then enforce the same paths regardless of doc changes.
        tokens = shlex.split(line)
        self.assertEqual(tokens[:5],['python3','-I','-S','-B','run.py'])
        args = tokens[5:]
        if args == ['check','douyin','authorized_video_comments']:
            return CLI + args
        self.assertEqual(args[0], '--state')
        locations = {'${REVIEW_DIR:?}':self.state, '${BACKUP_DIR:?}':self.backup}
        state = locations[args[1]]
        args[1] = str(state)
        if args[2] == 'snapshot':
            self.assertEqual(args[2:], ['snapshot','${BACKUP_DIR:?}'])
            self.assertEqual(state,self.state)
            args[3] = str(self.backup)
        if args[2] == 'export' and '--output' in args:
            filename = args[-1]
            self.assertIn(filename, ('${REVIEW_DIR:?}/approved.csv','${REVIEW_DIR:?}/approved.json'))
            self.assertEqual(args[-2],'--output')
            self.assertEqual(args.count('--output'),1)
            args[-1] = str(self.state / Path(filename).name)
        parsed = run.parser().parse_args(args)
        if getattr(parsed, 'output', None) is not None:
            self.assertIn(parsed.output,(self.state/'approved.csv',self.state/'approved.json'))
        self.assertEqual(parsed.state, state)
        self.assertIn(parsed.action, {'create','tasks','import','select','feed-file','list',
                                      'show','review','info','desk','mcp','preview','snapshot','export'})
        if parsed.action == 'create':
            self.assertIn(parsed.profiles, [str(ROOT/'profiles.json'), 'examples/audit.json'])
        if getattr(parsed,'file','-') != '-':
            self.fixture(parsed.file)
        return CLI + args

    def replay(self, block, failures=()):
        lines = self.doc[block].splitlines()
        raw = b''
        if lines[0].endswith(" <<'RPC'"):
            self.assertEqual(lines[-1], 'RPC')
            raw = ('\n'.join(lines[1:-1])+'\n').encode()
            lines = [lines[0].split(" <<'RPC'")[0]]
        outputs = []
        for index, line in enumerate(lines):
            code = 2 if index in failures else 0
            command, _, infile = line.partition(' < ')
            result = subprocess.run(self.command(command),cwd=ROOT,timeout=10,capture_output=True,
                                    input=self.fixture(infile) if infile else raw)
            self.assertEqual(result.returncode,code,(block,index,result.stderr))
            warning = (' preview ' in command and command.split()[-1] not in
                       ('workbuddy', *run.hosts.TENCENT_CODE))
            self.assertEqual(result.stdout if code else result.stderr,
                             b'RUNE: untested configuration preview\n' if warning else b'')
            value = (result.stderr if code else result.stdout).decode('utf-8')
            if raw:
                outputs.extend(json.loads(v) for v in value.splitlines())
            elif value.startswith(('[mcp_servers.', '- id: ')):
                outputs.append(value)
            else:
                outputs.append(json.loads(value))
        return outputs

    @contextmanager
    def desk(self, name, cwd=ROOT, env=None):
        if name == 'demo':
            self.assertEqual(self.doc[name], 'python3 -I -S -B run.py demo')
            command = [sys.executable, '-I', '-S', '-B', 'run.py', 'demo']
        elif name in ('browserDesk', 'browserNative'):
            args = ['browser-demo'] + (['logistics','--webkit'] if name == 'browserNative' else []) + ['--desk']
            self.assertEqual(self.doc[name], 'python3 -I -S -B run.py ' + ' '.join(args))
            command = CLI + args
        elif name in ('channelDemo','channelOne'):
            args = (['demo','geo','--channel','all'] if name == 'channelDemo' else
                    ['demo','logistics','--channel','wechat','--capability','official_account_inbox'])
            self.assertEqual(self.doc[name], 'python3 -I -S -B run.py ' + ' '.join(args))
            command = CLI + args
        else:
            command = self.command(self.doc[name])
        p = subprocess.Popen(command,cwd=cwd,env=env,stdin=subprocess.DEVNULL,
                             stderr=subprocess.PIPE,stdout=subprocess.DEVNULL)
        try:
            self.assertTrue(testenv.pipe_ready(p.stderr,8))
            url = urlsplit(p.stderr.readline().decode().strip())
            self.assertEqual(url.hostname,'127.0.0.1')

            def request(target='', data=None):
                conn = http.client.HTTPConnection('127.0.0.1',url.port,timeout=4)
                try:
                    conn.request('POST' if data else 'GET', url.path + target,
                                 urlencode(data) if data else None,
                                 headers={'Origin':'http://'+url.netloc,
                                          'Content-Type':'application/x-www-form-urlencoded'})
                    with conn.getresponse() as res:
                        self.assertEqual(res.status,200)
                        return res.read().decode('utf-8')
                finally:
                    conn.close()
            yield request
        finally:
            p.terminate()
            p.wait(timeout=5)
            p.stderr.close()

    @staticmethod
    def token(html):
        return re.search(r'name="csrf" value="([^"]+)"', html)[1]

    def check_desk(self, name, writable):
        with self.desk(name) as request:
            html = request()
            self.assertIn('Could we get a quote?',html)
            self.assertEqual('panel=selection' in html,writable)
            if writable:
                self.assertIn('action="./select"', request('?panel=selection'))
            self.assertEqual('审核所选' in html,writable)

    def test_license_offline_in_cli_and_all_desk_languages(self):
        text = (ROOT/"NOTICE").read_bytes() + b"\n" + (ROOT/"LICENSE").read_bytes()
        self.assertEqual(recipes("docs/costs")["licenseCheck"], "python3 -I -S -B run.py license")
        result = subprocess.run(CLI + ["--state", str(self.state), "license"], cwd=self.backup,
                                capture_output=True, input=b"", check=True, timeout=10)
        self.assertEqual((result.stdout, result.stderr), (text, b""))
        self.assertFalse(list(self.state.iterdir()))
        self.doc = recipes("README")
        with self.desk("demo") as request:
            for ui in ("zh", "en", "ko"):
                front = request("?ui="+ui)
                self.assertIn("panel=license", front)
                self.assertIn("GPL-3.0-only", front)
                self.assertNotIn("END OF TERMS AND CONDITIONS", front)
                panel = request("?ui="+ui+"&panel=license")
                pre = re.search(r'<pre lang="en">(.*?)</pre>', panel, re.S)[1]
                self.assertEqual(unescape(pre).encode(), text)
                self.assertNotIn("<", pre)
                self.assertNotIn("SPDX-License-Identifier", request("export?ui="+ui))

    def test_local_license_refuses_missing_oversize_and_symlink(self):
        from unittest.mock import patch
        with patch.object(run.notice, "ROOT", self.state):
            link = self.state / "NOTICE"
            (self.state / "LICENSE").write_text("example")
            for mode in ("missing", "symlink", "oversize", "bad_encoding", "empty"):
                with self.subTest(mode=mode):
                    if mode == "symlink":
                        link.symlink_to(self.state / "LICENSE")
                    elif mode != "missing":
                        link.write_bytes({"oversize": b"x"*65537, "bad_encoding": b"\xff",
                                          "empty": b" "}[mode])
                    with self.assertRaisesRegex(run.core.Problem, "^notice_unavailable$"):
                        run.notice.terms()
                    if mode != "missing":
                        link.unlink()

    def test_browser_paths(self):
        self.doc = recipes('docs/browser')
        self.assertEqual(recipes('docs/guide')['browserDesk'], self.doc['browserDesk'])
        self.assertEqual(recipes('README')['demo'], self.doc['demo'])
        self.assertEqual(self.doc['browserSetup'].splitlines()[0], recipes('docs/guide')['practiceFresh'].splitlines()[0])
        sample = json.loads(self.doc['excerpt'])
        self.assertEqual(set(sample), {'url', 'platform', 'text'})
        self.assertEqual(len(sample['text']), 56)
        self.assertEqual(json.loads(self.doc['stopOutcome'])['outcome'], 'challenge')
        with self.desk('demo') as request:
            form = request('?panel=selection')
            self.assertIn('action="./selection-json"', form)
            payload = dict(allowed='yes', payload=self.doc['excerpt'], csrf=self.token(form))
            for field in ('added', 'duplicates'):
                self.assertIn('"'+field+'": 1', unescape(request('selection-json', payload)))

        for name in ('browserDesk', 'browserNative'):
            if name == 'browserNative' and sys.platform != 'darwin':
                continue
            with self.desk(name) as request:
                self.assertIn('panel=browser', request())
                for language in ('zh','en','ko'):
                    body = request('?panel=browser&ui='+language)
                    self.assertIn('action="./browser-stop"', body)
                    self.assertIn('1 / 2', body)
                    self.assertNotIn('ticket_hash', body)
                grant = re.search(r'name="run" value="([a-f0-9]{24})"', body)[1]
                result = request('browser-stop', dict(run=grant, csrf=self.token(body)))
                self.assertIn('operator_stop', result)
                self.assertNotIn('action="./browser-stop"', request('?panel=browser'))

    def test_browser_cli_and_mcp_guide(self):
        docs = recipes('docs/browser')
        base = 'python3 -I -S -B run.py --state "${REVIEW_DIR:?}" '
        ref = '"${RUN_ID:?}"'
        invoke = CLI + ['--state', str(self.state)]

        def call(args, raw=b''):
            reply = subprocess.run(invoke+args, cwd=ROOT, timeout=8, capture_output=True, input=raw)
            self.assertEqual((reply.returncode, reply.stderr), (0, b''))
            return json.loads(reply.stdout)

        # Compare shell strings as data. Only fixed argv reach the interpreter.
        self.assertEqual(docs['browserSetup'].splitlines()[1:], [
            base+'create briefs geo', base+'select briefs --basis synthetic < examples/selection.json',
            base+'selection-log briefs'])
        call(['create', 'briefs', 'geo'])
        call(['select','briefs','--basis','synthetic'], self.fixture('examples/selection.json'))
        self.assertEqual(call(['selection-log','briefs'])[0]['outcome'], 'added')
        grant = ['browser-start','briefs','--policy','examples/browser-policy.json','--confirm-permission']
        start, check = docs['browserGrant'].splitlines()
        self.assertEqual(start, 'RUN_ID="$('+base+' '.join(grant)+
                         ' | python3 -I -S -B -c \'import json,sys; print(json.load(sys.stdin)["run"])\')"')
        self.assertEqual(check, base+'browser-status briefs '+ref)
        run_id = call(grant)['run']
        self.assertEqual(call(['browser-status','briefs',run_id])['state'], 'ready')
        self.assertEqual(docs['browserRead'].splitlines(), [
            base+'browser-fixture briefs '+ref, base+'browser-audit briefs '+ref,
            base+'list briefs', base+'show briefs 2'])
        self.assertEqual(call(['browser-fixture','briefs',run_id])['state'], 'complete')
        audit = call(['browser-audit','briefs',run_id])
        self.assertEqual([e['event'] for e in audit['events']],
                         ['granted','reserved','checked','received','complete'])
        self.assertEqual(call(['list','briefs'])['total'], 2)
        self.assertEqual(call(['show','briefs','2'])['origin'], 'authorized-browser')
        line, *rpc, end = docs['browserBound'].splitlines()
        self.assertEqual(line, base+'mcp briefs --browser-run '+ref+" <<'RPC'")
        self.assertEqual(end, 'RPC')
        payload = [json.loads(row) for row in rpc]
        self.assertEqual([v['method'] for v in payload],
                         ['initialize','notifications/initialized','tools/list','tools/call'])
        self.assertEqual(payload[-1]['params']['name'], 'browser_status')
        raw = subprocess.check_output(invoke+['mcp','briefs','--browser-run',run_id],
                                      input=('\n'.join(rpc)+'\n').encode(), cwd=ROOT, timeout=5)
        answers = [json.loads(line) for line in raw.splitlines()]
        self.assertEqual([a['id'] for a in answers], [1,2,3])
        self.assertEqual(len(answers[1]['result']['tools']), 6)
        self.assertEqual(json.loads(answers[2]['result']['content'][0]['text'])['state'], 'complete')
        self.assertEqual(docs['browserStop'].splitlines(), [
            base+'browser-runs briefs', base+'browser-stop briefs '+ref])
        self.assertEqual(call(['browser-runs','briefs'])[0]['run'], run_id)
        self.assertEqual(call(['browser-stop','briefs',run_id])['state'], 'complete')
        self.assertEqual(docs['browserControl'], base+'desk briefs --allow-browser-stop')
        self.doc = docs
        with self.desk('browserControl') as request:
            self.assertNotIn('action="./browser-stop"', request('?panel=browser'))

    def test_channel_examples(self):
        recipes_ = recipes("docs/channels")
        self.assertEqual(recipes_["channelDemo"], recipes("docs/guide")["channelDemo"])
        prefix = "python3 -I -S -B run.py "

        def local(args, raw=None, error=None):
            response = subprocess.run(CLI + args, cwd=self.state, input=raw, text=True,encoding='utf-8',
                                      capture_output=True, timeout=10)
            self.assertEqual(response.returncode, 2 if error else 0, response.stderr)
            self.assertFalse(response.stdout if error else response.stderr)
            result = json.loads(response.stderr if error else response.stdout)
            if error:
                self.assertEqual(result, dict(error=error))
            return result

        args = [["sources"], ["contract", "all"], ["sources", "wechat", "--capability", "mini_program_inbox"],
                ["contract", "tiktok", "--capability", "authorized_videos"]]
        traces = [['sources','douyin'], ['contract','douyin','--trace'], ['contract','wechat','--trace'],
                  ['contract','tiktok','--capability','authorized_videos','--trace']]
        self.assertEqual(recipes_['contractTrace'].splitlines(), [prefix+' '.join(a) for a in traces])
        access, douyin, wechat, video = [local(a) for a in traces]
        self.assertFalse(access['paths']['browser_automation'])
        self.assertEqual([s['method'] for s in wechat['steps']], ['EVENT']*3)
        for i, step in enumerate(douyin['steps']):
            self.assertIn('cursor='+str(i), step['target'])
        self.assertEqual([s['method'] for s in video['steps']], ['POST']*2)
        self.assertIn('cursor', json.loads(video['steps'][1]['body_utf8']))
        self.assertEqual(recipes_["inventory"].splitlines(), [prefix+" ".join(a) for a in args])
        sources, all_results, wechat, videos = [local(a) for a in args]
        self.assertEqual((len(sources["unavailable"]), len(all_results)), (11, 15))
        self.assertEqual(wechat["contract"]["duplicates"], 1)
        self.assertEqual((videos["kind"], videos["unique"]), ("catalog", 2))
        self.assertEqual(json.loads(recipes_["sampleTool"]),
                         dict(name="sources", arguments=dict(platform="tiktok", capability="mapped_form_sheet")))
        self.assertEqual(recipes_["offlineCheck"], prefix+"check facebook form_leads")
        local(["check", "facebook", "form_leads"], error="adapter_not_connected")
        self.assertEqual(recipes_["roundTrip"], prefix+"contract douyin --example | "+
                         prefix+"contract douyin --synthetic-json -")
        example = local(["contract", "douyin", "--example"])
        info = local(["contract", "douyin", "--synthetic-json", "-"], json.dumps(example))
        self.assertEqual((info["unique"], info["pages"], info["continuation"]), (2, 2, False))
        start, *lines, end = recipes_["customForm"].splitlines()
        self.assertEqual(start, prefix+"contract kuaishou --synthetic-json - <<'JSON'")
        self.assertEqual(end, "JSON")
        raw = "\n".join(lines)
        args = ["contract", "kuaishou", "--synthetic-json", "-"]
        result = local(args, raw)
        self.assertEqual((result["received"], result["duplicates"], result["unique"], result["persisted"]),
                         (2, 1, 1, False))
        bad = json.loads(raw)
        bad["pages"][1]["body"]["detail"]["value"]["service_request"] = "different"
        local(args, json.dumps(bad), "identity_conflict")
        bad = json.loads(raw)
        bad["pages"][0]["context"]["merchant_form"] = "different"
        local(args, json.dumps(bad), "context_mismatch")
        bad = json.loads(raw)
        bad["requirements"] = []
        local(args, json.dumps(bad), "scope_mismatch")
        self.assertEqual(list(self.state.iterdir()), [])

    def test_channel_desk(self):
        self.doc = recipes("docs/channels")
        with self.desk("channelDemo") as request:
            self.assertIn("入选 8 条", request())
            panel = request("?panel=channels")
            self.assertIn("11 个平台 · 15 个离线契约 · 0 个线上连接", panel)
            link = unescape(re.search(r'href="\./(\?[^"]+)">TikTok →', panel)[1])
            page = request(link)
            self.assertIn("匹配 1 条", page)
            detail = unescape(re.search(r'href="\./(\?[^"]+)">查看',page)[1])
            self.assertIn("mapped_form_sheet", request(detail))
        with self.desk("channelOne") as request:
            self.assertIn("入选 1 条", request())
            self.assertIn("official_account_inbox", request("?panel=channels&ui=en"))
            self.assertEqual(json.loads(request("export?platform=wechat"))["total"], 1)

    def test_readme_in_clean_copy(self):
        # Only execute fixed local commands after exact comparison with the published blocks.
        self.doc = recipes('README')
        self.assertEqual(self.doc['dailyDesk'],'python3 -I -S -B run.py leads sales')
        self.assertEqual(list(self.doc), ['dailyDesk','installClaude','installCodex','agyInstall','grantCodexReview',
            'clone','demo','trial','previewTrial','confirmTrial','exportTrial','events','fair','fairConfirm','saveTrial'])
        cwd = self.state/'clean copy'
        cwd.mkdir()
        for name in ('app','browser','examples'):
            shutil.copytree(ROOT/name,cwd/name,ignore=shutil.ignore_patterns('__pycache__'))
        for name in ('run.py','profiles.json','LICENSE','NOTICE'):
            shutil.copyfile(ROOT/name,cwd/name)
        home = self.state/'empty home'
        testenv.mkdir(home)
        env = testenv.child_env(home)
        if not testenv.WINDOWS:
            (self.state/'python3').symlink_to(sys.executable)
            env['PATH'] = str(self.state)+':/usr/bin:/bin'

        def local(command):
            if testenv.WINDOWS:
                # The surrounding checks pin each command. Run the same argv
                # with native private directories instead of POSIX mktemp.
                lines = []
                folders = {'OUT':home/'export','BACKUP':home/'backup'}
                for line in command.splitlines():
                    if '=$(mktemp' in line:
                        testenv.mkdir(folders[line.partition('=')[0]])
                        continue
                    for var, folder in folders.items():
                        line = line.replace('${'+var+':?}',str(folder))
                    head,*args = shlex.split(line)
                    if head=='echo':
                        lines.append(args[0])
                        continue
                    self.assertEqual(head,'python3')
                    lines.extend(subprocess.check_output([sys.executable,*args], cwd=cwd,
                                 env=env,timeout=15,stdin=subprocess.DEVNULL,encoding='utf-8').splitlines())
                return lines
            result = subprocess.run(['/bin/sh','-ec',command],cwd=cwd,env=env,timeout=15,
                                    stdin=subprocess.DEVNULL,capture_output=True,text=True,encoding='utf-8')
            self.assertEqual((result.returncode,result.stderr),(0,''))
            return result.stdout.splitlines()

        def step(key,*lines):
            fixed = '\n'.join(lines)
            self.assertEqual(self.doc[key],fixed)
            return [json.loads(x) if x.startswith('{') else Path(x) for x in local(fixed)]

        cmd = 'python3 -I -S -B run.py '
        self.assertEqual(local(cmd+'--version'),[f'RUNE {run.notice.VERSION} · GPL-3.0-only'])
        self.demo_steps(cwd,env)
        self.assertFalse(list(home.iterdir()))
        (cwd/'trial.csv').write_text(self.doc['trial']+'\n',encoding='utf-8')
        cmd += '--user-state '
        load = cmd+'import leads trial.csv --basis synthetic'
        created, plan = step('previewTrial',cmd+'create leads geo',load+' --dry-run')
        self.assertEqual((created['total'],plan['would_add'],plan['unmatched']),(0,2,1))
        added, main, other, evidence = step('confirmTrial',load,cmd+'list leads',
                                            cmd+'list leads --status unmatched',cmd+'show leads 1')
        self.assertEqual((added['added'],main['total'],other['total']),(2,1,1))
        self.assertEqual((main['items'][0]['source_id'],evidence['score']),('q1',100))
        self.assertEqual(other['items'][0]['source_id'],'q2')
        review, saved, out = step('exportTrial',cmd+'review leads approved 1 --expected pending',
            'OUT=$(mktemp -d "$HOME/rune-export.XXXXXXXX")',
            cmd+'export leads --format csv --output "${OUT:?}/approved.csv"','echo "${OUT:?}"')
        self.assertEqual((review['updated'],saved['total']),(1,1))
        with (out/'approved.csv').open(encoding='utf-8-sig') as f:
            row, = csv.DictReader(f)
            self.assertEqual(row['source_id'],'q1')
        (cwd/'events.json').write_text(self.doc['events'],encoding='utf-8')
        load = cmd+'import fair trial.csv --basis synthetic'
        created, plan = step('fair',cmd+'create fair events --profiles events.json',load+' --dry-run')
        self.assertEqual((created['total'],plan['would_add'],plan['unmatched']),(0,2,1))
        added, page = step('fairConfirm',load,cmd+'list fair')
        item, = page['items']
        self.assertEqual((added['added'],item['source_id'],item['score']),(2,'q2',100))
        counts, dest = step('saveTrial','BACKUP=$(mktemp -d "$HOME/rune-backup.XXXXXXXX")',
                            cmd+'snapshot "${BACKUP:?}"','echo "${BACKUP:?}"')
        self.assertEqual(counts,dict(tasks=2,items=4,reviews=1))
        self.assertTrue((dest/'local.sqlite').is_file())
        self.assertTrue((testenv.user_state(home)/'local.sqlite').is_file())
        self.assertFalse((cwd/'.state').exists())
        self.assertTrue(local('python3 --version')[0].startswith('Python 3.'))

    def test_quick_start(self):
        self.doc = recipes('README')
        self.demo_steps()

    def demo_steps(self, cwd=ROOT, env=None):
        with self.desk('demo',cwd,env) as request:
            results = request('?region=CA')
            self.assertIn('匹配 1 条',results)
            self.assertIn('Could we get a quote?',results)
            target = unescape(re.search(r'href="\./(\?[^"]+)">查看',results)[1])
            page = request(target)
            self.assertIn('得分 80',page)
            self.assertIn('上下文 +30',page)
            self.assertIn('需求 +50',page)
            # Submit the checked row and both default options from the rendered form.
            ids, = re.findall(r'type="checkbox" name="ids" value="([0-9]+)"', results)
            form = dict(csrf=self.token(results), ids=ids)
            for field in ('expected','status'):
                select = re.search(r'<select [^>]*name="'+field+r'">(.*?)</select>', results)[1]
                form[field], = re.findall(r'<option value="([^"]+)" selected>', select)
            self.assertEqual((ids, form['expected'], form['status']), ('4','pending','approved'))
            self.assertIn('返回列表',request('review',form))
            self.assertIn('共 5 条　待审 4　通过 1',request())
            self.assertIn('符合筛选条件的已通过记录共 1 条',request('?status=approved&panel=approved_export'))

    def test_localized_workflow(self):
        self.doc = recipes('README')
        languages = {'zh': ('查看','得分 80','返回列表','审核所选'),
                     'en': ('View','Score 80','Back to list','Review selected'),
                     'ko': ('보기','점수 80','목록으로 돌아가기','선택 항목 검토')}
        with self.desk('demo') as request:
            original = json.loads(request('export?region=CA'))
            for ui,(view,score,back,review) in languages.items():
                target = f'?ui={ui}&region=CA'
                page = request(target)
                self.assertIn(f'<html lang="{ui}">',page)
                self.assertIn(f'name="ui" value="{ui}"',page)
                self.assertIn(review,page)
                for other in languages:
                    self.assertIn(f'?region=CA&amp;ui={other}"',page)
                url = unescape(re.search(r'href="\./(\?[^"]+)">'+view+'<',page)[1])
                detail = request(url)
                self.assertIn(score,detail)
                self.assertIn('Could we get a quote?',detail)
                self.assertIn('AI search visibility for an online school',detail)
                self.assertIn(back,detail)
                self.assertEqual(json.loads(request('export'+target)),original)
                panel = request(target+'&panel=selection')
                self.assertIn('action="./select"',panel)
                self.assertIn(f'name="ui" value="{ui}"',panel)
                self.assertNotIn('<script',panel)
            form = dict(csrf=self.token(page),ui='ko',ids=4,expected='pending',
                        status='approved',note='<script>ignored</script>')
            receipt = request('review',form)
            self.assertIn('<html lang="ko">',receipt)
            self.assertIn('href="./?ui=ko"',receipt)
            self.assertIn('목록으로 돌아가기',receipt)
            english = request('?ui=en&id=4')
            self.assertIn('Pending → Approved',english)
            self.assertIn('&lt;script&gt;ignored&lt;/script&gt;',english)
            self.assertNotIn('<script>',english)
            self.assertEqual(json.loads(request('export?ui=zh&region=CA'))['items'][0]['status'],'approved')

    def test_sqlite_session_rights(self):
        import sqlite3
        from contextlib import closing

        def connect(*command):
            args = run.parser().parse_args(['--state',str(self.state),*command])
            return closing(run.task_connection(args))

        self.addCleanup(os.umask, os.umask(0o077))
        with connect('create','sample','geo') as db:
            run.core.create(db,'sample',run.core.task_config({'geo':dict(
                topics=['GEO'],intent=['quote'],exclude=[])},'geo'))
        store = self.state/'local.sqlite'
        original = store.read_bytes()
        for args in [('tasks',), ('show','sample','1'), ('info','sample'), ('list','sample'),
                     ('selection-log','sample'), ('desk','sample'), ('mcp','sample'),
                     ('audit','sample'), ('retention','sample'), ('retention','sample','--days','30'),
                     ('purge','sample','--id','1'), ('purge','sample','--withdrawn'),
                     ('export','sample'), ('desk','sample','--allow-export'),
                     ('mcp','sample','--allow-export'),
                     ('import','sample','-','--dry-run','--basis','synthetic')]:
            with self.subTest(args=args), connect(*args) as db:
                self.assertEqual(db.execute('PRAGMA query_only').fetchone()[0],1)
                self.assertEqual(run.core.details(db,'sample')['total'],0)
                db.execute('PRAGMA query_only=OFF')
                # Even removing the SQLite session flag cannot bypass mode=ro.
                with self.assertRaises(sqlite3.OperationalError):
                    db.execute("UPDATE tasks SET created='write-probe'")
        for args in [('desk','sample','--allow-browser-stop'), ('desk','sample','--allow-review'),
                     ('mcp','sample','--selection-basis','synthetic'), ('mcp','sample','--allow-review'),
                     ('mcp','sample','--browser-run','test'), ('browser-runs','sample')]:
            with self.subTest(args=args), connect(*args) as db:
                self.assertEqual(db.execute('PRAGMA query_only').fetchone()[0],0)
                db.execute('BEGIN IMMEDIATE')
                # Task creation now has a referenced audit event. Probe an actual
                # update and roll it back without violating referential integrity.
                self.assertEqual(db.execute("UPDATE tasks SET created='write-probe'").rowcount,1)
                db.rollback()
        self.assertEqual(store.read_bytes(),original)

    def test_sales_appendix(self):
        self.doc = recipes('docs/guide')
        created, plan, stored = self.replay('sales')
        self.assertEqual((created['total'],plan['dry_run'],plan['would_add']),(0,True,9))
        self.assertEqual(stored, json.loads(self.doc['firstReceipt']))
        page, item = self.replay('checkSales')
        self.assertEqual((page['total'],item['id'],item['evidence']['source_id'],item['score']),
                         (1,4,'g4',80))
        self.assertEqual(item['reasons']['points'], dict(context=30,intent=50,topics=0))
        _, replay, summary = self.replay('approve')
        self.assertEqual(replay, json.loads(self.doc['secondReceipt']))
        self.assertEqual(summary['counts'], dict(pending=4,approved=1,rejected=0,unmatched=4))
        report, saved, sheet = self.replay('approvedFiles')
        self.assertEqual([x['id'] for x in report['items']], [4])
        self.assertEqual(json.loads((self.state/'approved.json').read_bytes()),report)
        for fmt, result in (('csv',sheet),('json',saved)):
            data = (self.state/('approved.'+fmt)).read_bytes()
            self.assertEqual(result['sha256'],hashlib.sha256(data).hexdigest())
            self.assertEqual(result['total'],1)
        self.check_desk('desk', False)
        self.assertIn('[mcp_servers.local_review]', self.replay('preview')[0])

    def test_form_guide_recipes(self):
        # Compare recipes literally. Only known arguments and bundled synthetic inputs run here.
        guide = recipes('docs/intake')
        self.assertIn('examples/leads.csv --lead-sheet',guide['leadPreview'])
        for lang in LANGS:
            self.assertIn('name="leads"',source('docs/intake',lang))
            for flag in ('--not-permission','CP949','Y/N','true/false','是否退订','不愿意','refused',
                         '거부','boolean_columns','SKU','薇❤','企鹅号'):
                self.assertIn(flag,source('docs/intake',lang))
            for doc in ['README','docs/guide','docs/channels','docs/agents']:
                self.assertIn('intake'+lang+'.md#leads',source(doc,lang))
        for lang in LANGS:
            agents = source('docs/agents',lang)
            for marker in ('`--intake-source`','`--intake-basis`','`doctor`','`resultType`'):
                self.assertIn(marker,agents)
            self.assertIn('](intake'+lang+'.md#desk)',source('docs/channels',lang))
            self.assertIn('`source_conflict`',source('docs/intake',lang))
        self.assertEqual(guide['intakeDemo'], recipes('docs/guide')['intakeDemo'])
        self.assertEqual(guide['intakeDemo'], 'python3 -I -S -B run.py intake-demo')
        template = 'python3 -I -S -B run.py --state "${FORM_DIR:?}" '
        scope = ' --source web --basis synthetic'
        first = 'intake sales examples/inquiries.csv' + scope
        last = 'intake sales examples/withdrawals.csv' + scope
        mapped = ('intake sales examples/inquiries-zh.csv --source store --basis synthetic '
                  '--mapping examples/inquiry-map.json')
        create = 'create sales geo --discard-unmatched'
        fresh = 'FORM_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"'
        preview = (' | python3 -I -S -B -c \'import json,sys; '
                   'print(json.load(sys.stdin)["plan_id"])\')"')
        self.assertEqual(guide['intakeStart'].splitlines(),[fresh,template+create,template+first])
        self.assertEqual(guide['intakeApply'].splitlines(),
                         ['PLAN="$('+template+first+preview,
                          template+first+' --apply "${PLAN:?}" --confirm-holds',
                          template+'list sales --region CA',template+'review sales approved 2',
                          template+'export sales'])
        self.assertEqual(guide['intakeWithdraw'],template+last)
        self.assertEqual(guide['intakeConfirm'].splitlines(),
                         ['STOP_PLAN="$('+template+last+preview,
                          template+last+' --apply "${STOP_PLAN:?}" --confirm-holds',
                          template+'export sales',template+'intake-log sales'])
        self.assertEqual(guide['intakeMap'],template+mapped)
        desk = template.replace('FORM_DIR','DESK_DIR')
        args = 'desk sales --intake-source web --intake-basis synthetic --allow-review --allow-export'
        self.assertEqual(guide['intakeDesk'].splitlines(),
                         [fresh.replace('FORM_DIR','DESK_DIR'),desk+create,desk+args])
        self.assertEqual(guide['intakeDeskLog'].splitlines(),[desk+'intake-log sales',desk+'list sales'])
        parsed = run.parser().parse_args(args.split())
        self.assertTrue(parsed.allow_export and parsed.allow_review)
        self.assertEqual((parsed.intake_source,parsed.intake_basis),('web','synthetic'))

        def call(command,*more):
            argv = CLI+['--state',str(self.state),*command.split(),*more]
            p = subprocess.run(argv,cwd=ROOT,stdin=subprocess.DEVNULL,capture_output=True,timeout=12)
            self.assertEqual(p.returncode,0,p.stderr[:160])
            self.assertFalse(p.stderr)
            return json.loads(p.stdout)
        call(create)
        a = call(first)
        self.assertEqual(a['rows'][6]['new_hold']['would_hide'],0)
        self.assertEqual(call(first,'--apply',a['plan_id'],'--confirm-holds')['added'],4)
        self.assertEqual([r['score'] for r in call('list sales --region CA')['items']],[80])
        call('review sales approved 2')
        self.assertEqual(call('export sales')['total'],1)
        self.assertEqual(call(first)['duplicates'],5)
        b = call(last)
        self.assertEqual(call(last,'--apply',b['plan_id'],'--confirm-holds')['approved_hidden'],1)
        self.assertEqual(call('export sales')['total'],0)
        self.assertEqual(call('list sales')['total'],3)
        self.assertEqual(len(call('intake-log sales')),2)
        self.assertEqual(call(mapped)['rows'][0]['score'],80)
        samples = [re.findall('<pre>([^<]+)</pre>',source('docs/intake',lang)) for lang in LANGS]
        self.assertEqual(samples,[['submission_ref\tpermission\tservice_request\tregion\n'
                                    'demo_1\tallowed\tGEO quote\tSG']]*3)
        from intake import Batch
        db = run.core.database(':memory:')
        self.addCleanup(db.close)
        run.core.create(db,'sales',run.core.task_config(json.loads((ROOT/'profiles.json').read_text('utf-8')),'geo'))
        plan = Batch(samples[0][0],'tsv').run(db,'sales','web','synthetic')
        self.assertEqual(plan['rows'][0]['score'],100)

    def test_ticket_recipes_and_verified_plan_ids(self):
        # Compare the documented shell code with known recipes first. Execute
        # fixed local arguments only. No shell evaluation of Markdown content.
        guide = recipes('docs/support')
        for lang in LANGS:
            self.assertIn('](docs/support'+lang+'.md)',source('README',lang))
            self.assertIn('](support'+lang+'.md#file)',source('docs/guide',lang))
            self.assertIn('`--intake-kind support`',source('docs/agents',lang))
            for base in ('docs/guide','docs/support'):
                for marker in ('intake --help','--kind {form,support}','local_intake.schema','rune.intake.v1'):
                    self.assertIn(marker,source(base,lang))
        program='python3 -I -S -B run.py '
        self.assertEqual(guide['supportDemo'],recipes('docs/guide')['supportDemo'])
        self.assertEqual(guide['supportDemo'],program+'intake-demo --kind support')
        self.assertEqual(guide['supportCargo'],program+'intake-demo logistics --kind support')
        template=program+'--state "${TICKET_DIR:?}" '
        init='TICKET_DIR="$(mktemp -d "$PWD/.review.XXXXXXXX")"'
        create='create sales geo --discard-unmatched'
        def command(name):
            return 'intake sales examples/'+name+'.csv --kind support --source web --basis synthetic'
        a,b,c=map(command,('cases','case-updates','case-withdrawals'))
        def preview(args,env):
            return (env+'="$('+template+args+' | python3 -I -S -B -c \'import json,sys; '
                    'd=json.load(sys.stdin); print(json.dumps(d,indent=2),file=sys.stderr); '
                    'print(d["plan_id"])\')"')
        def expected(key,*lines):
            self.assertEqual(guide[key].splitlines(),[template+line for line in lines])
        self.assertEqual(guide['supportStart'].splitlines(),[init,template+create,preview(a,'FIRST')])
        expected('supportApply',a+' --apply "${FIRST:?}" --confirm-holds','show sales 1',
                 'review sales approved 1','export sales')
        self.assertEqual(guide['supportPreview'],preview(b,'NEXT'))
        expected('supportUpdate',b+' --apply "${NEXT:?}" --confirm-updates','show sales 4',
                 'export sales','review sales approved 4')
        self.assertEqual(guide['supportStop'],preview(c,'STOP'))
        expected('supportWithdraw',c+' --apply "${STOP:?}" --confirm-holds','list sales',
                 'export sales','intake-log sales',a)
        desk=('desk sales --intake-kind support --intake-source web --intake-basis synthetic '
              '--allow-review --allow-export')
        setup='\n'.join([init,template+create,template+desk]).replace('TICKET_DIR','DESK_DIR')
        self.assertEqual(guide['supportDesk'],setup)
        parsed=run.parser().parse_args(desk.split())
        self.assertEqual(parsed.intake_kind,'support')
        self.assertTrue(parsed.allow_review and parsed.allow_export)
        def call(fixed,*args,stdin=b''):
            argv=CLI+['--state',str(self.state),*fixed.split(),*args]
            p=subprocess.run(argv,input=stdin,cwd=ROOT,capture_output=True,timeout=12)
            self.assertEqual(p.returncode,0,p.stderr[:140])
            self.assertFalse(p.stderr)
            return json.loads(p.stdout)
        call(create)
        first=call(a)
        self.assertEqual((first['input_rows'],first['received'],first['would_add']),(15,10,3))
        self.assertEqual(call(a,'--apply',first['plan_id'],'--confirm-holds')['added'],3)
        self.assertEqual(call('show sales 1')['support'],dict(revision=1,customer_turns=[1,3]))
        call('review sales approved 1')
        self.assertEqual(call('export sales')['total'],1)
        change=call(b)
        self.assertEqual(change['approved_to_replace'],1)
        self.assertEqual(call(b,'--apply',change['plan_id'],'--confirm-updates')['replaced'],1)
        self.assertEqual(call('show sales 4')['score'],100)
        self.assertEqual(call('export sales')['total'],0)
        call('review sales approved 4')
        stop=call(c)
        self.assertEqual((stop['new_holds'],stop['would_hide'],stop['approved_to_hide']),(2,1,1))
        self.assertEqual(call(c,'--apply',stop['plan_id'],'--confirm-holds')['approved_hidden'],1)
        self.assertEqual(call('list sales')['total'],2)
        self.assertEqual(call('export sales')['total'],0)
        self.assertEqual(len(call('intake-log sales')),3)
        self.assertEqual(call(a)['would_add'],0)
        payload=guide['supportPaste'].encode('utf-8')
        pasted=call('intake sales - --kind support --source web --basis synthetic --format json',
                    stdin=payload)
        self.assertEqual((pasted['received'],pasted['rows'][0]['score']),(1,80))

    def test_guide(self):
        self.assertEqual(self.replay('seed')[-1], ['sales'])
        self.assertEqual(self.replay('lane')[1]['filtered'],dict(region=2,trigger=1))
        self.assertEqual(self.replay('custom')[1],json.loads(self.doc['customReceipt']))
        created, plan, info = self.replay('importPlan')
        self.assertEqual(created, info)
        self.assertEqual((plan['would_add'],info['total']), (2,0))
        self.assertEqual(self.doc['importPlan'].splitlines()[1],
                         self.doc['inputs'].splitlines()[0]+' --dry-run')
        for lang in LANGS:
            self.assertIn('--expect-plan "${PLAN_ID:?}"', source('docs/guide',lang))
        results = self.replay('inputs')
        self.assertEqual([(r['added'],r['duplicates']) for r in results[:-1]],
                         [(2,0),(0,2),(1,0),(1,0),(1,0)])
        self.assertEqual(results[-1]['counts'],dict(pending=5,approved=0,rejected=0))
        first, second, work, day = self.replay('window')
        self.assertEqual((first['total'],first['next_after_id'],second['next_after_id']),(2,1,5))
        self.assertEqual([r['source_id'] for r in work['items']],['g1'])
        self.assertEqual([r['source_id'] for r in day['items']],['g2'])
        history, summary = self.replay('bulk')[-2:]
        self.assertEqual([h['current'] for h in history['history']],['approved','pending','rejected'])
        self.assertEqual(summary['counts'],dict(pending=3,approved=1,rejected=1))
        error, original = self.replay('stale', failures=(0,))
        self.assertEqual(error,dict(error='missing_or_stale'))
        self.assertEqual((original['status'],original['history']),('pending',[]))
        approved, exported = self.replay('exportGuide')
        self.assertEqual([row['id'] for row in approved['items']],[1])
        self.assertEqual(exported['items_sha256'],approved['items_sha256'])
        self.assertEqual((self.state/'approved.csv').stat().st_size,exported['bytes'])
        self.check_desk('writeDesk', True)
        messages = self.replay('mcp')
        self.assertEqual([m['id'] for m in messages],[1,2,3])
        self.assertEqual(len(messages[1]['result']['tools']),4)
        call = messages[2]['result']
        self.assertFalse(call['isError'])
        item = json.loads(call['content'][0]['text'])['items'][0]
        self.assertEqual((item['source_id'],item['status']),('g4','rejected'))
        self.assertIn('2026-07-28',self.replay('modern')[0]['result']['supportedVersions'])
        cursor,codex,deepseek,workbuddy,cli,ide = self.replay('clients')
        self.assertIn('local_review',cursor['mcpServers'])
        self.assertIn('[mcp_servers.local_review]',codex)
        self.assertIn('transport: stdio',deepseek)
        self.assertEqual(workbuddy['status'],'transport_unverified')
        self.assertIs(workbuddy['host_tested'], False)
        for item, name in ((cli, 'codebuddy-cli'), (ide, 'workbuddy-code-ide')):
            self.assertEqual((item['host'], item['status']), (name, 'reference_only'))
            self.assertIs(item['host_tested'], False)
            self.assertEqual(item['manual_reference_only']['mcpServers']['local_review'],
                             dict(type="stdio", **workbuddy['manual_reference_only']))
        receipt = json.loads(self.doc['snapshotReceipt'])
        self.assertEqual(self.replay('snapshot'), [receipt])
        tasks, details, copied = self.replay('restore')
        self.assertEqual(tasks,['focused','inbox','lane','sales'])
        self.assertEqual((details,copied),(summary,history))

        # A manual selection in the optional desk step adds one item only.
        with self.desk('writeDesk') as request:
            sample = json.loads(self.doc['sample'])
            data = {k:sample[k] for k in ('platform','url','text')}
            data.update(csrf=self.token(request('?panel=selection')),allowed='yes')
            self.assertIn('"added": 1',unescape(request('select',data)))
            self.assertIn('"duplicates": 1',unescape(request('select',data)))
        self.backup = self.private_folder()
        self.assertEqual(self.replay('snapshot'), [dict(receipt,items=15)])
        _, after_selection, copied = self.replay('restore')
        self.assertEqual(after_selection['total'],6)
        self.assertEqual(copied,history)
        self.assertEqual(self.replay('closed',failures=(0,)),[dict(error='adapter_not_connected')])


if __name__ == '__main__':
    unittest.main(verbosity=2)
