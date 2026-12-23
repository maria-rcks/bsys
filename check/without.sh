#!/bin/bash
# Does bsys start services where parts of Linux are missing? As process 1 of small containers.
# usage: sudo check/without.sh BUSYBOX      a static busybox. Ten seconds, for a throwaway machine.
set -eu
cd "$(dirname "$0")/.."; bb=$1; w=$(mktemp -d /tmp/bsys-without.XXXXXX)
trap 'rm -rf "$w"' EXIT
is() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "BAD  $1: wanted '$3', got '$2'"; fi; }
cc -O2 -static -o "$w/without" check/without.c
put() { mkdir -p "$(dirname "$1")"; printf "$2" > "$1"; }

root() { # NAME : a system with a few services
  local r=$w/$1 u=$w/$1/etc/systemd/system n
  mkdir -p "$r"/{bin,proc,sys,dev,run,tmp,etc,var/log,usr/lib/bsys} "$u/multi-user.target.wants"
  cp "$bb" "$r/bin/busybox"; for n in sh sleep echo cat; do ln -s busybox "$r/bin/$n"; done
  cp out/init out/bsys "$r/usr/lib/bsys/"; cp "$w/without" "$r/bin/"
  printf 'root:x:0:0::/:/bin/sh\n' > "$r/etc/passwd"; printf 'root:x:0:\n' > "$r/etc/group"
  for n in sysinit basic shutdown multi-user; do put "$u/$n.target" "[Unit]\nDefaultDependencies=no\n"; done
  ln -s multi-user.target "$u/default.target"
  put "$u/long.service" '[Service]\nExecStart=/bin/sleep 1000\n'
  put "$u/once.service" '[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=/bin/sh -c "echo was here > /tmp/once"\n'
  # Later than the log's own start, and more than a pipe holds.
  put "$u/much.service" '[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=/bin/sh -c "sleep 1; i=0; while [ $$i -lt 3000 ]; do echo line $$i of a service that says a lot; i=$$((i + 1)); done"\n'
  put "$u/lost.service" '[Unit]\nRequires=nowhere.service\n[Service]\nExecStart=/bin/sleep 1000\n'
  put "$u/after-lost.service" '[Unit]\nRequires=lost.service\n[Service]\nExecStart=/bin/sleep 1000\n'
  # It fails again and again.
  put "$u/bad.service" '[Unit]\nStartLimitIntervalSec=0\n[Service]\nExecStart=/bin/sh -c "exit 3"\nRestart=always\nRestartSec=300ms\n'
  for n in long once much lost after-lost bad; do ln -s "../$n.service" "$u/multi-user.target.wants/"; done
}
inside() { local r=$1; shift; nsenter -t "$(cat "$r/pid")" -a chroot "$r" "$@" 2>&1; }
ctl() { local r=$1; shift; inside "$r" /usr/lib/bsys/bsys systemctl "$@"; }

look() { # NAME : what must be the same everywhere
  local r=$w/$1
  is "$1: a service runs" "$(ctl "$r" is-active long.service)" active
  is "$1: and one that ends by itself did its work" "$(cat "$r/tmp/once" 2>&1)" "was here"
  is "$1: nobody waits for a full pipe" "$(ctl "$r" is-active much.service)" active
  ctl "$r" restart long.service >/dev/null; is "$1: it can be started again" "$(ctl "$r" is-active long.service)" active
  ctl "$r" stop long.service >/dev/null; is "$1: and stopped" "$(ctl "$r" is-active long.service)" inactive
  is "$1: what needs something that isn't there stays off" "$(ctl "$r" is-active lost.service after-lost.service | tr '\n' ' ')" "inactive inactive "
  is "$1: and the log says why" "$(inside "$r" /usr/lib/bsys/bsys journalctl -u lost -p 4 --no-pager | grep -c 'Not started: Unit nowhere.service not found')" 1
  is "$1: it also has every failure of a service that goes on failing" "$([ "$(inside "$r" /usr/lib/bsys/bsys journalctl -u bad -p 4 --no-pager | grep -c "Failed with result")" -gt 3 ] && echo yes)" yes
  is "$1: also when asked for by name" "$(ctl "$r" start lost.service | grep -c 'nowhere.service not found')" 1
}
spent() { awk '/^usage_usec/ {print $2}' /sys/fs/cgroup/bsys-without-"$1"/cpu.stat; }
quiet() { local a b; a=$(spent "$1"); sleep 2; b=$(spent "$1"); is "$1: at rest it takes next to no time ($(((b - a) / 2000)) ms in a second)" "$([ $((b - a)) -lt 200000 ] && echo yes)" yes; }
start() { # NAME WORDS... : runs WORDS as process 1 of new namespaces, in a group of its own
  local r=$w/$1 g=/sys/fs/cgroup/bsys-without-$1; shift
  mkdir "$g"; mount --bind "$r" "$r"
  (echo $BASHPID > "$g/cgroup.procs"; exec unshare --mount --pid --cgroup --uts --net --ipc --fork --mount-proc="$r/proc" "$@" > "$r/console" 2>&1 < /dev/null) &
  for _ in $(seq 40); do sleep 0.05; pgrep -P $! > "$r/pid" && break; done
  sleep 3.5
}
end() { # NAME
  kill -KILL "$(cat "$w/$1/pid")" 2>/dev/null || true; sleep 0.3
  find /sys/fs/cgroup/bsys-without-"$1" -depth -type d -exec rmdir {} + 2>/dev/null || true; umount -l "$w/$1" || true
}

