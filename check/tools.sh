# Runs inside the test machine (check/vm.sh IMAGES bsys|debian check/tools.sh). Do the small tools and
# the manager's door hold what they promise? Most of it is asked of systemd too, with the same answers.
is() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "BAD  $1: wanted '$3', got '$2'"; fi; }
bsys=$(pgrep -xf '/usr/lib/bsys/bsys manager' >/dev/null && echo yes)
s() { printf '[Unit]\n%b\n[Service]\n%b\nExecStart=/bin/sleep 1000\n' "$2" "$3" > /etc/systemd/system/$1.service; }

# An option's value may stand behind = or be the next word.
is "systemd-escape --template x" "$(systemd-escape --template ifup@.service ens3)|$(systemd-escape --template=ifup@.service ens3)" "ifup@ens3.service|ifup@ens3.service"
is "-p --suffix mount" "$(systemd-escape -p --suffix mount /mnt/a-b)" 'mnt-a\x2db.mount'
is "-up" "$(systemd-escape -up mnt-x)" /mnt/x
mkdir -p /mnt/r/etc /mnt/r/usr/lib; cp /etc/passwd /etc/group /mnt/r/etc/; : > /mnt/r/etc/machine-id
echo 'u vuser 7777 "v" /nonexistent' > /tmp/v.conf; systemd-sysusers --root /mnt/r /tmp/v.conf
is "sysusers --root changes only the other system" "$(grep -c ^vuser /mnt/r/etc/passwd) $(grep -c ^vuser /etc/passwd)" "1 0"
echo 'f /etc/v-made - - - -' > /mnt/r/t.conf; systemd-tmpfiles --root /mnt/r --create /mnt/r/t.conf >/dev/null 2>&1 || systemd-tmpfiles --root /mnt/r --create /t.conf
is "tmpfiles --root too" "$([ -e /mnt/r/etc/v-made ] && echo made) $([ -e /etc/v-made ] && echo MADE)" "made "
systemd-machine-id-setup --root /mnt/r >/dev/null 2>&1; is "machine-id-setup --root" "$(tr -d '\n' < /mnt/r/etc/machine-id | wc -c)" 32
p=$(cat /proc/sys/kernel/panic); printf 'kernel.panic = 77\nvm.swappiness = 33\n' > /tmp/s.conf; /usr/lib/systemd/systemd-sysctl --prefix /vm /tmp/s.conf
is "sysctl --prefix" "$(cat /proc/sys/vm/swappiness) $(cat /proc/sys/kernel/panic)" "33 $p"
for t in systemd-escape systemd-sysusers systemd-tmpfiles systemd-machine-id-setup; do $t --no-such-thing x >/dev/null 2>&1; is "$t refuses what it doesn't know" "$([ $? -ne 0 ] && echo yes)" yes; done
for v in "stop cron" "restart cron" "kill cron" "start cron" "poweroff"; do timeout 5 systemctl --root=/mnt/r $v >/dev/null 2>&1; r=$?; is "systemctl --root $v touches nothing here" "$([ $r -ne 0 ] && echo refused) $(systemctl is-active cron)" "refused active"; done

