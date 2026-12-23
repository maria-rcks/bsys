#!/bin/bash
# Every check that needs a machine, side by side.
# usage: check/all.sh IMAGES      after check/vm-images.sh; ends with a line for each check
set -u
cd "$(dirname "$0")/.."; img=$1; w=$(mktemp -d /tmp/bsys-all.XXXXXX)
bad=0
count() {
  local n b end=; n=$(grep -ac '^\(.*login: \)\?ok  ' "$1"); b=$(grep -ac 'BAD ' "$1"); grep -aq '=== end' "$1" || end=', NOT FINISHED'
  echo "$2: $n ok, $b bad$end"; grep -a 'BAD ' "$1" | cut -c1-200; [ "$b" = 0 ] && [ -z "$end" ] && [ "$n" -gt 0 ] || bad=1
}
# Each machine has four processors. More than the host can carry would only make them miss their time.
most=$(($(nproc) / 4 + 1))
run() { # CHECK SECONDS WORDS NAME
  while [ "$(jobs -rp | wc -l)" -ge $most ]; do sleep 0.3; done
  check/vm.sh "$img" bsys "check/$1.sh" "$2" "quiet $3" > "$w/$4" 2>&1 &
}
run broken 120 "" broken; run asked 120 "" asked; run tools 120 "" tools; run paths 90 "" paths; run logins 90 "" logins; run unsafe 60 "" unsafe
for p in redis-server:redis-server.service memcached:memcached.service at:atd.service postgresql-common:postgresql.service mariadb-server:mariadb.service haproxy:haproxy.service; do run packages 240 "pkg=$p" "package-${p%%:*}"; done
wait
for c in repair watchdog; do check/$c.sh "$img" > "$w/$c" 2>&1; echo "=== end" >> "$w/$c"; done
for f in "$w"/*; do count "$f" "$(basename "$f")"; done
check/power.sh "$img" 8 | tee "$w/power"; [ "$(grep -c 'LEFT active active active' "$w/power")" = 8 ] || bad=1
echo "consoles in $w"
[ $bad = 0 ] && echo "all of it passed" || { echo "SOMETHING IS WRONG, see above"; exit 1; }