one() { # a container whose top group is a group like any other
  root own-groups; start own-groups chroot "$w/own-groups" /usr/lib/bsys/init
  look own-groups
  is "own-groups: each service has a group" "$(ctl "$w/own-groups" show long.service once.service much.service -p ControlGroup | grep -c '/system.slice/.*service')" 2
  is "own-groups: all of the output is kept" "$(inside "$w/own-groups" /usr/lib/bsys/bsys journalctl -u much --no-pager -o cat | grep -c 'says a lot')" 3000
  is "own-groups: nothing is said to be missing" "$(grep -c 'goes without' "$w/own-groups/console")" 0
  end own-groups
}
two() { # no inotify, but the rest
  root no-inotify; start no-inotify chroot "$w/no-inotify" /bin/without 253,254,294 /usr/lib/bsys/init
  look no-inotify
  is "no-inotify: all of the output is kept" "$(inside "$w/no-inotify" /usr/lib/bsys/bsys journalctl -u much --no-pager -o cat | grep -c 'says a lot')" 3000
  is "no-inotify: it says so once" "$(grep -c 'goes without inotify' "$w/no-inotify/console")" 1
  end no-inotify
}
three() { # as on a young kernel: no /sys, control groups, inotify or named pipes. Without the right to mount, both folders stay empty.
  root little; local r=$w/little; mknod -m 666 "$r/dev/null" c 1 3; mknod -m 666 "$r/dev/urandom" c 1 9
  start little setpriv --bounding-set -sys_admin --inh-caps -sys_admin chroot "$r" /bin/without 253,254,294,300,434,250,pipes /usr/lib/bsys/init
  look little
  is "little: it says once what is missing" "$(grep -c 'goes without /sys .*control groups .*inotify .*named pipes ' "$r/console")" 1
  is "little: and nothing on the console but that and one line for each unit in trouble" "$(grep -vcE 'goes without|lost.service: Not started' "$r/console") $(grep -c 'bad.service: ' "$r/console")" "1 1"
  quiet little
  end little
}
four() { # no way to hear signals: rt_sigtimedwait, signalfd and signalfd4
  root no-signals; local r=$w/no-signals
  start no-signals chroot "$r" /bin/without 128,282,289 /usr/lib/bsys/init
  look no-signals
  is "no-signals: all of the output is kept" "$(inside "$r" /usr/lib/bsys/bsys journalctl -u much --no-pager -o cat | grep -c 'says a lot')" 3000
  is "no-signals: each part says it once" "$(grep -c 'no rt_sigtimedwait\|goes without signalfd' "$r/console")" 2
  quiet no-signals
  end no-signals
}
five() { # no epoll, and no way to go on
  root no-epoll; local r=$w/no-epoll
  start no-epoll chroot "$r" /bin/without 213,291 /usr/lib/bsys/init
  is "no-epoll: it says so once and stops trying" "$(grep -c 'has no epoll' "$r/console") $(grep -c 'nothing is started' "$r/console") $(wc -l < "$r/console")" "1 1 2"
  is "no-epoll: process 1 stays" "$(kill -0 "$(cat "$r/pid")" 2>&1 && echo yes)" yes
  quiet no-epoll
  end no-epoll
}
six() { # as before Linux 5.7, and in some containers: no clone3
  root no-clone3; start no-clone3 chroot "$w/no-clone3" /bin/without 435 /usr/lib/bsys/init
  look no-clone3
  is "no-clone3: each service has a group" "$(ctl "$w/no-clone3" show once.service much.service -p ControlGroup | grep -c '/system.slice/.*service')" 2
  ctl "$w/no-clone3" start long.service; is "no-clone3: and is in it" "$(inside "$w/no-clone3" /bin/busybox cat /proc/"$(ctl "$w/no-clone3" show long.service -p MainPID | cut -d= -f2)"/cgroup | grep -c '/system.slice/long.service')" 1
  is "no-clone3: nothing is said to be missing" "$(grep -c . "$w/no-clone3/console")" 0
  end no-clone3
}
for t in one two three four five six; do ($t > "$w/$t.out" 2>&1 || echo "BAD  $t ended early" >> "$w/$t.out") & done; wait
cat "$w"/{one,two,three,four,five,six}.out
for n in own-groups no-inotify little no-signals no-epoll no-clone3; do echo "-- console of $n"; head -c 1200 "$w/$n/console" 2>/dev/null; done
! grep -q '^BAD' "$w"/*.out
