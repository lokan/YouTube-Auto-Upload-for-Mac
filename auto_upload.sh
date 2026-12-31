#!/bin/zsh -f
set -eu
umask 077
admin="${0:A:h}"
exec "$admin/.venv/bin/python" -I -B "$admin/ytau.pyz" "$@"
