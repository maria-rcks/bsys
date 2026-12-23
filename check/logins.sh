# Runs inside the test machine (check/vm.sh IMAGES bsys check/logins.sh). Logins, their sessions, and
# what else needs the manager on D-Bus.
is() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "BAD  $1: wanted '$3', got '$2'"; fi; }
yes_if() { if "$@" >/dev/null 2>&1; then echo yes; else echo no; fi; }
ms() { local s; s=$(date +%s%N); "$@" >/dev/null 2>&1; echo $((($(date +%s%N) - s) / 1000000)); }
call() { dbus-send --system --print-reply --dest="$1" "$2" "$3" "${@:4}" 2>&1; }
sleep 1
is "the manager has its name on the bus" "$(call org.freedesktop.DBus / org.freedesktop.DBus.NameHasOwner string:org.freedesktop.systemd1 | grep -c true)" 1
t=$(ms timeout 20 su -s /bin/sh nobody -c true); is "su works at once ($t ms)" "$([ "$t" -lt 1500 ] && echo yes)" yes
mkdir -p /etc/environment.d /home/dev/.config/environment.d /etc/systemd/user.conf.d; printf 'COLOR=blue\nPLACE=${HOME}/here\n' > /etc/environment.d/50-a.conf; printf 'COLOR=${COLOR}-green\nNOTE="two words"\n' > /home/dev/.config/environment.d/60-b.conf; printf '[Manager]\nDefaultLimitNOFILE=2048:4096\n' > /etc/systemd/user.conf.d/50-t.conf; chown -R dev /home/dev/.config
mkdir -p /home/dev/.ssh; ssh-keygen -q -t ed25519 -N '' -f /root/k; cat /root/k.pub > /home/dev/.ssh/authorized_keys; chown -R dev /home/dev/.ssh
in_as() { timeout 25 ssh -i /root/k -o StrictHostKeyChecking=no -o LogLevel=ERROR dev@localhost "$@"; }
t=$(ms in_as true); is "ssh logs in ($t ms)" "$([ "$t" -lt 3000 ] && echo yes)" yes
is "with a session" "$(in_as 'echo ${XDG_SESSION_ID:+has}')" has
is "in a group of its own" "$(in_as 'cat /proc/self/cgroup' | grep -c 'user-1000.slice/session-.*scope')" 1
is "and a folder for the user" "$(in_as 'echo $XDG_RUNTIME_DIR; ls -d /run/user/1000' | tr '\n' ' ')" "/run/user/1000 /run/user/1000 "
is "through a module of our own" "$(readlink -f /usr/lib/x86_64-linux-gnu/security/pam_systemd.so; grep -c 'pam_systemd\|pam_bsys' /etc/pam.d/common-session)" "/usr/lib/x86_64-linux-gnu/security/pam_bsys.so
1"
is "and nothing that comes from systemd in sshd" "$(cat /proc/$(pgrep -o -x sshd)/maps | grep -c systemd)" 0
systemctl stop dbus.socket dbus.service 2>/dev/null; is "a login has its session without D-Bus" "$(in_as 'echo ${XDG_SESSION_ID:+has} $XDG_SESSION_TYPE $XDG_SESSION_CLASS')" "has tty user"; systemctl start dbus.socket dbus.service; sleep 1
in_as 'sleep 6' & sleep 1.5
of_dev() { loginctl list-sessions --no-legend --no-pager | grep ' dev ' | grep -vc manager; }
is "the user's own manager answers" "$(in_as 'systemctl --user is-system-running' | tail -1)" running
in_as 'mkdir -p ~/.config/systemd/user; printf "[Service]\nExecStart=/bin/sh -c \"echo mine; exec sleep 1000\"\n[Install]\nWantedBy=default.target\n" > ~/.config/systemd/user/mine.service; systemctl --user daemon-reload; systemctl --user enable --now mine.service' 2>/dev/null
is "and runs a service of the user" "$(in_as 'systemctl --user is-active mine.service')" active
sleep 0.3 # the login just before closes its session a few ms after it ends
p=$(in_as 'systemctl --user show -P MainPID mine.service'); is "with the variables and limits of environment.d and user.conf" "$(tr '\0' '\n' < /proc/$p/environ | grep -E '^(COLOR|PLACE|NOTE)=' | sort | tr '\n' ' ')$(awk '/^Max open files/ {print $4 "-" $5}' /proc/$p/limits)" "COLOR=blue-green NOTE=two words PLACE=/home/dev/here 2048-4096"
sleep 0.3
is "loginctl sees it" "$(of_dev)" 1
is "the user's own services run" "$(systemctl is-active user@1000.service)" active
wait; sleep 1; is "the session's unit ends with it" "$(systemctl list-units 'session-*' --plain --no-legend | grep -c running)" 0
is "and logind forgets the session" "$(of_dev)" 0
is "a service starts when somebody talks to it" "$(timeout 15 hostnamectl hostname 2>&1)" bsys-test
loginctl enable-linger dev; pkill -u dev sshd-session; sleep 12
is "with linger, the user's services stay" "$(systemctl is-active user@1000.service)" active
loginctl disable-linger dev; sleep 2; is "and without it they go" "$(systemctl is-active user@1000.service)" inactive
is "timedatectl answers" "$(timeout 15 timedatectl show -p Timezone 2>&1 | cut -d= -f1)" Timezone
stop='dbus-send --system --print-reply --dest=org.freedesktop.systemd1 /org/freedesktop/systemd1 org.freedesktop.systemd1.Manager.StopUnit string:nginx.service string:replace'
is "nobody else may stop services" "$(su -s /bin/sh nobody -c "$stop" 2>&1 | grep -ciE 'denied|authentication'; systemctl is-active nginx)" "1
active"
is "but root may" "$($stop | grep -c 'job/'; sleep 0.5; systemctl is-active nginx)" "1
inactive"
systemctl start nginx
is "a lock holds up a shutdown" "$(call org.freedesktop.login1 /org/freedesktop/login1 org.freedesktop.login1.Manager.ListInhibitors | grep -c array)" 1
pkill -9 -f '^bsys-bus'; sleep 1; t=$(ms timeout 20 su -s /bin/sh nobody -c true); is "su works after the bus part crashed ($t ms)" "$([ "$t" -lt 1500 ] && echo yes)" yes
logger -t sayit to-syslog; sleep 1.5; is "syslog gets messages" "$(grep -c 'sayit.*to-syslog' /var/log/syslog)" 1
is "nothing failed" "$(systemctl list-units --failed --plain --no-legend | awk '{print $1}' | tr '\n' ' ')" ""
journalctl -t bsys-bus -n 5 --no-pager -q; journalctl -b -p 3 --no-pager -q | tail -8 | cut -c1-200
echo "=== end"; sleep 0.5; systemctl poweroff
