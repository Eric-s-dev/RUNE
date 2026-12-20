"""Portable policy checks plus exercises on an actual Windows kernel."""
from pathlib import Path
import os
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/'app'))
import portable


class Policy(unittest.TestCase):
    def test_report_cleanup(self):
        from unittest.mock import patch
        sys.path.insert(0,str(ROOT/'tests'))
        import ci_windows as ci
        verify = ci.verify
        with patch.dict(os.environ, RUNE_TEST_MARKER='user', PSMODULEPATH='override'):
            user = verify.windows_test_env(ROOT)
            self.assertEqual(user['RUNE_TEST_MARKER'],'user')
            self.assertEqual(user['LOCALAPPDATA'],str(ROOT))
            self.assertNotIn('PSMODULEPATH',user)
        with tempfile.TemporaryDirectory() as folder, patch.object(verify.tempfile,'TemporaryDirectory') as temp:
            temp.return_value.__enter__.return_value = folder
            temp.return_value.__exit__.side_effect = PermissionError("secret")
            temp.return_value.name = folder
            temp.return_value.cleanup.side_effect = PermissionError('secret')
            row = dict(ok=True, tests=2, skipped=0, suite='windows')
            with patch.object(verify,'run_suite',return_value=row), patch.object(verify,'QUICK',{'windows':()}):
                report = verify.verify()
        self.assertFalse(report['ok'])
        self.assertEqual(report['suites'],[row])
        self.assertEqual(report['tests'],2)
        self.assertEqual(report['cleanup_error'],'workspace_cleanup_failed')
        self.assertNotIn('secret',str(report))
        for bad in ({}, {'suites':[]}, None):
            self.assertEqual(ci.failures(bad),list(verify.QUICK))
        self.assertEqual(ci.failures({'suites':[row,dict(row,ok=False,suite='ads'),
                                                dict(row,ok=False,suite='other')]}),['ads'])

    def test_output_location(self):
        from pathlib import PureWindowsPath as Win, PurePosixPath as Posix
        for target in [Win(r'C:\表 格\one.xlsx'),Win('D:/one.xlsx'),Win(r'~\one.xlsx'),
                       Posix('/tmp/one.xlsx'),Posix('~/one.xlsx')]:
            self.assertTrue(portable.output_location(target))
        for target in [Win('C:one.xlsx'),Win('/one.xlsx'),Win('one.xlsx'),Posix('one.xlsx')]:
            self.assertFalse(portable.output_location(target))

    def test_no_console(self):
        with open(os.devnull,'rb') as null:
            self.assertFalse(portable.console(null))
        with tempfile.TemporaryFile() as file:
            self.assertFalse(portable.console(file))

    def test_disconnect(self):
        import errno
        read, write = os.pipe()
        os.close(read)
        with os.fdopen(write,'wb') as pipe, tempfile.TemporaryFile() as file:
            self.assertTrue(portable.disconnected(BrokenPipeError(),pipe))
            self.assertFalse(portable.disconnected(OSError(errno.ENOSPC,'full'),pipe))
            self.assertFalse(portable.disconnected(OSError(errno.EINVAL,'bad'),file))
            self.assertEqual(portable.disconnected(OSError(errno.EINVAL,'bad'),pipe),portable.WINDOWS)

    def test_windows_locations(self):
        from pathlib import PureWindowsPath as Win
        for path in [r'\\server\share\表.csv',r'Z:\表.xlsx',r'E:\one.csv','relative.csv']:
            self.assertTrue(portable.win_path(Win(path)), path)
        for path in [r'\\.\NUL',r'\\?\C:\one',r'\\host\pipe\test',r'\\server\share\con.csv',
                     r'C:foo',r'\root',r'Z:\out:stream',r'\\server\share\trailing.']:
            self.assertFalse(portable.win_path(Win(path)), path)

    def test_reparse_tags(self):
        for tag in (0xA0000003,0xA000000C,0x20000001):
            self.assertFalse(portable.allowed_tag(tag,False))
        for tag in (0x9000001A,0x9000F01A,0x80000015):
            self.assertTrue(portable.allowed_tag(tag,False))
            self.assertFalse(portable.allowed_tag(tag,True))
        self.assertTrue(portable.allowed_tag(0x80000017,True))

    def test_final_directory(self):
        self.assertTrue(portable.same_directory(r'C:\Data\One',r'\\?\c:\Data\one'))
        self.assertFalse(portable.same_directory(r'C:\Data\One',r'\\?\C:\Packages\Cache\One'))
        self.assertFalse(portable.same_directory(r'C:\Data\One',r'\\?\D:\Data\One'))

    def test_acl(self):
        user, admin, system = 'S-1-5-21-1', 'S-1-5-32-544', 'S-1-5-18'
        for owner in (user, admin, system):
            self.assertTrue(portable.private_acl(user, owner, [user, admin, system]))
            for other in ('S-1-1-0', 'S-1-5-32-545', 'S-1-5-21-2', None):
                self.assertFalse(portable.private_acl(user, owner, [user, other]))
                self.assertFalse(portable.private_acl(user, other, [user]))
        self.assertFalse(portable.private_acl(user, user, []))

    def test_names(self):
        for name in ['CON', 'nul.csv', 'con .xlsx', 'foo.', 'foo ', 'a:b', 'LPT²', 'com1.log', 'CONOUT$']:
            self.assertFalse(portable.win_component(name), name)
        for name in ["韩 文&%!()'한", 'computer', 'a.b', 'CONSOLE']:
            self.assertTrue(portable.win_component(name), name)

    def test_quote(self):
        self.assertEqual(portable.powershell(["D:\\路 径&%!()'$x[1]\\python.exe", 'a$b', '']),
                         "& 'D:\\路 径&%!()''$x[1]\\python.exe' 'a$b' ''")


