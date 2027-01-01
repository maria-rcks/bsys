#!/bin/bash
# Every check that needs a machine, side by side.
# usage: check/all.sh IMAGES      after check/vm-images.sh; ends with a line for each check
# VM_KERNEL=FILE check/all.sh IMAGES [ARCHIVE] runs on that kernel what makes sense without a start disk, modules and
# /sys/kernel, then check/escape.py, and with ARCHIVE from check/archive.py every service of Debian's packages.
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
[ -n "${VM_KERNEL:-}" ] || for c in repair watchdog; do check/$c.sh "$img" > "$w/$c" 2>&1; echo "=== end" >> "$w/$c"; done
# The kernel hurries while the machine starts (/sys/kernel/rcu_expedited). That ends with the start, also when the
# manager is killed in the middle of it, and what the kernel's own line says is left alone.
own=$(mktemp -d); trap 'rm -rf "$own"' EXIT
cat > "$own/hurry.sh" <<'S'
echo; is() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "BAD  $1: wanted '$3', got '$2'"; fi; }
r=/sys/kernel/rcu_expedited; at=$(cat $r); over() { for i in $(seq 75); do [ -e /run/bsys/settled ] && break; sleep 0.2; done; sleep 0.5; echo "$(cat $r)$(ls /run/bsys/hurry 2>/dev/null)"; }
if grep -q rcu_expedited=1 /proc/cmdline; then is "what the kernel's line says stays" "$(over)" 1
else is "the kernel hurries during the start" "$at" 1; for k in 1 2 3; do kill -9 "$(pgrep -xf '/usr/lib/bsys/bsys manager')"; sleep 0.15; done; is "and not after it, with the manager killed three times" "$(over)" 0; fi
for m in "/run nosuid nodev noexec size=" "/proc nosuid nodev noexec" "/sys nosuid nodev noexec" "/dev nosuid" "/dev/shm nosuid nodev" "/tmp nosuid nodev"; do
  set -- $m; o=,$(awk -v d="$1" '$2 == d { o = $4 } END { print o }' /proc/self/mounts); d=$1; shift; left=; for w; do case $o in *,$w*) ;; *) left="$left $w";; esac; done; is "$d is mounted as strictly as in Debian" "$left" ""; done
is "the disk reads ahead as before" "$(cat /sys/block/vda/queue/read_ahead_kb)" 128
echo "=== end"; systemctl poweroff
S
if [ -z "${VM_KERNEL:-}" ]; then
  check/vm.sh "$img" bsys "$own/hurry.sh" 60 quiet > "$w/hurry" 2>&1 & check/vm.sh "$img" bsys "$own/hurry.sh" 60 "quiet rcupdate.rcu_expedited=1" > "$w/hurry-kept" 2>&1 & wait
fi
for f in "$w"/*; do count "$f" "$(basename "$f")"; done
check/power.sh "$img" 8 | tee "$w/power"; [ "$(grep -c 'LEFT active active active' "$w/power")" = 8 ] || bad=1
if [ -n "${VM_KERNEL:-}" ]; then
  python3 check/escape.py "$img" || bad=1
  [ -z "${2:-}" ] || python3 check/archive_units.py "$img" "$2" --start || bad=1
fi
echo "consoles in $w"
[ $bad = 0 ] && echo "all of it passed" || { echo "SOMETHING IS WRONG, see above"; exit 1; }
