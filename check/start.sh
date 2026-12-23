#!/bin/bash
# Start a bsys beside the machine's own manager, with its own units, state and logs, to test it.
# usage: check/start.sh FOLDER [UNIT]    FOLDER/units holds the unit files; needs root
set -eu
here=$(cd "$(dirname "$0")/.." && pwd); d=$(realpath "$1"); unit=${2:-default.target}
mkdir -p "$d/units" "$d/run" "$d/log"
systemctl reset-failed "bsys-$(basename "$d")" 2>/dev/null || true
systemd-run -q --unit "bsys-$(basename "$d")" -p Delegate=yes -p LimitNOFILE=65536 -p KillMode=control-group \
  -E SYSTEMD_UNIT_PATH="$d/units" -E BSYS_RUN="$d/run" -E BSYS_LOG="$d/log" "$here/out/init" "$here/out/bsys" manager "$unit"
for _ in $(seq 200); do [ -S "$d/run/control" ] && exit 0; sleep 0.01; done
echo "bsys did not start" >&2; journalctl -u "bsys-$(basename "$d")" -n 20 --no-pager >&2; exit 1
