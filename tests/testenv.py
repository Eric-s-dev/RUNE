"""Temporary fixtures that exercise native file permissions and pipe APIs."""
from pathlib import Path
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'app'))
from portable import WINDOWS, child_env, mkdir, pipe_ready, private_directory, private_file, retry


class TemporaryDirectory:
    def __init__(self, **kwargs):
        self.temp = tempfile.TemporaryDirectory(**kwargs)
        self.name = self.temp.name
        if WINDOWS:
            self.name = str(Path(self.name)/'private')
            mkdir(Path(self.name))

    def cleanup(self):
        retry(self.temp.cleanup)

    def __enter__(self):
        return self.name

    def __exit__(self, *args):
        self.cleanup()


def mode(path):
    if not WINDOWS:
        return path.stat().st_mode & 0o777
    if path.is_dir():
        private_directory(path)
        return 0o700
    private_file(path, 'unsafe_test_file')
    return 0o600


def share(path, enable=True):
    if WINDOWS:
        args = ['/grant','*S-1-5-32-545:(R)'] if enable else ['/remove:g','*S-1-5-32-545']
        subprocess.run(['icacls.exe', str(path), *args], capture_output=True, check=True)
    else:
        path.chmod((0o700 if path.is_dir() else 0o600) | (0o055 if enable and path.is_dir()
                                                       else 0o044 if enable else 0))


def user_state(home):
    return home/('rune' if WINDOWS else '.local/share/rune')
