#!/usr/bin/env python3
"""Make the disk on which every init system runs the same services.

usage (as root): bench/vm/image.py DEBIAN_FOLDER INITS_FOLDER OUT [real]
INITS_FOLDER holds what the other systems' own `make install` made: root-dinit, root-s6, root-openrc,
root-systemd, runit, busybox, rust with rustysd, rsdctl and horust, and the two programs `first` and `ready`.

Every case is a folder /bench/INIT/COUNT[-plain|-hang]: COUNT services that say when they run, and an
SSH server. All systems do the same before them: mount /dev/pts, /dev/shm and the control groups,
make the root folder writable, set the name, start the loopback network. Each keeps the output of
each service in the way its own manual shows, but not in the `plain` cases. busybox has no way to.
With `-hang` there is one service more, whose start never ends.
With the word `real` it is another disk, with twelve servers of Debian from bench/vm/real.sh. bsys and
systemd read Debian's own unit files for them. The others run the same commands as the same users,
but none of the protection that the unit files ask for, because they have no way to.
"""
import os, pathlib, shutil, subprocess, sys

here = pathlib.Path(__file__).resolve().parent.parent.parent
base, inits, out = map(pathlib.Path, sys.argv[1:4])
root = out / "root"
REAL = "ssh cron rsyslog atd chrony nginx redis-server memcached haproxy postgresql mariadb".split() if sys.argv[4:] == ["real"] else []
COUNTS = [(6, "-real")] if REAL else [(0, ""), (20, ""), (200, ""), (20, "-plain"), (200, "-plain"), (20, "-hang"), (20, "-plain-bare"), (200, "-plain-bare")]


def sh(*a, **k):
    return subprocess.run([str(x) for x in a], check=True, **k)


def put(path, text, mode=0o644):
    p = root / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.unlink(missing_ok=True)
    p.write_text(text)
    p.chmod(mode)


def link(path, to):
    p = root / path
    p.parent.mkdir(parents=True, exist_ok=True)
    p.unlink(missing_ok=True)
    p.symlink_to(to)


sh("mkdir", "-p", root)
sh("rsync", "-a", "--delete", "--exclude=/home/*", "--exclude=/usr/share/doc/*", "--exclude=/usr/share/man/*", "--exclude=/usr/share/locale/*", "--exclude=/boot/*", "--exclude=/var/cache/*", "--exclude=/var/lib/apt/*", "--exclude=/proc/*", "--exclude=/sys/*", "--exclude=/dev/*", f"{base}/", f"{root}/")
for n in ("dinit", "s6", "openrc", "systemd"):
    sh("rsync", "-aK", "--no-owner", "--no-group", f"{inits}/root-{n}/", f"{root}/")
b = root / "bench"
shutil.rmtree(b, ignore_errors=True)
(b / "cur").mkdir(parents=True), (b / "bb").mkdir()
for n in ("ready", "first"):
    shutil.copy(inits / n, b / n)
shutil.copy(inits / "busybox-1.38.0/busybox", b / "bb/busybox")
sh("cp", "-a", "--no-preserve=ownership", inits / "admin/runit-2.3.1/command", b / "runit-bin")
for p in (b / "runit-bin").iterdir():
    link(f"usr/bin/{p.name}", f"/bench/runit-bin/{p.name}")
(root / "usr/lib/bsys").mkdir(exist_ok=True)
for n in ("init", "bsys"):
    shutil.copy(here / "out" / n, root / "usr/lib/bsys" / n)
link("usr/lib/bsys/bin/systemd-remount-fs", "../../bsys/bsys")
put("etc/hostname", "bench\n"), put("etc/fstab", ""), put("etc/machine-id", "0123456789abcdef0123456789abcdef\n")
for n, minor in (("null", 3), ("zero", 5), ("urandom", 9)):
    if not (root / "dev" / n).exists():
        os.mknod(root / "dev" / n, 0o20666, os.makedev(1, minor))
sh("chroot", root, "ssh-keygen", "-A", stdout=subprocess.DEVNULL)
(root / "var/log/s6").mkdir(parents=True, exist_ok=True), (root / "var/log/journal").mkdir(parents=True, exist_ok=True)

