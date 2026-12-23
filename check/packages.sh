# Runs inside the test machine (check/vm.sh IMAGES bsys check/packages.sh 90). Debian's own packages
# with services come, are configured again, and go, by apt, with their own maintainer scripts.
is() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "BAD  $1: wanted '$3', got '$2'"; fi; }
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq || echo "BAD  no package lists"
try() { # PACKAGE UNIT
  apt-get install -y -qq "$1" >"/tmp/$1.txt" 2>&1; is "$1 installs" "$?" 0
  sleep 1
  is "$1: $2 runs" "$(systemctl is-active "$2")" active
  is "$1: $2 starts at boot" "$(systemctl is-enabled "$2")" enabled
  before=$(systemctl show -P MainPID "$2")
  apt-get install -y -qq --reinstall "$1" >>"/tmp/$1.txt" 2>&1; is "$1 installs again" "$?" 0
  sleep 1
  is "$1: $2 runs after that" "$(systemctl is-active "$2")" active
  [ "$before" = 0 ] || echo "     $2 was process $before, is $(systemctl show -P MainPID "$2")"
  apt-get remove -y -qq "$1" >>"/tmp/$1.txt" 2>&1; is "$1 goes away" "$?" 0
  is "$1: $2 is gone" "$(systemctl is-active "$2")" inactive
  grep -iE 'failed|error|warning: |not support|unknown|invalid|bsys' "/tmp/$1.txt" | sort | uniq -c | head -5
}
try redis-server redis-server.service
try memcached memcached.service
try at atd.service
try postgresql-common postgresql.service
try mariadb-server mariadb.service
try haproxy haproxy.service
is "nothing failed" "$(systemctl list-units --failed --plain --no-legend | awk '{print $1}' | tr '\n' ' ')" ""
echo "=== end"; systemctl poweroff
