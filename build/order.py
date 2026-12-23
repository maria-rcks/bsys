#!/usr/bin/env python3
"""Find out which functions a machine needs to start and run, for build/order.txt.

build/link.sh puts those side by side at the front of the program. A new process then touches a few
pages instead of twenty, and the rest of the program stays on the disk until somebody uses it.

usage (as root): build/order.py PROGRAM INIT > build/order.txt      PROGRAM linked with STRIP= in the environment

It runs the manager with a few services, with a breakpoint at every function, in every process.
"""
import collections, ctypes, os, pathlib, re, shutil, signal, struct, subprocess, sys, tempfile, time

prog, init = (os.path.realpath(a) for a in sys.argv[1:3])
libc = ctypes.CDLL(None, use_errno=True)
libc.ptrace.argtypes = [ctypes.c_long, ctypes.c_long, ctypes.c_void_p, ctypes.c_void_p]
CONT, GETREGS, SETREGS, SETOPTIONS, GETEVENTMSG = 7, 12, 13, 0x4200, 0x4201
OPTIONS = 2 | 4 | 8 | 16 | 0x100000  # forks, clones, exec, and end with us

names = {}
for l in subprocess.run(["nm", prog], capture_output=True, text=True, check=True).stdout.splitlines():
    if len(l.split()) != 3:
        continue
    a, t, n = l.split()
    if t in "tTwW":
        names.setdefault(int(a, 16), n)
code = pathlib.Path(prog).read_bytes()
seg = []  # file offset, address, size of what is run
ph, num = struct.unpack_from("<Q", code, 32)[0], struct.unpack_from("<H", code, 56)[0]
for i in range(num):
    t, fl, off, va, _, size = struct.unpack_from("<IIQQQQ", code, ph + i * 56)
    if t == 1 and fl & 1:
        seg.append((off, va, size))
off, base, size = seg[0]
names = {a: n for a, n in names.items() if base <= a < base + size}
armed = bytearray(code[off:off + size])
for a in names:
    armed[a - base] = 0xCC


def arm(pid):
    with open(f"/proc/{pid}/mem", "r+b", buffering=0) as m:
        m.seek(base)
        m.write(armed)


class Regs(ctypes.Structure):
    _fields_ = [(n, ctypes.c_ulonglong) for n in "r15 r14 r13 r12 rbp rbx r11 r10 r9 r8 rax rcx rdx rsi rdi orig rip cs flags rsp ss fs gs ds es fsb gsb".split()]


d = pathlib.Path(tempfile.mkdtemp(prefix="order."))
(d / "units").mkdir(), (d / "log").mkdir()
for i in range(4):
    (d / f"units/a{i}.service").write_text("[Service]\nExecStart=/bin/sleep 100\nRestart=always\n")
(d / "units/one.service").write_text("[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=/bin/true\n")
(d / "units/a.target").write_text("[Unit]\nWants=a0.service a1.service a2.service a3.service one.service\n")
for t in ("sysinit", "basic", "shutdown"):
    (d / f"units/{t}.target").write_text("[Unit]\nDefaultDependencies=no\n")
env = {"BSYS_RUN": str(d / "run"), "BSYS_LOG": str(d / "log"), "SYSTEMD_UNIT_PATH": str(d / "units"), "PATH": "/usr/bin:/bin"}
top = os.fork()
if not top:
    libc.ptrace(0, 0, None, None)
    os.execve(init, [init, prog, "manager", "a.target"], env)
os.waitpid(top, 0)
libc.ptrace(SETOPTIONS, top, None, OPTIONS)
libc.ptrace(CONT, top, None, None)
who = {}  # process: what it is
seen = collections.defaultdict(dict)  # kind of process: functions in the order of their first call
end = time.time() + 8
ours = set()
fresh = set()
while time.time() < end:
    pid, st = os.waitpid(-1, os.WNOHANG | 0x40000000)
    if pid == 0:
        time.sleep(0.001)
        continue
    if not os.WIFSTOPPED(st):
        ours.discard(pid)
        continue
    sig, event, pass_on = os.WSTOPSIG(st), st >> 16, 0
    if event == 4:
        if os.readlink(f"/proc/{pid}/exe") == prog:
            words = pathlib.Path(f"/proc/{pid}/cmdline").read_bytes().split(b"\0")
            who[pid] = "manager" if b"manager" in words else words[0].decode()
            ours.add(pid)
            arm(pid)
        else:
            ours.discard(pid)
    elif event in (1, 2, 3):
        msg = ctypes.c_ulong()
        libc.ptrace(GETEVENTMSG, pid, None, ctypes.byref(msg))
        if pid in ours:
            who[msg.value] = "child"
            fresh.add(msg.value)
    elif sig == signal.SIGTRAP and pid in ours:
        r = Regs()
        libc.ptrace(GETREGS, pid, None, ctypes.byref(r))
        a = r.rip - 1
        if a in names:
            seen[who[pid]].setdefault(a, None)
            with open(f"/proc/{pid}/mem", "r+b", buffering=0) as m:
                m.seek(a)
                m.write(code[off + a - base:off + a - base + 1])
            r.rip = a
            libc.ptrace(SETREGS, pid, None, ctypes.byref(r))
    elif sig == signal.SIGSTOP and pid in fresh:
        fresh.discard(pid)
        ours.add(pid)
        arm(pid)
    elif sig != signal.SIGTRAP:
        pass_on = sig
    libc.ptrace(CONT, pid, None, pass_on)
for p in list(ours) + [top]:
    try:
        os.kill(p, 9)
    except OSError:
        pass
shutil.rmtree(d, ignore_errors=True)
# The start of a whole machine, which this can't try: it is needed once, early.
LAST = "early put_mount machine_id loopback run_generators units_from_fstab units_for_consoles units_from_scripts read_shelf read_ahead learn must_learn in_memory remount_fs mount_here flag_of read_fstab is_own_program run_program Groups.settle fill_shelf last_steps others Server.end_all Server.finished".split()
done = set()
sizes = {int(l.split()[0], 16): int(l.split()[1], 16) for l in subprocess.run(["nm", "-S", prog], capture_output=True, text=True).stdout.splitlines() if len(l.split()) == 4}
# A new process first, because there are many. Then what stays.
for kind in sorted(seen, key=lambda k: ("child", "manager", "bsys-log").index(k) if k in ("child", "manager", "bsys-log") else 9):
    l = [a for a in seen[kind] if a not in done]
    print(f"{kind}: {len(seen[kind])} functions, {len(l)} new, {sum(sizes.get(a, 0) for a in l)} bytes", file=sys.stderr)
    done.update(l)
    for a in l:
        # Without the marks that change with every build.
        n = re.sub(r"\$[0-9a-f]{32}(?=\$|$)", "", names[a])
        print(re.sub(r"_[0-9a-f]{24,}$", "", n))
for n in LAST:
    print("blood$bsys_bsys." + n)
