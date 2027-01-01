# Runs inside the test machine. A unit that asks for a protection bsys can't give doesn't start,
# says why, and starts once its own drop-in allows that. Then dynamic users and credentials.
is() { if [ "$2" = "$3" ]; then echo "ok   $1"; else echo "BAD  $1: wanted '$3', got '$2'"; fi; }
unit() { cat > "/etc/systemd/system/$1"; }
unit soon.service <<<$'[Service]\nExecStart=/bin/sleep 1000\nRestrictFileSystems=ext4\nProtectSystem=banana\nPrivateBrains=yes'
unit needs.service <<<$'[Unit]\nRequires=soon.service\nAfter=soon.service\n[Service]\nExecStart=/bin/sleep 1000'
unit fine.service <<<$'[Service]\nExecStart=/bin/sleep 1000\nRestrictFileSystems=\nPrivateBrains=no'
mkdir -p /etc/systemd/system/service.d; printf '[Service]\nX-BsysUnprotected=yes\n' > /etc/systemd/system/service.d/all.conf
systemctl daemon-reload
systemctl start soon.service 2> /tmp/said; is "it doesn't start" "$?" 1
is "and says what is missing" "$(grep -c 'RestrictFileSystems=ext4, ProtectSystem=banana, PrivateBrains=yes' /tmp/said)" 1
is "and how to allow it" "$(grep -c 'X-BsysUnprotected=yes.*soon.service.d' /tmp/said)" 1
cat /tmp/said
systemctl start needs.service 2>/dev/null; is "what needs it doesn't start either" "$(systemctl is-active needs.service)" inactive
is "status says it" "$(systemctl status soon.service | grep -c 'Unprotected:.*does not start')" 1
systemctl start fine.service; is "a protection that is turned off is not missed" "$(systemctl is-active fine.service)" active
mkdir -p /etc/systemd/system/soon.service.d; printf '[Service]\nX-BsysUnprotected=yes\n' > /etc/systemd/system/soon.service.d/allow.conf
systemctl daemon-reload; systemctl start soon.service; is "its own drop-in lets it start, one for all units didn't" "$(systemctl is-active soon.service)" active

# What the kernel itself refuses is left out with that line too, and only that. Who it runs as never is.
unit part.service <<<$'[Service]\nExecStart=/bin/sleep 1000\nUser=dev\nAppArmorProfile=no-such-profile\nPrivateTmp=yes\nNoNewPrivileges=yes\nSystemCallFilter=@system-service\nCapabilityBoundingSet=CAP_KILL\nProtectSystem=strict'
systemctl daemon-reload; systemctl start part.service; sleep 0.5; is "a protection that the kernel refuses keeps it from starting" "$(systemctl is-active part.service)" failed
mkdir -p /etc/systemd/system/part.service.d; printf '[Service]\nX-BsysUnprotected=yes\n' > /etc/systemd/system/part.service.d/allow.conf
systemctl daemon-reload; systemctl reset-failed part.service; systemctl start part.service; sleep 0.5; is "its own drop-in lets it start" "$(systemctl is-active part.service)" active
p=$(systemctl show -P MainPID part.service); is "as the user it asks for, and with all else in place" "$(awk '/^(Uid|NoNewPrivs|Seccomp|CapBnd):/ {printf "%s ", $2}' /proc/$p/status)$(awk '$5 == "/tmp" {r = $4} END {print r ~ /private/}' /proc/$p/mountinfo) $(grep -c ' / / ro' /proc/$p/mountinfo)" "$(id -u dev) 0000000000000020 1 2 1 1"
is "and the journal says what is missing" "$(journalctl -u part -o cat --no-pager | grep -c 'X-BsysUnprotected=yes, so it starts without AppArmorProfile=')" 1
journalctl -u part -n 6 -o cat --no-pager
unit who.service <<<$'[Service]\nExecStart=/bin/sleep 1000\nUser=no-such-user\nX-BsysUnprotected=yes'
mkdir -p /etc/systemd/system/who.service.d; printf '[Service]\nX-BsysUnprotected=yes\n' > /etc/systemd/system/who.service.d/allow.conf
systemctl daemon-reload; systemctl start who.service 2>/dev/null; sleep 0.5; is "but never as somebody else" "$(systemctl is-active who.service)" failed

echo secret > /root/cred; chmod 600 /root/cred
unit dyn.service <<<$'[Service]\nType=oneshot\nDynamicUser=yes\nStateDirectory=dyn\nRuntimeDirectory=dyn\nLoadCredential=a:/root/cred\nSetCredential=b:two\nExecStart=/bin/sh -c "id; stat -c %%U /var/lib/dyn/ $STATE_DIRECTORY; cat $CREDENTIALS_DIRECTORY/a $CREDENTIALS_DIRECTORY/b; echo x >> $STATE_DIRECTORY/log; ls -la /var/lib/private; touch /dev/shm/left; env | sort"\nStandardOutput=file:/var/log/dyn'
systemctl daemon-reload; systemctl start dyn.service; is "a dynamic user runs" "$?" 0
cat /var/log/dyn
is "it isn't root" "$(grep -c 'uid=6[0-9]*' /var/log/dyn)" 1
is "it reads its credentials" "$(grep -c -e secret -e '^two' /var/log/dyn)" 2
is "nobody else reaches its files" "$(su -s /bin/sh nobody -c 'cat /var/lib/dyn/log' 2>&1 | grep -c 'Permission denied')" 1
is "nothing of it is left" "$(ls /dev/shm/left /run/userdb/dyn.user /run/credentials/dyn.service /run/dyn 2>/dev/null | wc -l)" 0
chown -R 5000:5000 /var/lib/private/dyn; systemctl start dyn.service; is "its files follow it to another number" "$(wc -l < /var/lib/private/dyn/log)" 2
is "a missing credential stops it" "$(mv /root/cred /root/cred.away; systemctl start dyn.service 2>/dev/null; systemctl show -P Result dyn.service)" resources
journalctl -u dyn -n 2 -o cat --no-pager
echo "=== end"; sleep 0.5; systemctl poweroff