# The same early steps for those that leave them to a script, with one small static program.
put("bench/early.sh", """#!/bench/bb/busybox sh
b=/bench/bb/busybox
$b mkdir -p /dev/pts /dev/shm /run/sshd /run/runit /run/lock
$b mount -t devpts devpts /dev/pts
$b mount -t tmpfs tmpfs /dev/shm
$b mount -t cgroup2 cgroup2 /sys/fs/cgroup
$b mount -o remount,rw /
$b hostname -F /etc/hostname
$b ifconfig lo up
""", 0o755)
put("bench/ssh.sh", """#!/bench/bb/busybox sh
[ -f /etc/ssh/ssh_host_ed25519_key ] || ssh-keygen -A
[ -d /run/sshd ] || /bench/bb/busybox mkdir -p /run/sshd
exec /usr/sbin/sshd -D
""", 0o755)
WAIT = "/bench/bb/busybox sleep 100000"
if REAL:
    pg = next((root / "etc/postgresql").iterdir()).name
    name, text = None, {}
    for l in (here / "bench/vm/real.sh").read_text().splitlines():
        if l.startswith("=== "):
            name = l[4:]
            text[name] = ""
        elif name:
            text[name] += l + "\n"
    for name, t in text.items():
        put(f"bench/real/{name}", "#!/bin/sh\n" + t.replace("@PG@", pg), 0o755)
    put("bench/ssh.sh", "#!/bin/sh\n" + text["ssh"], 0o755)
    # A front that answers by itself, so that it counts alone.
    cfg = (root / "etc/haproxy/haproxy.cfg").read_text()
    if "bench" not in cfg:
        put("etc/haproxy/haproxy.cfg", cfg + "\nfrontend bench\n\tbind 127.0.0.1:8080\n\thttp-request return status 200\n")
    link("usr/lib/bsys/bin/systemd-tmpfiles", "../../bsys/bsys")


def case(init, n, kind, args, **files):
    d = f"bench/{init}/{n}{kind}"
    put(f"{d}/args", args + "\n")
    for k, v in files.items():
        put(f"{d}/{k.replace('_', '-')}", v + "\n")
    return d


UNITS = "/usr/lib/systemd/system"
own = {}
name = None
for l in (here / "units/system").read_text().splitlines():  # bsys's own units, in one file
    if l.startswith("=== "):
        name = l[4:]
        own[name] = ""
    elif l.startswith("+++ "):
        name = None
    elif name and not l.startswith("#"):
        own[name] += l + "\n"

