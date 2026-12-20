#!/bin/sh
set -eu
cd -P "$(dirname "$0")"
umask 077
for python in /usr/bin/python3 /opt/homebrew/bin/python3 /usr/local/bin/python3 "$HOME/.local/bin/python3"; do
    if [ -x "$python" ] && "$python" -I -S -B -c 'import sys, sqlite3; sys.exit(sys.version_info < (3,9))' >/dev/null 2>&1; then
        exec "$python" -I -S -B ./run.py workbench "$@"
    fi
done
printf '%s\n' '需要带 SQLite 的 Python 3.9 或更高版本。请先安装 Python 3。' 'Install Python 3.9+ with SQLite. / SQLite가 포함된 Python 3.9 이상을 설치하세요.' >&2
exit 1
