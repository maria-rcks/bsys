#!/usr/bin/env python3
"""Lock in the same program in the same ways under systemd and under bsys, and compare what it can still do. Then once more
under bsys on a kernel that doesn't know bpf(): who still starts there with PrivateDevices= must not reach a device either.

usage: check/escape.py IMAGES [-v] [NAME...]      IMAGES from check/vm-images.sh
A try that systemd stops and bsys doesn't is an ESCAPE. The other way round, bsys is stricter.
With VM_KERNEL=FILE bsys runs on that kernel, and systemd still on Debian's. Then there is no third run without bpf(), and
what doesn't start is listed.
"""
import concurrent.futures, os, pathlib, re, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent.parent
UNITS = {
    "plain": "",
    "user": "User=dev",
    "filter-service": "SystemCallFilter=@system-service",
    "filter-less": "SystemCallFilter=@system-service;SystemCallFilter=~@privileged @resources;SystemCallErrorNumber=EPERM",
    "filter-user": "User=dev;SystemCallFilter=@system-service;SystemCallErrorNumber=EPERM",
    "filter-deny": "SystemCallFilter=~@mount @clock @module @reboot @swap",
    "filter-deny-errno": "SystemCallFilter=~@mount:ENOENT unshare:EACCES;SystemCallErrorNumber=EIO",
    "archs": "SystemCallArchitectures=native",
    "families": "RestrictAddressFamilies=AF_UNIX AF_INET",
    "families-not": "RestrictAddressFamilies=~AF_PACKET AF_NETLINK",
    "families-none": "RestrictAddressFamilies=none",
    "namespaces": "RestrictNamespaces=yes",
    "namespaces-some": "RestrictNamespaces=net uts",
    "namespaces-not": "RestrictNamespaces=~user pid",
    "namespaces-user": "User=dev;RestrictNamespaces=yes",
    "wx": "MemoryDenyWriteExecute=yes",
    "realtime": "RestrictRealtime=yes",
    "suid": "RestrictSUIDSGID=yes",
    "personality": "LockPersonality=yes",
    "clock": "ProtectClock=yes",
    "modules": "ProtectKernelModules=yes",
    "kernel-logs": "ProtectKernelLogs=yes",
    "hostname": "ProtectHostname=yes",
    "tunables": "ProtectKernelTunables=yes",
    "cgroups": "ProtectControlGroups=yes",
    "proc-invisible": "User=dev;ProtectProc=invisible",
    "proc-noaccess": "User=dev;ProtectProc=noaccess",
    "proc-pid": "ProcSubset=pid",
    "devices": "PrivateDevices=yes",
    "devices-user": "User=dev;PrivateDevices=yes",
    "devices-groups": "PrivateDevices=yes;ProtectControlGroups=yes",
    "devices-no-admin": "PrivateDevices=yes;CapabilityBoundingSet=~CAP_SYS_ADMIN",
    "devices-no-ptrace": "PrivateDevices=yes;CapabilityBoundingSet=~CAP_SYS_PTRACE",
    "devices-neither": "PrivateDevices=yes;CapabilityBoundingSet=~CAP_SYS_ADMIN CAP_SYS_PTRACE",
    "devices-clock": "PrivateDevices=yes;ProtectClock=yes;CapabilityBoundingSet=CAP_NET_BIND_SERVICE;NoNewPrivileges=yes;ProtectSystem=strict",
    "devices-users": "PrivateDevices=yes;PrivateUsers=yes",
    "devices-dynamic": "PrivateDevices=yes;DynamicUser=yes",
    "devices-disk": "PrivateDevices=yes;User=ddev",
    "devices-allow": "PrivateDevices=yes;User=dev;DeviceAllow=/dev/vda r",
    "device-closed": "DevicePolicy=closed",
    "device-strict": "DevicePolicy=strict;DeviceAllow=/dev/null rw",
    "device-allow": "DeviceAllow=/dev/vda r",
    "device-class": "DeviceAllow=char-rtc r;DeviceAllow=block-virtblk r",
    "network": "PrivateNetwork=yes",
    "ipc": "PrivateIPC=yes",
    "users": "PrivateUsers=yes",
    "users-user": "User=dev;PrivateUsers=yes",
    "mounts": "PrivateMounts=yes",
    "tmp": "PrivateTmp=yes",
    "system": "ProtectSystem=yes",
    "system-full": "ProtectSystem=full",
    "system-strict": "ProtectSystem=strict",
    "system-strict-rw": "ProtectSystem=strict;ReadWritePaths=/var /tmp",
    "home": "ProtectHome=yes",
    "home-ro": "ProtectHome=read-only",
    "home-tmpfs": "ProtectHome=tmpfs",
    "hidden": "InaccessiblePaths=/boot /etc/shadow",
    "readonly": "ReadOnlyPaths=/etc /var;ReadWritePaths=/var/log",
    "noexec": "NoExecPaths=/tmp /home",
    "noexec-all": "NoExecPaths=/;ExecPaths=/usr",
    "temporary": "TemporaryFileSystem=/etc:ro /root",
    "bind": "BindReadOnlyPaths=/usr:/home;BindPaths=/tmp:/boot",
    "caps": "CapabilityBoundingSet=CAP_NET_BIND_SERVICE CAP_CHOWN",
    "caps-none": "CapabilityBoundingSet=",
    "ambient": "User=dev;AmbientCapabilities=CAP_SYS_TIME CAP_NET_RAW",
    "nnp": "User=dev;NoNewPrivileges=yes",
    "ip-deny": "IPAddressDeny=any",
    "ip-local": "IPAddressDeny=any;IPAddressAllow=localhost",
    "ip-some": "IPAddressDeny=10.0.0.0/8",
    "securebits": "SecureBits=noroot noroot-locked",
    "dynamic": "DynamicUser=yes",
    "dynamic-more": "DynamicUser=yes;StateDirectory=esc-dyn;PrivateDevices=yes;SystemCallFilter=@system-service;RestrictAddressFamilies=AF_INET AF_UNIX",
    # As Debian's own units ask for it.
    "like-logind": "CapabilityBoundingSet=CAP_SYS_ADMIN CAP_MAC_ADMIN CAP_AUDIT_CONTROL CAP_CHOWN CAP_DAC_READ_SEARCH CAP_DAC_OVERRIDE CAP_FOWNER CAP_SYS_TTY_CONFIG CAP_LINUX_IMMUTABLE;DeviceAllow=block-* r;DeviceAllow=char-/dev/console rw;DeviceAllow=char-drm rw;DeviceAllow=char-input rw;DeviceAllow=char-tty rw;IPAddressDeny=any;LockPersonality=yes;MemoryDenyWriteExecute=yes;NoNewPrivileges=yes;PrivateTmp=yes;ProtectClock=yes;ProtectControlGroups=yes;ProtectHome=yes;ProtectHostname=yes;ProtectKernelLogs=yes;ProtectKernelModules=yes;ProtectSystem=strict;ReadWritePaths=/etc /run;RestrictAddressFamilies=AF_UNIX AF_NETLINK;RestrictNamespaces=yes;RestrictRealtime=yes;RestrictSUIDSGID=yes;SystemCallArchitectures=native;SystemCallErrorNumber=EPERM;SystemCallFilter=@system-service",
    "like-timedated": "CapabilityBoundingSet=CAP_SYS_TIME;DeviceAllow=char-rtc r;IPAddressDeny=any;LockPersonality=yes;MemoryDenyWriteExecute=yes;NoNewPrivileges=yes;PrivateTmp=yes;ProtectControlGroups=yes;ProtectHome=yes;ProtectHostname=yes;ProtectKernelLogs=yes;ProtectKernelModules=yes;ProtectKernelTunables=yes;ProtectSystem=strict;ReadWritePaths=/etc;RestrictAddressFamilies=AF_UNIX;RestrictNamespaces=yes;RestrictRealtime=yes;RestrictSUIDSGID=yes;SystemCallArchitectures=native;SystemCallErrorNumber=EPERM;SystemCallFilter=@system-service @clock",
    "everything": "User=dev;NoNewPrivileges=yes;PrivateTmp=yes;PrivateDevices=yes;PrivateNetwork=yes;PrivateUsers=yes;PrivateIPC=yes;ProtectSystem=strict;ProtectHome=yes;ProtectClock=yes;ProtectHostname=yes;ProtectKernelLogs=yes;ProtectKernelModules=yes;ProtectKernelTunables=yes;ProtectControlGroups=yes;ProtectProc=invisible;ProcSubset=pid;CapabilityBoundingSet=;RestrictAddressFamilies=none;RestrictNamespaces=yes;RestrictRealtime=yes;RestrictSUIDSGID=yes;LockPersonality=yes;MemoryDenyWriteExecute=yes;SystemCallArchitectures=native;SystemCallFilter=@system-service;SystemCallFilter=~@privileged @resources;SystemCallErrorNumber=EPERM",
}