for n, kind in COUNTS:
    plain, hang = kind.startswith("-plain"), kind == "-hang"
    bare = kind.endswith("-bare")  # bsys without control groups: what the others do, and no more
    ids = range(0 if REAL else n)
    all_ = [f"bb-{i}" for i in ids]
    # Name and command of everything besides SSH, for those that don't read unit files.
    runs = [(x, f"/bench/real/{x}") for x in REAL if x != "ssh"] + [(f"bb-{i}", f"/bench/ready {i}") for i in ids]
    if REAL:
        all_ = [x for x, _ in runs]

    # systemd and bsys read the same units. Only the parts of an early start that the others do too.
    for init in ("bsys",) if bare else ("systemd", "bsys"):
        ctl = "/usr/bin/systemctl" if init == "systemd" else "/usr/lib/bsys/bsys systemctl"
        env = "SYSTEMD_UNIT_PATH=/bench/cur/units\nSYSTEMD_GENERATOR_PATH=/bench/none\n" + ("BSYS_GROUPS=no\n" if bare else "")
        d = case(init, n, kind, env + ("/usr/lib/systemd/systemd" if init == "systemd" else "/usr/lib/bsys/init"), off=f"{ctl} poweroff", stop_one=f"{ctl} stop bb-0.service", start_one=f"{ctl} start bb-0.service",
                 stop_all=f"{ctl} stop " + " ".join(f"{x}.service" for x in all_), start_all=f"{ctl} start " + " ".join(f"{x}.service" for x in all_), restart_one=f"{ctl} restart bb-0.service", restart_all=f"{ctl} restart " + " ".join(f"{x}.service" for x in all_)) + "/units"
        units = "basic sysinit local-fs sockets timers paths slices shutdown umount final poweroff reboot multi-user network emergency rescue".split()
        extra = ["systemd-remount-fs.service", "-.slice", "system.slice"]
        if init == "systemd":
            extra += ["systemd-journald.service", "systemd-journald.socket", "systemd-journald-dev-log.socket", "systemd-journal-flush.service", "systemd-poweroff.service", "emergency.service"]
        for u in [f"{x}.target" for x in units] + extra:
            if init == "bsys" and u in own:
                put(f"{d}/{u}", own[u].replace("/usr/lib/systemd/systemd-", "/usr/lib/bsys/bin/systemd-"))
            elif init == "systemd" and (root / UNITS.lstrip("/") / u).exists():
                put(f"{d}/{u}", (root / UNITS.lstrip("/") / u).read_text())
        link(f"{d}/default.target", "multi-user.target")
        link(f"{d}/local-fs.target.wants/systemd-remount-fs.service", "../systemd-remount-fs.service")
        put("etc/fstab", "/dev/vda / ext4 rw,noatime 0 0\n")
        if init == "systemd":
            for u in ("systemd-journald.service", "systemd-journal-flush.service"):
                link(f"{d}/sysinit.target.wants/{u}", f"../{u}")
            for u in ("systemd-journald.socket", "systemd-journald-dev-log.socket"):
                link(f"{d}/sockets.target.wants/{u}", f"../{u}")
        if REAL:
            for u in "remote-fs remote-fs-pre local-fs-pre network-online network-pre nss-lookup nss-user-lookup time-sync time-set".split():
                put(f"{d}/{u}.target", f"[Unit]\nDescription={u}\n")
            for u in ["postgresql@.service"] + [f"{x}.service" for x in REAL]:
                put(f"{d}/{u}", (root / UNITS.lstrip("/") / u).read_text())
            for x in REAL:
                link(f"{d}/multi-user.target.wants/{x}.service", f"../{x}.service")
            link(f"{d}/postgresql.service.wants/postgresql@{pg}-main.service", "../postgresql@.service")
            # It makes the keys of a new machine, and SSH waits for it.
            put(f"{d}/sshd-keygen.service", (root / UNITS.lstrip("/") / "sshd-keygen.service").read_text())
            link(f"{d}/ssh.service.wants/sshd-keygen.service", "../sshd-keygen.service")
            for u in ("syslog.socket", "systemd-tmpfiles-setup.service"):
                put(f"{d}/{u}", own[u].replace("/usr/bin/systemd-tmpfiles", "/usr/lib/bsys/bin/systemd-tmpfiles") if init == "bsys" and u in own else (root / UNITS.lstrip("/") / u).read_text())
            link(f"{d}/sysinit.target.wants/systemd-tmpfiles-setup.service", "../systemd-tmpfiles-setup.service")
            continue
        put(f"{d}/ssh.service", "[Unit]\nAfter=network.target\n[Service]\nExecStart=/bench/ssh.sh\nKillMode=process\n")
        link(f"{d}/multi-user.target.wants/ssh.service", "../ssh.service")
        for i in ids:
            put(f"{d}/bb-{i}.service", f"[Service]\nExecStart=/bench/ready {i}\nRestart=always\n" + ("StandardOutput=null\n" if plain else ""))
            link(f"{d}/multi-user.target.wants/bb-{i}.service", f"../bb-{i}.service")
        if hang:
            put(f"{d}/hang.service", f"[Service]\nType=oneshot\nExecStart={WAIT}\nTimeoutStartSec=infinity\n")
            link(f"{d}/multi-user.target.wants/hang.service", "../hang.service")

    if bare:
        continue
    d = case("dinit", n, kind, "/usr/bin/dinit\n-q\n-d\n/bench/cur/d", off="/usr/bin/poweroff", stop_one="/usr/bin/dinitctl stop bb-0", start_one="/usr/bin/dinitctl wake bb-0", stop_all="/usr/bin/dinitctl stop all", start_all="/usr/bin/dinitctl start all", restart_one="/usr/bin/dinitctl restart bb-0", restart_all="/usr/bin/dinitctl stop all\n/usr/bin/dinitctl start all") + "/d"
    put(f"{d}/boot", "type = internal\nwaits-for = ssh\nwaits-for = all\n" + ("waits-for = hang\n" if hang else ""))
    put(f"{d}/all", "type = internal\n" + "".join(f"waits-for = {x}\n" for x in all_))
    put(f"{d}/early", "type = scripted\ncommand = /bench/early.sh\nrestart = false\noptions = starts-rwfs\n")
    put(f"{d}/ssh", "type = process\ncommand = /bench/ssh.sh\ndepends-on = early\nrestart = true\n")
    for i in ids:
        pass
    for x, cmd in runs:
        put(f"{d}/{x}", f"type = process\ncommand = {cmd}\ndepends-on = early\nrestart = true\n" + ("" if plain else f"logfile = /var/log/dinit-{x}.log\n"))
    if hang:
        put(f"{d}/hang", f"type = scripted\ncommand = {WAIT}\ndepends-on = early\nstart-timeout = 0\n")

    sv = [f"/bench/cur/sv/{x}" for x in all_]
    d = case("runit", n, kind, "/bench/runit-bin/runit", binds="/bench/cur/etc /etc/runit", off="/usr/bin/runit-init 0", stop_one="/usr/bin/sv down /bench/cur/sv/bb-0", start_one="/usr/bin/sv up /bench/cur/sv/bb-0", stop_all="/usr/bin/sv down " + " ".join(sv), start_all="/usr/bin/sv up " + " ".join(sv), restart_one="/usr/bin/sv restart /bench/cur/sv/bb-0", restart_all="/usr/bin/sv restart " + " ".join(sv))
    (root / "etc/runit").mkdir(exist_ok=True)
    put(f"{d}/etc/1", "#!/bin/sh\nexec /bench/early.sh\n", 0o755)
    put(f"{d}/etc/2", "#!/bin/sh\nexec env - PATH=$PATH runsvdir -P /bench/cur/sv\n", 0o755)
    put(f"{d}/etc/3", "#!/bin/sh\nsv -w10 force-stop /bench/cur/sv/*\nsv exit /bench/cur/sv/*\nexec /bench/bb/busybox mount -o remount,ro /\n", 0o755)
    put(f"{d}/etc/stopit", "", 0o0), put(f"{d}/etc/reboot", "", 0o0)
    for x, cmd in [("ssh", "/bench/ssh.sh")] + runs + ([("hang", WAIT)] if hang else []):
        put(f"{d}/sv/{x}/run", f"#!/bin/sh\nexec 2>&1\nexec {cmd}\n", 0o755)
        link(f"{d}/sv/{x}/supervise", f"/run/runit/{x}")
        if not plain and x not in ("ssh", "hang"):
            put(f"{d}/sv/{x}/log/run", "#!/bin/sh\nexec svlogd -tt .\n", 0o755)
            link(f"{d}/sv/{x}/log/supervise", f"/run/runit/{x}.log")

    d = case("s6", n, kind, "/bench/cur/s6-init/bin/init", binds="/bench/cur/s6-init /etc/s6-linux-init/current", off="/bench/cur/s6-init/bin/poweroff", stop_one="/usr/bin/s6-rc -d change bb-0", start_one="/usr/bin/s6-rc -u change bb-0", stop_all="/usr/bin/s6-rc -d change all", start_all="/usr/bin/s6-rc -u change all", restart_one="/usr/bin/s6-svc -r /run/service/bb-0", restart_all="/usr/bin/s6-rc -d change all\n/usr/bin/s6-rc -u change all")
    src = f"{d}/src"
    def s6(x, cmd, log):
        put(f"{src}/{x}/type", "longrun\n")
        put(f"{src}/{x}/run", f"#!/usr/bin/execlineb -P\nfdmove -c 2 1\n{cmd}\n", 0o755)
        put(f"{src}/{x}/dependencies.d/early", "")
        if log:
            put(f"{src}/{x}/producer-for", f"{x}-log\n")
            put(f"{src}/{x}-log/type", "longrun\n")
            put(f"{src}/{x}-log/run", f"#!/usr/bin/execlineb -P\ns6-log -d3 t n5 s1000000 /var/log/s6/{x}\n", 0o755)
            put(f"{src}/{x}-log/notification-fd", "3\n")
            put(f"{src}/{x}-log/consumer-for", f"{x}\n")
            put(f"{src}/{x}-log/dependencies.d/early", "")
    put(f"{src}/early/type", "oneshot\n"), put(f"{src}/early/up", "/bench/early.sh\n")
    s6("ssh", "/bench/ssh.sh", False)
    for x, cmd in runs:
        s6(x, cmd, not plain)
    put(f"{src}/all/type", "bundle\n")
    for x in all_ or ["ssh"]:
        put(f"{src}/all/contents.d/{x}", "")
        if n and not plain:
            put(f"{src}/all/contents.d/{x}-log", "")
    put(f"{src}/default/type", "bundle\n")
    for x in ["ssh", "all"] + (["hang"] if hang else []):
        put(f"{src}/default/contents.d/{x}", "")
    if hang:
        put(f"{src}/hang/type", "oneshot\n"), put(f"{src}/hang/up", f"{WAIT}\n"), put(f"{src}/hang/dependencies.d/early", "")
    sh("chroot", root, "s6-rc-compile", f"/{d}/compiled", f"/{src}")
    shutil.rmtree(root / d / "s6-init", ignore_errors=True)
    (root / "etc/s6-linux-init/current").mkdir(parents=True, exist_ok=True)
    sh("chroot", root, "s6-linux-init-maker", "-c", "/etc/s6-linux-init/current", "-n", "-1", "-p", "/usr/sbin:/usr/bin:/sbin:/bin", "-f", "/usr/etc/s6-linux-init/skel", f"/{d}/s6-init")
    put(f"{d}/s6-init/scripts/rc.init", "#!/bin/sh -e\ns6-rc-init -c /bench/cur/compiled /run/service\nexec s6-rc -v0 -u change default\n", 0o755)
    put(f"{d}/s6-init/scripts/rc.shutdown", "#!/bin/sh\nexec s6-rc -v0 -bDa change\n", 0o755)

    d = case("openrc", n, kind, "EINFO_QUIET=YES\n/usr/sbin/openrc-init", binds="/bench/cur/init.d /etc/init.d\n/bench/cur/runlevels /etc/runlevels", off="/usr/sbin/openrc-shutdown -p now", stop_one="/usr/sbin/rc-service bb-0 stop", start_one="/usr/sbin/rc-service bb-0 start", stop_all="/usr/sbin/openrc idle", start_all="/usr/sbin/openrc default", restart_one="/usr/sbin/rc-service bb-0 restart", restart_all="/usr/sbin/openrc idle\n/usr/sbin/openrc default")
    if (n, kind) == COUNTS[0]:
        shutil.rmtree(root / "etc/openrc-init.d", ignore_errors=True)
        sh("cp", "-a", "--no-preserve=ownership", inits / "root-openrc/etc/init.d", root / "etc/openrc-init.d")
        s = (root / "etc/rc.conf").read_text()
        put("etc/rc.conf", s + '\nrc_parallel="YES"\nrc_logger="NO"\nunicode="NO"\n')
    sh("cp", "-a", root / "etc/openrc-init.d", root / d / "init.d")
    def rl(level, *names):
        (root / d / "runlevels" / level).mkdir(parents=True, exist_ok=True)
        for x in names:
            link(f"{d}/runlevels/{level}/{x}", f"/etc/init.d/{x}")
    rl("sysinit", "cgroups"), rl("boot", "root", "hostname", "loopback"), rl("shutdown", "savecache", "killprocs", "mount-ro")
    rl("default", "ssh", *all_, *(["hang"] if hang else [])), rl("idle", "ssh")
    put(f"{d}/init.d/ssh", '#!/usr/sbin/openrc-run\nsupervisor=supervise-daemon\ncommand=/bench/ssh.sh\npidfile=/run/ssh.pid\ndepend() { need net; }\n', 0o755)
    for x, cmd in runs:
        c = cmd.split()
        put(f"{d}/init.d/{x}", f"#!/usr/sbin/openrc-run\nsupervisor=supervise-daemon\ncommand={c[0]}\ncommand_args={' '.join(c[1:])}\npidfile=/run/rc-{x}.pid\n" + ("" if plain else f"output_log=/var/log/rc-{x}.log\nerror_log=/var/log/rc-{x}.log\n"), 0o755)
    if hang:
        put(f"{d}/init.d/hang", f"#!/usr/sbin/openrc-run\nstart() {{ {WAIT}; }}\n", 0o755)

    d = case("busybox", n, kind, "/bench/bb/init", binds="/bench/cur/inittab /etc/inittab", off="/bench/bb/busybox poweroff",
             inittab="::sysinit:/bench/early.sh\n" + (f"::once:{WAIT}\n" if hang else "") + "".join(f"::respawn:{c}\n" for _, c in runs) + "::respawn:/bench/ssh.sh\n::shutdown:/bench/bb/busybox mount -o remount,ro /")
    # Two written in Rust. Both supervise, but neither prepares a machine or turns it off: they get the
    # same early script as dinit, and when they end, the kernel ends the machine.
    d = case("rustysd", n, kind, "/bench/rust.sh\n/bench/rust/rustysd\n-c\n/bench/cur/config", off="/bench/bb/busybox kill -TERM 1", **{k: f"/bench/rust/rsdctl /run/rustysd/control.socket {v}" for k, v in (("stop_one", "stop bb-0.service"), ("start_one", "restart bb-0.service"), ("restart_one", "restart bb-0.service"))})
    put(f"{d}/config/rustysd_config.toml", 'logging_dir = "/var/log/rustysd"\nlog_to_stdout = false\nlog_to_disk = true\nnotifications_dir = "/run/rustysd"\nunit_dirs = ["/bench/cur/units"]\ntarget_unit = "default.target"\n')
    put(f"{d}/units/default.target", "[Unit]\nDescription=all\n")
    for x, cmd in [("ssh", "/bench/ssh.sh")] + runs + ([("hang", WAIT)] if hang else []):
        put(f"{d}/units/{x}.service", f"[Unit]\nDescription={x}\n[Service]\n" + ("Type=oneshot\n" if x == "hang" else "Restart=always\n") + f"ExecStart={cmd}\n" + ("StandardOutput=file:/dev/null\nStandardError=file:/dev/null\n" if plain else "") + "[Install]\nWantedBy=default.target\n")
    d = case("horust", n, kind, "/bench/rust.sh\n/bench/rust/horust\n--services-path\n/bench/cur/services\n--uds-folder-path\n/run/horust", off="/bench/bb/busybox kill -TERM 1")
    for x, cmd in [("ssh", "/bench/ssh.sh")] + runs + ([("hang", WAIT)] if hang else []):
        out_ = "/dev/null" if plain else f"/var/log/horust-{x}.log"
        put(f"{d}/services/{x}.toml", f"command = '{cmd}'\nstdout = '{out_}'\nstderr = '{out_}'\n[restart]\nstrategy = 'always'\n")
