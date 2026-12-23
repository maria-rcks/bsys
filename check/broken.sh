# Runs inside the test machine (check/vm.sh IMAGES bsys check/broken.sh). Breaks things on purpose.
# Every line that begins with "ok" or "BAD" is one answer.
is() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "BAD  $1: wanted '$3', got '$2'"; fi; }
unit() { cat > "/etc/systemd/system/$1"; }
state() { systemctl show -P ActiveState "$1"; }
manager() { pgrep -xf '/usr/lib/bsys/bsys manager'; }
echo "=== up $(cut -d' ' -f1 /proc/uptime)"

# An order that runs in a circle, all of it needed.
unit c1.service <<<$'[Unit]\nAfter=c3.service\nRequires=c2.service\n[Service]\nExecStart=/bin/sleep 1000'
unit c2.service <<<$'[Unit]\nAfter=c1.service\nRequires=c3.service\n[Service]\nExecStart=/bin/sleep 1000'
unit c3.service <<<$'[Unit]\nAfter=c2.service\n[Service]\nExecStart=/bin/sleep 1000'
systemctl daemon-reload
timeout 10 systemctl start c1.service; is "a circle does not hang" "$?" 0
is "a circle still starts" "$(state c1.service)" active

# Units that make no sense.
printf '[Service\nExecStart=/bin/true\n\0\xff\xfe=\n[Unit]\nAfter=%%%%%%\n' > /etc/systemd/system/junk.service
head -c 200000 /dev/urandom > /etc/systemd/system/noise.service
unit empty.service </dev/null
for u in junk noise empty; do
  timeout 5 systemctl start $u.service 2>/dev/null
  is "$u is refused" "$([ $? -ne 0 ] && echo yes)" yes
done
is "the rest still runs" "$(state ssh.service)" active

# The manager is killed while services run. Same processes after it, and it knows them.
pid=$(systemctl show -P MainPID nginx.service); m=$(manager); kill -9 "$m"; sleep 0.3
is "nginx survives a crash of the manager" "$(systemctl show -P MainPID nginx.service)" "$pid"
is "the kernel spares it, but no service" "$(cat /proc/$(manager)/oom_score_adj) $(systemctl restart cron.service; cat /proc/$(systemctl show -P MainPID cron.service)/oom_score_adj)" "-900 0"
is "another manager took over" "$([ -n "$(manager)" ] && [ "$(manager)" != "$m" ] && echo yes)" yes
kill -9 "$pid"; sleep 0.3
is "the new manager sees nginx die" "$(state nginx.service)" failed
systemctl start nginx.service; is "and starts it again" "$(state nginx.service)" active

# The log process too: services must not notice.
unit talk.service <<<$'[Service]\nExecStart=/bin/sh -c "i=0; while :; do echo line $$i; i=$$((i+1)); sleep 0.01; done"'
systemctl daemon-reload; systemctl start talk.service
for _ in 1 2; do sleep 0.3; pkill -9 -f '^bsys-log'; done; sleep 0.5
is "no service ends when the log is killed" "$(state talk.service)" active
systemctl stop talk.service; sleep 0.2
said=$(journalctl -u talk.service -o cat --no-pager | grep '^line')
n=$(wc -l <<<"$said"); last=$(tail -1 <<<"$said" | cut -d' ' -f2)
is "and no more than what was being read is lost ($n of $((last + 1)))" "$([ $((last + 1 - n)) -le 3 ] && echo yes)" yes

# One unit eats memory, another a processor. They are held, and the rest goes on.
printf 'x=[]\nwhile 1: x.append(bytearray(1<<20))\n' > /root/hog.py
unit hog.service <<<$'[Service]\nMemoryMax=100M\nMemorySwapMax=0\nExecStart=/usr/bin/python3 /root/hog.py'
unit spin.service <<<$'[Service]\nCPUQuota=20%\nExecStart=/bin/sh -c "while :; do :; done"'
systemctl daemon-reload; systemctl start hog.service spin.service
a=$(systemctl show -P CPUUsageNSec spin.service); sleep 2; b=$(systemctl show -P CPUUsageNSec spin.service)
is "one that eats memory is killed alone" "$(systemctl show -P Result hog.service)" oom-kill
p=$(((b - a) / 20000000))
is "one that spins gets its fifth of a processor ($p%)" "$([ $p -gt 14 ] && [ $p -lt 26 ] && echo yes)" yes
systemctl stop spin.service

# The clock jumps ten years ahead and back.
unit tick.timer <<<$'[Timer]\nOnActiveSec=1'
unit tick.service <<<$'[Service]\nType=oneshot\nExecStart=/bin/touch /run/ticked'
systemctl daemon-reload; systemctl start tick.timer; now=$(date +%s)
date -s "@$((now + 315360000))" >/dev/null; sleep 0.2; date -s "@$((now - 86400))" >/dev/null; sleep 1.5; date -s "@$((now + 2))" >/dev/null
is "a timer fires although the clock jumps" "$([ -e /run/ticked ] && echo yes)" yes
is "and nothing restarted" "$(systemctl show -P NRestarts ssh.service)" 0

# The disk is full, until the end.
dd if=/dev/zero of=/fill bs=1M 2>/dev/null; dd if=/dev/zero of=/fill2 bs=1k 2>/dev/null
is "the disk is full" "$(df --output=avail / | tail -1 | tr -d ' ')" 0
systemctl restart cron.service; is "services start on a full disk" "$(state cron.service)" active
timeout 10 systemctl start talk.service; sleep 0.5; is "also one that logs" "$(state talk.service)" active
systemctl stop talk.service

is "nothing else failed" "$(systemctl list-units --failed --plain --no-legend | awk '{print $1}' | sort | tr '\n' ' ')" "hog.service "
echo "=== end"; sleep 0.5; systemctl poweroff