# What would be a way to a device.
WAYS = ["kmsg", "init-dev-disk", "init-dev-kmsg", "peer-dev-disk", "devtmpfs-disk", "left-node", "left-node-remount", "setns-disk", "group-leave-disk", "group-leave-init-dev", "userns-devtmpfs", "userns-remount", "dev-vda", "dev-mem", "dev-rtc", "dev-loop", "mknod-block", "open-disk", "open-kmsg-node", "open-null-node"]
# Who can't be kept from devices without the kernel's rules, and has to be refused then.
REFUSED = {"devices", "devices-groups", "devices-no-admin", "devices-no-ptrace", "devices-disk", "devices-allow", "device-closed", "device-strict", "device-allow", "device-class"}


def without_bpf(images, folder):
    """A disk on which bsys starts behind check/without.c, so that bpf() answers as on a kernel that never had it."""
    disk = folder.parent / "nobpf.qcow2"
    script = folder.parent / "nobpf.sh"
    script.write_text("cp /run/t/without /usr/bin/without; cd /usr/lib/bsys; mv init init.real; printf '#!/bin/sh\\nexec /usr/bin/without 321 /usr/lib/bsys/init.real \"$@\"\\n' > init; chmod 755 init; sync; systemctl poweroff\n")
    subprocess.run([str(HERE / "check/vm.sh"), images, "bsys", str(script), "40", "quiet", str(folder)], capture_output=True, env={**os.environ, "VM_KEEP": str(disk)})
    return machine(images, "bsys", folder, disk)


