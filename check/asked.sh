# Runs inside the test machine (check/vm.sh IMAGES bsys check/asked.sh). Does bsys do what it is asked,
# or say that it doesn't? Limits as the kernel has them, options that change what a command does, and
# an end of the machine while services wait for each other in a circle.
is() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "BAD  $1: wanted '$3', got '$2'"; fi; }
unit() { cat > "/etc/systemd/system/$1"; }
of() { cat "/sys/fs/cgroup/$1" 2>&1; }
ram=$(awk '/^MemTotal/ {print $2 * 1024}' /proc/meminfo); page() { echo $(($1 / 4096 * 4096)); }
most=$(cat /proc/sys/kernel/threads-max); [ "$most" -le "$(cat /proc/sys/kernel/pid_max)" ] || most=$(cat /proc/sys/kernel/pid_max)
S=system.slice

# Limits. Each unit says one thing.
n=0; try() { n=$((n + 1)); printf '[Service]\n%s\nExecStart=/bin/sleep 1000\n' "$1" > /etc/systemd/system/l$n.service; }
try MemoryMax=50%; try MemoryHigh=80%; try TasksMax=1%; try MemoryMax=512M; try TasksMax=infinity; try "AllowedCPUs=0-1 3"; try "IOReadBandwidthMax=/ 5M"; try IOWriteIOPSMax=/dev/vda\ 100; try "Slice=capped.slice"
unit capped.slice <<<$'[Slice]\nMemoryMax=64M\nTasksMax=10\nCPUWeight=50'
systemctl daemon-reload; for i in $(seq $n); do systemctl start l$i; done
is "half of the memory" "$(of $S/l1.service/memory.max) $(systemctl is-active l1)" "$(page $((ram / 2))) active"
is "80 % as the soft limit" "$(of $S/l2.service/memory.high)" "$(page $((ram / 100 * 80 + ram % 100 * 80 / 100)))"
is "1 % of all tasks" "$(of $S/l3.service/pids.max)" $((most / 100 + 0))
is "a plain number" "$(of $S/l4.service/memory.max)" 536870912
is "no limit when asked for none" "$(of $S/l5.service/pids.max)" max
is "without a word, 15 % of all tasks" "$(of $S/l4.service/pids.max)" $((most * 15 / 100))
is "only some processors" "$(of $S/l6.service/cpuset.cpus)" "0-1,3"
is "slow reading" "$(of $S/l7.service/io.max | grep -c 'rbps=5000000 ')" 1
is "few writes" "$(of $S/l8.service/io.max | grep -c 'wiops=100')" 1
is "a slice has its own limits" "$(of capped.slice/memory.max) $(of capped.slice/pids.max) $(of capped.slice/cpu.weight)" "67108864 10 50"
is "and holds its services to them" "$(systemctl show -P ControlGroup l9)" /capped.slice/l9.service
is "show says the same" "$(systemctl show -P MemoryMax l1) $(systemctl show -P TasksMax l5)" "$(page $((ram / 2))) infinity"
su dev -s /bin/sh -c true; sleep 0.3
is "a user has a third of all tasks" "$(of user.slice/user-1000.slice/pids.max)" $((most / 100 * 33 + most % 100 * 33 / 100))
unit capped.slice <<<$'[Slice]\nMemoryMax=128M'; printf '[Service]\nMemoryMax=256M\nExecStart=/bin/sleep 1000\n' > /etc/systemd/system/l4.service; systemctl daemon-reload
is "new limits count at once" "$(of capped.slice/memory.max) $(of capped.slice/pids.max) $(of $S/l4.service/memory.max)" "134217728 max 268435456"
printf '[Service]\nIOReadBandwidthMax=/proc 5M\nExecStart=/bin/sleep 1000\n' > /etc/systemd/system/odd.service; systemctl daemon-reload; systemctl start odd; sleep 0.3
is "it says so when the kernel takes no limit" "$(journalctl -u odd --no-pager | grep -c 'Not limited as asked.*/proc')" 1
printf '[Service]\nPAMName=login\nExecStart=/bin/sleep 1000\n' > /etc/systemd/system/pam.service; systemctl daemon-reload; systemctl start pam; sleep 0.3
is "what bsys doesn't apply is in the log" "$(journalctl -u pam --no-pager | grep -c "bsys doesn't apply: PAMName")" 1

