#!/bin/bash
# The machine's own watchdog. Is it fed while the manager runs, does it restart the machine when the
# manager hangs, and does it leave a machine alone that is meant to be off?
# usage: check/watchdog.sh IMAGES [debian]      IMAGES from check/vm-images.sh. A minute, for a throwaway machine.
set -u
cd "$(dirname "$0")/.."; img=$1; k=${2:-bsys}; w=$(mktemp -d /tmp/bsys-dog.XXXXXX); trap 'rm -rf "$w"' EXIT
is() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "BAD  $1: wanted '$3', got '$2'"; fi; }
# Debian keeps such drivers from loading by themselves.
printf 'mkdir -p /etc/systemd/system.conf.d; printf "[Manager]\\nRuntimeWatchdogSec=6\\nRebootWatchdogSec=2min\\n" > /etc/systemd/system.conf.d/50-dog.conf; echo i6300esb > /etc/modules-load.d/dog.conf; echo "=== end"; sleep 0.3; systemctl poweroff\n' > "$w/first"
VM_KEEP=$w/disk check/vm.sh "$img" "$k" "$w/first" 60 quiet > "$w/first.out" 2>&1
one() { printf '%s\n' "$2" > "$w/$1"; VM_BASE=$w/disk VM_MORE="-device i6300esb -action watchdog=reset" check/vm.sh "$img" "$k" "$w/$1" 60 quiet > "$w/$1.out" 2>&1; }
see='sleep 3; d=/sys/class/watchdog/watchdog0; echo "D|$(cat $d/state) $(cat $d/timeout)"; m=$(pgrep -xf "/usr/lib/bsys/bsys manager" || echo 1)'
one fed "$see; sleep 16; echo 'D|still here'; systemctl poweroff" &
one hung "$see; if [ \$m = 1 ]; then echo 'D|only bsys can be stopped like this'; else kill -STOP \$m; fi; sleep 25; echo 'D|nobody came'; systemctl poweroff --force" &
one again "$see; sleep 1; kill -9 \$m; sleep 14; echo \"D|back \$(pgrep -xf '/usr/lib/bsys/bsys manager' | wc -l)\"; systemctl reboot" & wait
said() { tr -d '\r' < "$w/$1.out" | grep -aoE 'D\|.*|reboot: (Power down|Restarting system)' | sed 's/^D|//' | tr '\n' ';'; }
is "it is fed" "$(said fed)" "active 6;still here;reboot: Power down;"
is "a manager that hangs leads to a restart" "$(said hung)" "active 6;"
is "a new manager goes on feeding it, and a restart works" "$(said again)" "active 6;back 1;reboot: Restarting system;"