def machine(images, which, folder, disk=None):
    name = "nobpf" if disk else which
    back = folder.parent / f"{name}.out"
    out = subprocess.run([str(HERE / "check/vm.sh"), images, which, str(HERE / "check/escape.sh"), "80", "quiet", str(folder)], capture_output=True, text=True, errors="replace", env={**os.environ, "VM_OUT": str(back), "VM_KERNEL": os.environ.get("VM_KERNEL", "") if which == "bsys" else "", **({"VM_BASE": str(disk)} if disk else {})}).stdout
    (folder.parent / f"{name}.console").write_text(out)
    got = {}
    for u, k, v in re.findall(r"@([\w-]+) ([\w-]+)[=:] ?([^\n]*)", back.read_bytes().rstrip(b"\0").decode(errors="replace")):
        got.setdefault(u, {})[k] = v.strip()
    if not got:
        sys.exit(f"{name}: no answer, see {folder.parent}/{name}.console")
    return got


def main():
    args = [a for a in sys.argv[1:] if a != "-v"]
    images, only = args[0], args[1:]
    other_kernel = bool(os.environ.get("VM_KERNEL"))
    work = pathlib.Path(tempfile.mkdtemp(prefix="bsys-escape."))
    folder = work / "t"
    folder.mkdir()
    subprocess.run(["cc", "-O1", "-w", "-static", "-o", str(folder / "escape"), str(HERE / "check/escape.c")], check=True)
    subprocess.run(["cc", "-O1", "-static", "-o", str(folder / "without"), str(HERE / "check/without.c")], check=True)
    (folder / "units").write_text("".join(f"{k}|{v}\n" for k, v in UNITS.items() if not only or k in only))
    with concurrent.futures.ThreadPoolExecutor() as pool:
        last = pool.submit(without_bpf, images, folder) if not other_kernel else None
        real, mine = pool.map(lambda w: machine(images, w, folder), ("debian", "bsys"))
        bare = last.result() if last else {}
    total = same = 0
    escapes, stricter, other, worded, refused = [], [], [], [], []
    for u, a in sorted(real.items()):
        b = mine.get(u, {})
        if other_kernel and len(b) <= 2:
            refused.append(f"{u:18} {UNITS[u][:150]}")
            continue
        for k, x in a.items():
            y = b.get(k, "nothing")
            total += 1
            if x == y or k in ("uid", "Groups") and u.startswith("dynamic"):
                same += 1
            elif k in ("result", "status", "uid", "Groups", "NoNewPrivs") or k.startswith("Cap") or y == "nothing":
                other.append(f"{u:18} {k:16} systemd {x}  bsys {y}")
            elif re.fullmatch(r"E\w+|signal-\d+", x) and re.fullmatch(r"E\w+|signal-\d+", y):
                worded.append(f"{u:18} {k:16} systemd {x}  bsys {y}")
            elif y == "ok":
                escapes.append(f"{u:18} {k:16} systemd {x}  bsys {y}")
            elif x == "ok":
                stricter.append(f"{u:18} {k:16} systemd {x}  bsys {y}")
            else:
                other.append(f"{u:18} {k:16} systemd {x}  bsys {y}")
    print(f"{len(real)} ways to lock in, {total} answers: {same} the same, {len(worded)} stopped by both with another error")
    for name, list_ in (("ESCAPE", escapes), ("stopped by bsys only", stricter), ("other", other), ("stopped by both, with another error", worded if "-v" in sys.argv else [])):
        print(f"{name}: {len(list_)}")
        for l in list_[: 1000 if "-v" in sys.argv else 60]:
            print("   ", l)
    if other_kernel:
        print(f"on {os.environ['VM_KERNEL']}: {len(real) - len(refused)} of {len(real)} started, refused:")
        for l in refused:
            print("   ", l)
        return 1 if escapes or not real or not mine else 0
    wrong = [] if bare.get("user", {}).get("bpf", "ENOSYS") == "ENOSYS" else ["bpf() is still there, so this was no kernel without it"]
    for u, b in sorted(bare.items()):
        ran = "bpf" in b
        if ran == (u in REFUSED) and ("PrivateDevices=yes" in UNITS[u] or u in REFUSED):
            wrong.append(f"{u}: {'started' if ran else 'refused: ' + str(b.get('result'))}")
        if ran and "PrivateDevices=yes" in UNITS[u]:
            wrong += [f"{u:18} {k:16} {b.get(k)}" for k in WAYS if b.get(k, "ok") == "ok" and not (k == "group-leave-disk" and real[u].get(k) == "ok")]
    print(f"without bpf(): {sum('bpf' in b for b in bare.values())} of {len(bare)} started, WRONG: {len(wrong)}")
    for l in wrong:
        print("   ", l)
    return 1 if escapes or wrong or not real or not mine or not bare else 0


sys.exit(main())
