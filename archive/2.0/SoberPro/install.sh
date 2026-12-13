#!/bin/sh
# SoberPro · user installation for Linux desktops
set -eu
base=$(CDPATH='' cd -P -- "$(dirname -- "$0")" && pwd)
if [ "$(uname -s)" != Linux ]; then
    echo "SoberPro wymaga Linuksa." >&2
    exit 1
fi
python=${PYTHON:-python3}
if ! command -v "$python" >/dev/null 2>&1; then
    echo "Zainstaluj Python 3.10+ z obsługą venv i SQLite. Na Void potrzebujesz pakietu python3." >&2
    exit 1
fi
if [ "$#" -eq 0 ]; then
    set -- --auto
fi
exec "$python" -I -B "$base/install.py" "$@"
