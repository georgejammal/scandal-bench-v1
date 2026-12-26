#!/bin/sh
# Place beside offline.sb, desk.py and the local Unix socket.
set -eu
cd "$(dirname "$0")"
work="$(pwd -P)"
exec /usr/bin/env -i PATH="/opt/homebrew/bin:/bin:/usr/bin" HOME="$work" TMPDIR="$work" \
  LANG=en_US.UTF-8 PYTHONDONTWRITEBYTECODE=1 /usr/bin/sandbox-exec \
  -D "WORK=$work" -D "CHANNEL=$work/desk.sock" -f "$work/offline.sb" "$@"