# A service that ends at once is gone before the log has opened its new pipe. Until January 1, 2027 one in ten lost its reason.
for i in $(seq 200); do printf '[Service]\nType=oneshot\nAppArmorProfile=nope\nExecStart=/bin/true\n' > /etc/systemd/system/short$i.service; done; systemctl daemon-reload
for i in $(seq 200); do systemctl start short$i 2>/dev/null; done; sleep 0.5; is "why a service didn't start is in the log, each time" "$(journalctl -o cat --no-pager | grep -c "^bsys: Not started, because AppArmorProfile=")" 200

# Scripts count lines, so a unit that doesn't exist keeps its place.
is "answers come in the order asked for" "$(systemctl is-active nobody.service cron nothing.mount l1 | tr '\n' ' ')$(systemctl show -P Id nobody.service cron nothing.mount l1 | tr -s '\n' ' ')" "inactive active inactive active nobody.service cron.service nothing.mount l1.service "
codes() { for l in "nobody" "nobody nothing.mount" "nobody l4" "l4 nobody" "cron nobody"; do systemctl $1 $l > /dev/null 2>&1; printf '%s ' $?; done; }; systemctl stop l4
is "and the exit code tells unknown from stopped" "$(codes is-active)$(codes is-failed)$(codes status)" "4 4 3 3 0 4 4 1 1 1 4 4 4 3 4 "

is "the manager goes first, its services as usual" "$(ps -o ni= -p "$(pgrep -xf '/usr/lib/bsys/bsys manager')" | tr -d ' ') $(ps -o ni= -p "$(systemctl show -P MainPID l1)" | tr -d ' ') $(ps -o ni= -p "$(pgrep -of ^bsys-log)" | tr -d ' ')" "-20 0 0"

# What system.conf and its folders say for all services.
mkdir -p /etc/systemd/system.conf.d; printf '[Manager]\nDefaultLimitNOFILE=4096:8192\nDefaultTasksMax=123\nDefaultTimeoutStopSec=17\nDefaultTimeoutStartSec=18\nDefaultRestartSec=3\nDefaultEnvironment=KIND=usual\n' > /etc/systemd/system.conf.d/50-t.conf
unit u1.service <<<$'[Service]\nExecStart=/bin/sleep 1000'; unit u2.service <<<$'[Service]\nExecStart=/bin/sleep 1000\nLimitNOFILE=99\nTasksMax=7\nTimeoutStopSec=5\nEnvironment=KIND=own'; unit u3.service <<<$'[Service]\nType=oneshot\nExecStart=/bin/true'; systemctl daemon-reload; systemctl start u1 u2
said() { local p=$(systemctl show -P MainPID $1); echo "$(awk '/^Max open files/ {print $4 "-" $5}' /proc/$p/limits) $(of $S/$1.service/pids.max) $(systemctl show -P TimeoutStopUSec $1) $(tr '\0' '\n' < /proc/$p/environ | grep ^KIND)"; }
is "defaults for all services" "$(said u1) $(systemctl show -P TimeoutStartUSec u1)" "4096-8192 123 17s KIND=usual 18s"
is "a unit's own word counts more" "$(said u2)" "99-99 7 5s KIND=own"
is "a service that runs once may take its time" "$(systemctl show -P TimeoutStartUSec u3)" infinity
rm /etc/systemd/system.conf.d/50-t.conf; systemctl daemon-reload; systemctl restart u1
is "and they go away again" "$(said u1 | cut -d' ' -f2,3)" "$((most * 15 / 100)) 1min"

