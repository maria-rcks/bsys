# How dinit, runit, s6, OpenRC and busybox start Debian's servers: the commands of Debian's unit files,
# with their helper scripts and tests before the start, in the foreground and as the same users. The
# folders in /run are made here, where the unit files or tmpfiles.d make them for the others.
# rustysd says LISTEN_FDS=0 to every service. MariaDB takes that for a socket and ends, so it is unset.
=== ssh
mkdir -p /run/sshd
[ -f /etc/ssh/ssh_host_ed25519_key ] || ssh-keygen -A
/usr/sbin/sshd -t || exit 1
exec /usr/sbin/sshd -D
=== cron
exec /usr/sbin/cron -f
=== rsyslog
exec /usr/sbin/rsyslogd -n -iNONE
=== atd
exec /usr/sbin/atd -f
=== chrony
install -d -m 700 -o _chrony -g _chrony /run/chrony
exec /usr/sbin/chronyd -n -F 1
=== nginx
/usr/sbin/nginx -t -q -g 'daemon off; master_process on;' || exit 1
exec /usr/sbin/nginx -g 'daemon off; master_process on;'
=== redis-server
install -d -m 2755 -o redis -g redis /run/redis
ulimit -n 65535
exec setpriv --reuid=redis --regid=redis --init-groups /usr/bin/redis-server /etc/redis/redis.conf --supervised no --daemonize no
=== memcached
install -d -o memcache -g memcache /run/memcached
exec /usr/share/memcached/scripts/systemd-memcached-wrapper /etc/memcached.conf
=== haproxy
install -d -m 2775 -o haproxy -g haproxy /run/haproxy
/usr/sbin/haproxy -Ws -f /etc/haproxy/haproxy.cfg -c -q || exit 1
exec /usr/sbin/haproxy -W -db -f /etc/haproxy/haproxy.cfg -p /run/haproxy.pid -S /run/haproxy-master.sock
=== postgresql
install -d -m 2775 -o postgres -g postgres /run/postgresql
exec /usr/bin/pg_ctlcluster --skip-systemctl-redirect --foreground @PG@ main start
=== mariadb
unset LISTEN_FDS LISTEN_PID LISTEN_FDNAMES
install -d -m 755 -o mysql -g root /run/mysqld
ulimit -n 32768
VAR=$(/usr/bin/galera_recovery) || exit 1
exec setpriv --reuid=mysql --regid=mysql --init-groups /usr/sbin/mariadbd $VAR