# Offline listings group by type, then compare names without regard to case.
units=/mnt/r/usr/lib/systemd/system
mkdir -p "$units"
for name in a.timer Zulu.service beta.service; do printf '[Unit]\nDescription=test\n' > "$units/$name"; done
ln -s beta.service "$units/Alias.service"
is "unit file order" "$(systemctl --root=/mnt/r list-unit-files --plain --no-legend | awk '{print $1}' | xargs)" "Alias.service beta.service Zulu.service a.timer"
is "filtered unit file order in json" "$(systemctl --root=/mnt/r list-unit-files --state=static -o json | grep -o '"unit_file":"[^"]*"' | cut -d '"' -f4 | xargs)" "beta.service Zulu.service a.timer"

printf '[Install]\nWantedBy=multi-user.target\n' > "$units/install.service"
is "missing presets are null in json" "$(systemctl --root=/mnt/r list-unit-files -o json Alias.service beta.service install.service | grep -o '"preset":[^,}]*' | cut -d : -f2 | paste -sd " " -)" 'null null "enabled"'
is "missing presets stay dashes in text" "$(systemctl --root=/mnt/r list-unit-files --no-legend beta.service | awk '{print $3}')" "-"

mkdir -p /mnt/r/etc/systemd/system-preset /mnt/r/run/systemd/system
printf 'disable empty.service\nenable link.service\n' > /mnt/r/etc/systemd/system-preset/00-test.preset
ln -s /dev/null "$units/link.service"
: > /mnt/r/run/systemd/system/empty.service
is "masked units keep their presets" "$(systemctl --root=/mnt/r list-unit-files --no-legend --state=masked,masked-runtime | xargs)" "empty.service masked-runtime disabled link.service masked enabled"
is "masked presets in json" "$(systemctl --root=/mnt/r list-unit-files -o json empty.service link.service | grep -o '"preset":[^,}]*' | cut -d : -f2 | paste -sd " " -)" '"disabled" "enabled"'

mkdir -p /mnt/r/opt /mnt/r/etc/systemd/system /mnt/r/run/systemd/system/multi-user.target.wants
for name in external.service relative.service active.service; do cp "$units/install.service" "/mnt/r/opt/$name"; done
ln -s /opt/external.service /mnt/r/etc/systemd/system/external.service
ln -s ../../../opt/relative.service /mnt/r/run/systemd/system/relative.service
ln -s /opt/active.service /mnt/r/run/systemd/system/active.service
ln -s /opt/active.service /mnt/r/run/systemd/system/multi-user.target.wants/active.service
echo 'disable relative.service' >> /mnt/r/etc/systemd/system-preset/00-test.preset
is "external links and enablement" "$(systemctl --root=/mnt/r list-unit-files --no-legend external.service relative.service active.service | xargs)" "active.service enabled-runtime enabled external.service linked enabled relative.service linked-runtime disabled"
is "linked presets in json" "$(systemctl --root=/mnt/r list-unit-files --state=linked,linked-runtime -o json | grep -o '"preset":[^,}]*' | cut -d : -f2 | paste -sd " " -)" '"enabled" "disabled"'

# The same offline tree must report the same states and presets under any host prefix.
: > /mnt/r/etc/systemd/system/permanent.service
expected=$(systemctl --root=/mnt/r list-unit-files --no-legend)
for prefix in generator transient run usr etc; do
    mkdir -p "/mnt/check/$prefix"
    ln -s ../../r "/mnt/check/$prefix/root"
    is "unit file states under $prefix" "$(systemctl --root="/mnt/check/$prefix/root" list-unit-files --no-legend)" "$expected"
done

# Only symlinks enable units, even if their targets are missing.
wants=/mnt/r/etc/systemd/system/multi-user.target.wants
requires=/mnt/r/run/systemd/system/multi-user.target.requires
mkdir -p "$wants" "$requires/folder.service"
for name in folder.service dangling.service; do cp "$units/install.service" "$units/$name"; done
cp "$units/install.service" "$wants/install.service"
ln -s /missing/dangling.service "$requires/dangling.service"
is "non-links do not enable units" "$(systemctl --root=/mnt/r is-enabled install.service folder.service | xargs)" "disabled disabled"
is "dangling links still enable units" "$(systemctl --root=/mnt/r is-enabled dangling.service)" "enabled-runtime"

upholds=systemd/system/multi-user.target.upholds
mkdir -p "/mnt/r/etc/$upholds" "/mnt/r/run/$upholds" "/mnt/r/usr/lib/$upholds"
for name in held runtime vendor decoy; do cp "$units/install.service" "$units/$name.service"; done
ln -s /usr/lib/systemd/system/held.service "/mnt/r/etc/$upholds/held.service"
ln -s /missing/runtime.service "/mnt/r/run/$upholds/runtime.service"
ln -s ../vendor.service "/mnt/r/usr/lib/$upholds/vendor.service"
cp "$units/decoy.service" "/mnt/r/etc/$upholds/decoy.service"
is "upholds enablement" "$(systemctl --root=/mnt/r is-enabled held.service runtime.service vendor.service decoy.service | xargs)" "enabled enabled-runtime disabled disabled"

# Generated and transient states depend on the directory, not the unit name.
for name in generator generator-test transient transient-test generator-enabled; do
    cp "$units/install.service" "$units/$name.service"
done
ln -s /usr/lib/systemd/system/generator-enabled.service "$wants/generator-enabled.service"
is "ordinary unit names" "$(systemctl --root=/mnt/r is-enabled generator.service generator-test.service transient.service transient-test.service generator-enabled.service | xargs)" "disabled disabled disabled disabled enabled"
for dir in generator generator.early generator.late transient; do
    mkdir -p "/mnt/r/run/systemd/$dir"
    cp "$units/install.service" "/mnt/r/run/systemd/$dir/control-$dir.service"
done
is "generated and transient units" "$(systemctl --root=/mnt/r is-enabled control-generator.service control-generator.early.service control-generator.late.service control-transient.service | xargs)" "generated generated generated transient"

# Disabling removes enablement links only, including instances of a template.
cp "$units/install.service" "$units/worker@.service"
ln -s /usr/lib/systemd/system/worker@.service "$wants/worker@one.service"
echo keep > "$wants/worker@two.service"
echo keep > "$requires/install.service"
messages=$(systemctl --root=/mnt/r --quiet disable install.service held.service decoy.service worker@.service 2>&1)
is "quiet disable" "$? $messages" "0 "
is "disable preserves ordinary files" "$(cmp -s "$units/install.service" "$wants/install.service" && cmp -s "$units/decoy.service" "/mnt/r/etc/$upholds/decoy.service" && cat "$wants/worker@two.service")" keep
is "disable removes upholds and template links" "$([ ! -L "/mnt/r/etc/$upholds/held.service" ] && [ ! -L "$wants/worker@one.service" ] && echo removed)" removed
messages=$(systemctl --root=/mnt/r --runtime disable folder.service install.service 2>&1)
is "disable reports no false removals" "$? $messages" "0 "
is "disable preserves requires entries" "$([ -d "$requires/folder.service" ] && cat "$requires/install.service")" keep

# Clock times.
h=$(date -d '+3 hours' +%H:%M); shutdown -r "$h" >/tmp/o 2>&1; is "shutdown -r $h" "$? $(systemctl is-active cron)" "0 active"
[ -z "$bsys" ] || is "and it is planned for that time" "$(shutdown --show | grep -c "$h:00")" 1
shutdown -c >/dev/null 2>&1

# Searches.
logger -t pat "aab here"; sleep 0.5
journalctl -t pat -g 'nothing-like-it' >/dev/null 2>&1; is "a search without a hit" $? 1
is "up to three" "$(journalctl -t pat -o cat -q -g '^a{,3}b')" "aab here"

# Circles among units that are asked for together.
s c1 'After=c3.service'; s c2 'After=c1.service'; s c3 'After=c2.service'; systemctl daemon-reload
timeout 20 systemctl start c1 c2 c3; is "three in a circle, asked for together" "$? $(systemctl is-active c1 c2 c3 | tr '\n' ' ')" "0 active active active "
s d1 'After=d2.service\nWants=d2.service'; s d2 'After=d1.service\nWants=d1.service'; systemctl daemon-reload; timeout 20 systemctl start d1; is "a pair that wants each other" "$? $(systemctl is-active d1)" "0 active"
systemctl stop c1 c2 c3 d1 d2

# A device that comes, right after the start and later.
printf 'ACTION=="add", KERNEL=="null", SYMLINK+="v-null"\n' > /etc/udev/rules.d/99-v.rules; udevadm control --reload; udevadm trigger --action=add; udevadm settle; is "udevadm trigger is never dropped" "$(readlink /dev/v-null)" null

if [ -n "$bsys" ]; then # nobody else can lock root out
  printf 'import socket,time\nh=[]\nfor i in range(300):\n s=socket.socket(socket.AF_UNIX); s.connect("/run/bsys/control"); h.append(s); time.sleep(0.001)\nprint(len(h),flush=True)\ntime.sleep(600)\n' > /tmp/h.py; chmod 644 /tmp/h.py
  su -s /bin/sh nobody -c "exec python3 /tmp/h.py" > /tmp/held & sleep 2
  is "root still commands while somebody holds 300 connections" "$(cat /tmp/held) $(timeout 5 systemctl restart cron; echo $?)" "300 0"
  is "and others may still ask" "$(su -s /bin/sh dev -c 'systemctl is-active cron')" active
m=/proc/$(pgrep -xf '/usr/lib/bsys/bsys manager')/fd; a=$(ls -l $m | grep -c socket); sleep 12; b=$(ls -l $m | grep -c socket)
  is "who says nothing has to go after ten seconds" "$([ $((a - b)) -ge 12 ] && echo gone || echo "$a then $b")" gone
  pkill -f /tmp/h.py
fi
# The end, with a unit that lies between the last and the first target.
s c1 'Before=sysinit.target\nAfter=multi-user.target\nDefaultDependencies=no'; systemctl daemon-reload; timeout 10 systemctl start c1; systemctl daemon-reload
echo "=== end"; echo "power off asked at $(cut -d' ' -f1 /proc/uptime)"; sleep 0.3; systemctl poweroff