import subprocess
import tempfile
from contextlib import closing
import core
import storage
import permissions
import adkey


class Native(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not portable.WINDOWS:
            return
        # Keep the system's first PowerShell load separate from launcher timings.
        try:
            powershell = Path(portable.child_env()['SYSTEMROOT'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
            subprocess.run([str(powershell),'-NoProfile','-NonInteractive','-Command','exit 0'],
                           stdin=subprocess.DEVNULL,capture_output=True,timeout=60,check=True)
        except (OSError, subprocess.SubprocessError) as exc:
            raise RuntimeError(f'Windows PowerShell 5.1 warm-up failed ({exc})') from exc

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.folder = self.root/"中 文&%TEMP%!()'$x[1]한"
        portable.mkdir(self.folder)

    def expose(self, path):
        if portable.WINDOWS:
            subprocess.run(['icacls', str(path), '/grant', '*S-1-5-32-545:(R)'], check=True,
                           capture_output=True)
        else:
            path.chmod(0o755 if path.is_dir() else 0o644)

    def test_directory_and_database(self):
        from unittest.mock import patch
        denied = PermissionError()
        denied.winerror = 5
        with patch.object(storage,'private_directory',side_effect=denied):
            for existing in (True,False):
                with self.assertRaisesRegex(core.Problem,'private_state_required'):
                    storage.database_path(self.folder,existing=existing)
            denied.winerror = 32
            with self.assertRaises(PermissionError):
                storage.database_path(self.folder,existing=True)
        if portable.WINDOWS:
            import winfiles
            with patch.object(winfiles,'obtain',side_effect=winfiles.c.WinError(5)):
                with self.assertRaisesRegex(core.Problem,'private_state_required'):
                    storage.database_path(self.folder,existing=True)
        path = storage.database_path(self.folder)
        with closing(core.database(path)) as db:
            self.assertFalse(db.in_transaction)
            if portable.WINDOWS:
                with self.assertRaises(PermissionError):
                    path.unlink()
        other = self.folder/'alias'
        os.link(path, other)
        with self.assertRaisesRegex(core.Problem, 'unsafe_database'):
            storage.database_path(self.folder)
        other.unlink()
        self.expose(path)
        with self.assertRaisesRegex(core.Problem, 'unsafe_database'):
            storage.database_path(self.folder)
        self.expose(self.folder)
        with self.assertRaisesRegex(core.Problem, 'private_state_required'):
            storage.private_directory(self.folder)

    def test_key_and_grants(self):
        self.assertEqual(len(adkey.read(self.folder, create=True)), 32)
        self.expose(self.folder/adkey.NAME)
        with self.assertRaises(core.Problem):
            adkey.read(self.folder)
        path = self.folder/permissions.FILE
        with portable.new_file(path, exact=True) as stream:
            stream.write(core.dumps(dict.fromkeys(permissions.FLAGS, False) |
                         dict(operator=None, import_basis='', selection_basis='')).encode())
        self.assertFalse(permissions.load(self.folder)['allow_follow'])
        self.expose(path)
        with self.assertRaises(core.Problem):
            permissions.load(self.folder)

    def test_redirect(self):
        alias = self.root/'alias'
        if portable.WINDOWS:
            self.folder.rename(self.root/'target')
            subprocess.run(['cmd.exe','/d','/c','mklink','/j','alias', 'target'],
                           cwd=self.root, check=True, capture_output=True)
        else:
            alias.symlink_to(self.folder, target_is_directory=True)
        with self.assertRaises(core.Problem):
            storage.database_path(alias)
        if portable.WINDOWS:
            (self.root/'target'/'one.csv').write_bytes(b'x')
            with self.assertRaises(core.Problem):
                portable.input_file(alias/'one.csv')


    def test_windows_handles(self):
        if not portable.WINDOWS:
            return
        from unittest.mock import patch
        import winfiles as win
        source = self.folder/'表.csv'
        source.write_bytes(b'input')
        for drive in (2,4):
            with patch.object(win,'drive_type',return_value=drive), patch.object(win,'volume',return_value=True):
                with portable.input_file(source) as f:
                    self.assertEqual(f.read(),b'input')
                for target in (source,self.folder/'out.xlsx'):
                    with self.assertRaisesRegex(core.Problem,'local_drive_required|persistent_acl_required'):
                        portable.check_target(target)
        link = self.folder/'other.csv'
        os.link(source,link)
        with self.assertRaisesRegex(core.Problem,'expected_regular_file'):
            portable.input_file(link)
        link.unlink()
        # Real final path from an open directory, with a different expected location.
        h = win.obtain(self.folder,'private_state_required',folder=True)
        try:
            win.verify_directory(h,self.folder)
            with self.assertRaisesRegex(core.Problem,'redirected_directory'):
                win.verify_directory(h,self.root)
        finally:
            win.close(h)
        original = win.open_handle
        def redirected(name,*args):
            return original(str(self.root) if Path(name)==self.folder else name,*args)
        with patch.object(win,'open_handle',redirected):
            with self.assertRaisesRegex(core.Problem,'redirected_directory'):
                portable.local_data({'LOCALAPPDATA':str(self.folder)})
        with patch.dict(os.environ,OneDrive=str(self.folder)):
            with self.assertRaisesRegex(core.Problem,'cloud_state'):
                portable.mkdir(self.folder/'state')
            self.assertFalse((self.folder/'state').exists())
            with portable.input_file(source) as f:
                self.assertEqual(f.read(),b'input')
            with portable.new_file(self.folder/'out.xlsx',sheet=True) as f:
                f.write(b'output')

    def test_local_app_data(self):
        base = str(self.folder)
        self.assertEqual(portable.local_data({'LOCALAPPDATA':base}), self.folder/'rune')
        for env in ({'USERPROFILE':base}, {'LOCALAPPDATA':'relative'}):
            with self.assertRaisesRegex(core.Problem,'local_app_data_required'):
                portable.local_data(env)


    def test_minimal_child(self):
        env = portable.child_env(self.root)
        env['PYTHONIOENCODING'] = 'cp1252'
        cmd = [sys.executable, '-ISB', '-X', 'utf8=0', str(ROOT/'run.py'), '--state', str(self.folder)]
        for args in (['create','sales','geo'], ['tasks']):
            subprocess.run(cmd+args, env=env, check=True, capture_output=True)
        result = subprocess.run(cmd+['export','sales','--new'], env=env, capture_output=True, check=True)
        self.assertIn('没有新通过'.encode(),result.stdout)
        msg = b'{"jsonrpc":"2.0","id":1,"method":"ping"}\n'
        result = subprocess.run(cmd+['mcp','sales'],env=env,input=msg,capture_output=True,check=True)
        self.assertEqual(result.stdout.count(b'\n'),1)
        self.assertNotIn(b'\r',result.stdout)
        self.assertEqual(core.decode(result.stdout)['id'],1)
        if portable.WINDOWS:
            import shutil
            install = self.root/'plugin'
            shutil.copytree(ROOT/'app',install/'app')
            for name in ('plugin.py','run.py','profiles.json'):
                shutil.copyfile(ROOT/name,install/name)
            for bad in ['NUL.csv','COM1.xlsx','foo.','foo ','foo:stream']:
                with self.assertRaisesRegex(core.Problem, 'unsafe_windows_path'):
                    portable.check_target(self.folder/bad)
            for key in ('USERPROFILE','HOME','SYSTEMROOT','LOCALAPPDATA'):
                stripped = env.copy()
                stripped.pop(key,None)
                if key == 'SYSTEMROOT':
                    probe = subprocess.run([sys.executable,'-ISB','-c','pass'],env=stripped,capture_output=True)
                result = subprocess.run([sys.executable,'-ISB',str(install/'plugin.py'),'plugin'],
                                        env=stripped,input=msg,capture_output=True)
                if key == 'SYSTEMROOT' and probe.returncode:
                    self.assertIn(b'_Py_HashRandomization_Init',probe.stderr)
                    self.assertEqual(result.returncode,probe.returncode)
                    self.assertIn(b'_Py_HashRandomization_Init',result.stderr)
                elif key == 'LOCALAPPDATA':
                    self.assertIn(b'local_app_data_required',result.stderr)
                else:
                    self.assertEqual(result.returncode,0,result.stderr)
                    self.assertEqual(core.decode(result.stdout)['id'],1)

    def test_exclusive_listener(self):
        import socket
        import desk
        with desk.LoopbackServer(('127.0.0.1',0),None) as server, socket.socket() as other:
            other.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            with self.assertRaises(OSError):
                other.bind(server.server_address)

    def test_busy(self):
        # A sharing violation has a specific message through all three CLI paths.
        from unittest.mock import patch
        import intake_views
        with patch.object(portable,'download_folder',return_value=None):
            self.assertEqual(intake_views._output_path('con'),'')
        with patch.object(portable,'download_folder',return_value=(self.folder,self.folder)):
            output = Path(intake_views._output_path('con'))
            self.assertEqual(output.parent,self.folder)
            self.assertTrue(output.name.startswith('RUNE-con-'))
        if portable.WINDOWS:
            import winfiles
            actual = winfiles.downloads()
            self.assertTrue(actual is None or actual.is_absolute())
            with patch.object(winfiles,'downloads',return_value=None):
                self.assertEqual(intake_views._output_path('con'),'')
        else:
            with patch.object(Path,'home',side_effect=RuntimeError):
                self.assertEqual(intake_views._output_path('con'),'')
        path = self.folder/'表.xlsx'
        path.write_bytes(b'test')
        if portable.WINDOWS:
            import winfiles as win
            h = win.open_handle(str(path), win.READ, 0, None, win.OPEN_EXISTING, 0, None)
            win.check(h != win.P(-1).value)
            try:
                cmd = [sys.executable,'-ISB',str(ROOT/'run.py'),'--state',str(self.folder)]
                subprocess.run(cmd+['create','sales','geo'],check=True,capture_output=True)
                for op,extra in [('intake',['--basis','synthetic','--lead-sheet']),
                                 ('writeback',['--output',str(self.folder/'out.xlsx')]),('return-calls',[])]:
                    child = subprocess.run(cmd+[op,'sales',str(path),'--source','ads',*extra],
                                           capture_output=True,timeout=10)
                    self.assertEqual(child.returncode,2)
                    self.assertIn('先在 Excel'.encode(),child.stderr)
                with self.assertRaisesRegex(core.Problem,'sheet_busy'):
                    portable.require_new_sheet(path)
                with self.assertRaises(OSError) as caught:
                    portable.input_file(path)
                error = caught.exception
            finally:
                win.close(h)
        else:
            error = OSError()
            error.winerror = 32
        self.assertIn('先在 Excel',core.error_detail(portable.failure(error, sheet=True))['hint'])
        self.assertEqual(portable.failure(error),'storage_busy')


    def test_incomplete_archive(self):
        import shutil
        for name in ('Workbench.cmd','Demo.cmd'):
            path = self.folder/name
            shutil.copyfile(ROOT/name,path)
            text = path.read_text('ascii')
            self.assertIn(r'if not exist "%~dp0app\launch.cmd" goto missing',text.splitlines())
            self.assertEqual(text.splitlines().count(':missing'),1)
            self.assertLess(text.index('set "RUNE_ACTION='),text.index(':missing'))
            self.assertIn('pause',text)
            self.assertNotRegex(text,r'(?i)\b(Write-Host|Join-Path|Get-Content)\b')
            self.assertIn('Extract the entire folder first',text)
            codes = text.split('[char[]](')[1].split(')')[0]
            prompt = ''.join(chr(int(v)) for v in codes.split(','))
            self.assertIn('请先解压整个文件夹',prompt)
            self.assertIn('전체 폴더',prompt)
            if portable.WINDOWS:
                result = subprocess.run(['cmd.exe','/d','/c',name],cwd=self.folder,
                                        input=b'\r\n',capture_output=True,timeout=12)
                self.assertEqual(result.returncode,2,result.stderr)
                for phrase in ('请先解压整个文件夹','Extract the entire folder first','전체 폴더'):
                    self.assertIn(phrase.encode(),result.stdout)
            path.unlink()

    def test_launchers(self):
        import shutil
        install = self.folder
        for name in ('Workbench.cmd','Demo.cmd','app/launch.cmd'):
            text = (ROOT/name).read_text('ascii')
            self.assertIn('DisableDelayedExpansion',text)
            self.assertNotIn('py.exe',text)
            self.assertNotIn('%%~$PATH:P',text)
        prompt = (ROOT/'app/python-required.txt').read_text('utf-8')
        for lang in ('安装管理器','install manager','설치 관리자'):
            self.assertTrue(any(lang in line and 'py install 3.13' in line
                                for line in prompt.splitlines()),lang)
        self.assertIn('python-required.txt',text)
        self.assertNotRegex(text,r'(?i)\b(Write-Host|Join-Path|Get-Content)\b')
        self.assertIn('[IO.File]::ReadAllText',text)
        self.assertIn('pause\nexit /b 2',text)
        self.assertNotIn('py install',text)
        guard = (r'if (!$root -or ![IO.Path]::IsPathRooted($root) -or ![IO.File]::Exists("$root\run.py")) '
                 "{ throw 'Check plugin path' }")
        steps = [r'& $python -I -S -B "$root\run.py" grant '+op for op in
                 ('set --allow-review --allow-export --operator desk-a','show','revoke')]
        for suffix in ('','.en','.ko'):
            readme = (ROOT/('README'+suffix+'.md')).read_text('utf-8')
            self.assertLessEqual(len(readme.splitlines()),180)
            self.assertIn('py install 3.13',readme)
            manual = (ROOT/'docs'/('guide'+suffix+'.md')).read_text('utf-8')
            for item in ('Windows Server 2025','Windows 11 ARM','Windows 10','26.5',
                         'py install 3.13','UNC','OneDrive','WPS','Workbench.cmd'):
                self.assertIn(item,manual)
        for guide in (ROOT/'docs').glob('agents*.md'):
            body = guide.read_text('utf-8')
            self.assertIn('py install 3.13',body)
            self.assertIn('SYSTEMROOT',body)
            self.assertIn('3.9',body.split('SYSTEMROOT')[1].split('\n')[0])
            self.assertIn('python.org',body.split('SYSTEMROOT')[1].split('\n')[0])
            commands = '\n'.join(block.split('```',1)[0] for block in body.split('```powershell\n')[1:])
            self.assertNotIn('join-path',commands.lower())
            self.assertEqual(commands.count(r'Microsoft.PowerShell.Utility\ConvertFrom-Json'),3)
            for step in (guard, *steps):
                self.assertIn(step,commands.splitlines())
        if not portable.WINDOWS:
            return
        for name in ('Workbench.cmd','Demo.cmd','profiles.json','run.py'):
            shutil.copyfile(ROOT/name,install/name)
        for name in ('app','examples'):
            shutil.copytree(ROOT/name,install/name)
        data = self.root/'data'
        data.mkdir()
        env = portable.child_env(data)
        # Hide all interpreter search locations in this child only.
        missing = dict(env, PATH=str(data), ProgramFiles=str(data), RUNE_ACTION='--help')
        missing['ProgramFiles(x86)'] = str(data)
        result = subprocess.run(['cmd.exe','/d','/c',r'app\launch.cmd'],cwd=install,
                                env=missing,input=b'\r\n',capture_output=True,timeout=5)
        self.assertEqual(result.returncode,2,result.stderr)
        for line in prompt.splitlines():
            self.assertIn(line.encode(),result.stdout)
        # Shadow both executable names with placeholders without runtime DLLs.
        alias = self.folder/'Store aliases'
        alias.mkdir()
        for exe in ('python.exe','python3.exe'):
            (alias/exe).touch()
        env['PATH'] = os.pathsep.join([f'"{alias}"',str(Path(sys.executable).parent),env['PATH']])
        # Execute fixed, doc-matched commands only in the disposable installation.
        powershell = Path(env['SYSTEMROOT'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        ps_env = dict(os.environ, LOCALAPPDATA=str(data), PATH=env['PATH'],
                      EXE=sys.executable, INSTALL=str(install))
        ps_env.pop('PSMODULEPATH', None)  # Also when running this suite directly.
        for step,key in zip(steps,('replaced','allow_review','revoked')):
            script = '\n'.join(('$python=$env:EXE','$root=$env:INSTALL',guard,step,'exit $LASTEXITCODE'))
            result = subprocess.run([str(powershell),'-NoProfile','-NonInteractive','-Command',script],
                                    env=ps_env,cwd=install,
                                    capture_output=True,timeout=20,check=True)
            self.assertTrue(result.stdout.strip(),key)
            self.assertTrue(core.decode(result.stdout)[key])
        self.assertFalse((data/'rune'/permissions.FILE).exists())
        # Stub only the system browser. Never put a capability in test output.
        with (install/'app/portable.py').open('a',encoding='utf-8') as f:
            f.write("\ndef open_browser(address):\n    print('started', flush=True)\n    sys.stdin.readline()\n    raise KeyboardInterrupt\n")
        def launch(name):
            return subprocess.Popen(['cmd.exe','/d','/v:off','/c',name+'.cmd'],cwd=install,env=env,
                                    stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        for name in ('Demo','Workbench','Workbench'):
            with launch(name) as process:
                try:
                    if name=='Workbench':
                        process.stdin.write(b'sales\ngeo\nshop\nsynthetic\n' if not (data/'rune/local.sqlite').exists() else b'')
                        process.stdin.flush()
                    self.assertTrue(portable.pipe_ready(process.stdout,20))
                    self.assertEqual(process.stdout.readline().strip(),b'started')
                    if name=='Workbench':
                        with launch(name) as second:
                            out,err=second.communicate(b'',timeout=12)
                            self.assertIn(b'already open',err)
                            self.assertNotIn(b'http://',out+err)
                finally:
                    out,err=process.communicate(b'\n',timeout=12)
                    self.assertNotIn(b'http://',out+err)
        with closing(storage.open_existing(data/'rune',readonly=True)) as db:
            self.assertEqual(db.execute('pragma quick_check').fetchone()[0],'ok')


if __name__ == '__main__':
    unittest.main()