# Options.
up() { [ ! -e /run/bsys/ending ] && echo up; }
systemctl --dry-run poweroff; is "--dry-run ends nothing" "$? $(sleep 1; up)" "0 up"
systemctl --dry-run start cron 2>/dev/null; is "and is refused elsewhere" $? 1
systemctl --when=+10min reboot; is "--when=+10min waits" "$? $(sleep 1; up)" "0 up"
is "and shows its plan" "$(systemctl --when=show reboot | grep -c 'Planned: reboot at')" 1
kill -9 "$(pgrep -xf '/usr/lib/bsys/bsys manager')"; sleep 0.5; is "which the next manager knows too" "$(systemctl --when=show reboot | grep -c 'Planned: reboot at')" 1
systemctl --when=cancel reboot; is "and can be cancelled" "$(systemctl --when=show reboot)" "No shutdown is planned."
systemctl --when=nonsense reboot 2>/dev/null; is "no plan without a time" "$? $(up)" "1 up"
s=$(date +%s%N); shutdown -r +5 >/dev/null; is "shutdown +5 comes back at once" "$([ $((($(date +%s%N) - s) / 1000000)) -lt 1000 ] && echo yes) $(shutdown --show | grep -c 'Planned: reboot')" "yes 1"
shutdown -c; is "shutdown -c cancels" "$(shutdown --show)" "No shutdown is planned."
for w in "reboot --help" "poweroff --nonsense" "reboot now" "shutdown -k now" "systemctl --firmware-setup reboot" "systemctl --job-mode=isolate start cron" "systemctl reboot now" "systemctl --message=x poweroff"; do $w >/dev/null 2>&1; r=$?; sleep 0.2; is "'$w' ends nothing" "$r $(up)" "$([ "$w" = "reboot --help" ] && echo 0 || echo 1) up"; done
unit two.service <<<$'[Service]\nExecStart=/bin/sleep 2'; unit bad.service <<<$'[Service]\nExecStart=/bin/sh -c "sleep 1; exit 3"'; systemctl daemon-reload
s=$(date +%s%N); systemctl start --wait two; is "--wait waits for the end" "$? $([ $((($(date +%s%N) - s) / 1000000)) -ge 1900 ] && echo yes)" "0 yes"
systemctl start --wait bad; is "and says when it failed" $? 1

# Patterns. One line for each kind of thing that a pattern can say.
for l in "needle-7f3a found" "needle-XYZ not hex" "colour red" "color blue" "GET /api/7 200 12ms" "GET /api/8 500 3ms" "tail end"; do logger -t pat "$l"; done; sleep 0.5
g() { journalctl -t pat -o cat --no-pager -q "$@" | tr '\n' ';'; }
is "a class and a count" "$(g -g 'needle-[0-9a-f]{4}')" "needle-7f3a found;"
is "one that may be missing" "$(g -g 'colou?r')" "colour red;color blue;"
is "either of two" "$(g -g '(red|end)$')" "colour red;tail end;"
is "numbers and a start" "$(g -g '^GET .* 5\d\d ')" "GET /api/8 500 3ms;"
is "small letters find both sizes, a large one only itself" "$(g -g 'needle-x.z')$(g -g 'NEEDLE-x.z')" "needle-XYZ not hex;"
is "what must not follow" "$(g -g 'needle-(?!7)')" "needle-XYZ not hex;"
is "a dot by itself" "$(g -g 'api/7.200')$(g -g 'api/7\.200')" "GET /api/7 200 12ms;"
journalctl -g 'needle-[' >/dev/null 2>&1; is "a broken pattern is refused" $? 1

# Three that wait for each other, and a reload in between.
unit c1.service <<<$'[Unit]\nAfter=c3.service\nRequires=c2.service\n[Service]\nExecStart=/bin/sleep 1000'
unit c2.service <<<$'[Unit]\nAfter=c1.service\nRequires=c3.service\n[Service]\nExecStart=/bin/sleep 1000'
unit c3.service <<<$'[Unit]\nAfter=c2.service\n[Service]\nExecStart=/bin/sleep 1000'
systemctl daemon-reload; timeout 10 systemctl start c1; systemctl daemon-reload
is "all three run" "$(systemctl is-active c1 c2 c3 | tr '\n' ' ')" "active active active "
s=$(date +%s%N); timeout 30 systemctl stop c1 c2 c3; is "and stop" "$([ $((($(date +%s%N) - s) / 1000000)) -lt 3000 ] && echo yes)" yes
timeout 10 systemctl start c1; systemctl daemon-reload
echo "=== end"; echo "power off asked at $(cut -d' ' -f1 /proc/uptime)"; sleep 0.3; shutdown now
