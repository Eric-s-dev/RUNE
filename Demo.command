#!/bin/sh
set -eu
cd -P "$(dirname "$0")"
printf '%s\n' 'RUNE · 离线演示 · 合成数据。请在本机浏览器打开下方完整网址。按 Ctrl+C 结束。'
exec /usr/bin/python3 -I -S -B ./run.py demo "$@"