put("bench/rust.sh", '#!/bench/bb/busybox sh\n/bench/early.sh\n/bench/bb/busybox mkdir -p /run/rustysd /run/horust /var/log/rustysd\nexec "$@"\n', 0o755)
sh("cp", "-a", "--no-preserve=ownership", inits / "rust", b / "rust")
put("etc/inittab", "")
link("bench/bb/init", "busybox")
(root / "bench/none").mkdir()
shutil.rmtree(root / "etc/init.d", ignore_errors=True)
(root / "etc/init.d").mkdir(), (root / "etc/runlevels").mkdir(exist_ok=True)
sh("chroot", root, "ldconfig")

# The start disk: the program `first` and the modules that the disk needs.
k = next((base / "lib/modules").iterdir()).name
first = out / "first"
shutil.rmtree(first, ignore_errors=True)
first.mkdir()
shutil.copy(inits / "first", first / "init")
mods = subprocess.run(["modprobe", "-d", str(base), "-S", k, "--show-depends", "virtio_blk"], capture_output=True, text=True, check=True).stdout
mods += subprocess.run(["modprobe", "-d", str(base), "-S", k, "--show-depends", "ext4"], capture_output=True, text=True).stdout
l = []
for m in mods.splitlines():
    if m.startswith("insmod"):
        p = pathlib.Path(m.split()[1])
        to = first / p.name.removesuffix(".xz").removesuffix(".zst")
        to.write_bytes(subprocess.run(["xz", "-dc", p], capture_output=True, check=True).stdout if p.name.endswith(".xz") else p.read_bytes())
        if "/" + to.name not in l:
            l.append("/" + to.name)
(first / "modules").write_text("\n".join(l) + "\n")
sh("sh", "-c", f"cd {first} && find . | cpio -o -H newc --quiet > {out}/initrd")
shutil.copy(next((base / "boot").glob("vmlinuz-*")), out / "vmlinuz")
(out / "disk.img").unlink(missing_ok=True)
sh("truncate", "-s", "3G", out / "disk.img")
sh("mkfs.ext4", "-q", "-d", root, out / "disk.img")
sh("chmod", "666", out / "disk.img")
print("made", out / "disk.img", "with", len(l), "modules in the start disk")
# The same machine before its very first start: no keys for SSH, no name of its own. And one that has its keys
# already, because making them takes a time that is random and the same for all.
for name, keys in (("new", False), ("keys", True)):
    new = out / f"{name}.img"
    sh("cp", "--sparse=always", out / "disk.img", new)
    for c in ["rm /etc/machine-id"] + [f"rm /etc/ssh/{p.name}" for p in (root / "etc/ssh").glob("ssh_host_*") if not keys]:
        sh("debugfs", "-w", "-R", c, new, stderr=subprocess.DEVNULL)
    sh("chmod", "666", new)
