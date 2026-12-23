#!/bin/bash
# Every check that needs a machine, side by side.
# usage: check/all.sh IMAGES      after check/vm-images.sh; ends with a line for each check
set -u
cd "$(dirname "$0")/.."; img=$1; w=$(mktemp -d /tmp/bsys-all.XXXXXX)
count() { echo "$2: $(grep -ac '^\(.*login: \)\?ok  ' "$1") ok, $(grep -ac 'BAD ' "$1") bad$(grep -aq '=== end' "$1" || echo ', NOT FINISHED')"; grep -a 'BAD ' "$1" | cut -c1-200; }
run() { check/vm.sh "$img" bsys "check/$1.sh" "${2:-60}" "quiet ${3:-}" > "$w/$4" 2>&1; }
run broken 120 "" broken & run asked 120 "" asked & run paths 90 "" paths & run logins 60 "" logins & run unsafe 40 "" unsafe &
for p in redis-server:redis-server.service memcached:memcached.service at:atd.service postgresql-common:postgresql.service mariadb-server:mariadb.service haproxy:haproxy.service; do run packages 80 "pkg=$p" "package-${p%%:*}" & done
wait
for f in "$w"/*; do count "$f" "$(basename "$f")"; done
check/power.sh "$img" 8
echo "consoles in $w"
