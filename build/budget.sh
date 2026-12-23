#!/bin/bash
# Does bsys stay within the sizes that DESIGN.md allows? The build ends with this, and fails if not.
# Memory is that of process 1, the manager, the log and the keeper with 20 services, 3 s after the start.
set -eu
cd "$(dirname "$0")/.."
limit() { sed -n "s/^| $1 *| \([0-9]*\) KB.*/\1/p" DESIGN.md; }
bad=0
holds() { # NAME KB
  local max; max=$(limit "$1"); [ -n "$max" ] || { echo "DESIGN.md has no budget for '$1'"; exit 1; }
  printf '%-22s %5d KB of %5d\n' "$1" "$2" "$max"; [ "$2" -le "$max" ] || { echo "   over the budget"; bad=1; }
}
holds "the program" $(($(stat -c %s out/bsys) / 1024))
holds "process 1 on disk" $(($(stat -c %s out/init) / 1024))
holds "the module for PAM" $(($(stat -c %s out/pam_bsys.so) / 1024))
w=$(mktemp -d); trap 'rm -rf "$w"' EXIT; mkdir "$w/units" "$w/log"
for i in $(seq 0 19); do printf '[Service]\nExecStart=/bin/sleep 60\n' > "$w/units/a$i.service"; done
printf '[Unit]\nWants=%s\n' "$(seq -f 'a%g.service' -s ' ' 0 19)" > "$w/units/a.target"
for t in sysinit basic shutdown; do printf '[Unit]\nDefaultDependencies=no\n' > "$w/units/$t.target"; done
BSYS_RUN="$w/run" BSYS_LOG="$w/log" SYSTEMD_UNIT_PATH="$w/units" out/init out/bsys manager a.target >/dev/null 2>&1 & p=$!
sleep 3
own=0; all=0; n=0
children() { local f; for f in /proc/[0-9]*/stat; do awk -v p="$1" '{sub(/^.*\) /, ""); if ($2 == p) {split(FILENAME, n, "/"); print n[3]}}' "$f" 2>/dev/null; done; }
for q in $p $(children $p); do
  [ "$(readlink /proc/$q/exe)" = "$(realpath out/bsys)" ] || [ $q = $p ] || continue
  a=$(awk '/^Pss_Anon:/ {print $2}' /proc/$q/smaps_rollup); t=$(awk '/^Pss:/ {print $2}' /proc/$q/smaps_rollup); own=$((own + a)); all=$((all + t)); n=$((n + 1))
done
kill -TERM $p; wait $p 2>/dev/null || true
[ $n -ge 3 ] || { echo "only $n processes of bsys were there"; exit 1; }
holds "memory of its own" $own
holds "memory with its code" $all
exit $bad
