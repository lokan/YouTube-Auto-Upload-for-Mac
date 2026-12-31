#!/bin/zsh -f
set -eu
umask 077
cd "${0:A:h}"
for python in "$HOME/Downloads/YouTube Auto Upload/0 - ADMIN/.venv/bin/python" /opt/homebrew/bin/python3 /usr/local/bin/python3 python3; do
    if "$python" -I -B -c 'import sys; sys.exit(sys.version_info < (3, 10))' 2>/dev/null; then
        exec "$python" -I -B install.py
    fi
done
print -u2 'Install Python 3.10+ / Installe Python 3.10+ / Instala Python 3.10+'
exit 1
