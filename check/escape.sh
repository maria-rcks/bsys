# Runs inside a test machine, both the one with systemd and the one with bsys. Starts check/escape.c
# in one unit for each security setting, and prints what each try gave: "@UNIT name=answer".
# check/escape.py compares the two.
cp /run/t/escape /usr/bin/escape; cp /run/t/escape /usr/bin/escape-suid; chmod 4755 /usr/bin/escape-suid
touch /tmp/outside; chmod 644 /tmp/outside; mkdir -p /home/dev /srv/a; echo a > /srv/a/file
mknod -m 666 /var/lib/node-vda b $(stat -c '0x%t 0x%T' /dev/vda); mknod -m 666 /var/lib/node-null c 1 3; (setsid su -s /bin/sh dev -c 'exec sleep 1000' &)
useradd -G disk ddev 2>/dev/null || { useradd ddev; usermod -aG disk ddev; }; (setsid su -s /bin/sh ddev -c 'exec sleep 1000' &)
cd /etc/systemd/system; n=0
while IFS='|' read -r name settings; do
  [ -n "$name" ] || continue
  { printf '[Unit]\nStartLimitBurst=0\n[Service]\nType=oneshot\nTimeoutStartSec=20\nExecStart=/usr/bin/escape\nStandardOutput=file:/var/log/escape-%s\n' "$name"; echo "$settings" | tr ';' '\n'; } > "esc-$name.service"
done < /run/t/units
systemctl daemon-reload
for f in esc-*.service; do echo "$f"; done | xargs -n 1 systemctl start 2>&1 | head -40
for f in esc-*.service; do
  u=${f#esc-}; u=${u%.service}
  echo "@$u result=$(systemctl show -P Result "$f") status=$(systemctl show -P ExecMainStatus "$f")"
  sed "s/^/@$u /" "/var/log/escape-$u" 2>/dev/null
done > /var/log/escapes
cat /var/log/escapes > /dev/vdc; sync; systemctl poweroff
