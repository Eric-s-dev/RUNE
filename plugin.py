"""Keep this bootstrap parseable by older Python 3 interpreters."""
import sys

if sys.version_info < (3, 9):
    sys.exit("RUNE needs Python 3.9 or newer. Check python3 on the host PATH.")

try:
    import sqlite3
except ImportError:
    sys.exit("RUNE needs Python with SQLite support. Check python3 on the host PATH.")

from pathlib import Path
import runpy

runpy.run_path(str(Path(__file__).resolve().with_name("run.py")), run_name="__main__")
