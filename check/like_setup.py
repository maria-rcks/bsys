#!/usr/bin/env python3
"""Apply all sysusers.d and tmpfiles.d files of Debian's archive with Debian's programs and with bsys,
to two copies of one small system, and compare what is there afterwards.

usage: sudo check/like_setup.py ROOT ARCHIVE [-v]      ROOT from check/vm-root.sh, ARCHIVE from check/archive.py
"""
import atexit, collections, os, pathlib, random, shutil, stat, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent.parent
root, archive = pathlib.Path(sys.argv[1]).resolve(), pathlib.Path(sys.argv[2])
WORK = root / "tmp/like-setup"
TOOLS = {"debian": ("/usr/bin/systemd-sysusers", "/usr/bin/systemd-tmpfiles"), "bsys": ("/tmp/like-setup/bin/systemd-sysusers", "/tmp/like-setup/bin/systemd-tmpfiles")}


def tree(top):
    out = {}
    for d, folders, files in os.walk(top):
        for n in folders + files:
            p = os.path.join(d, n)
            s = os.lstat(p)
            text = os.readlink(p) if stat.S_ISLNK(s.st_mode) else open(p, "rb").read(4000) if stat.S_ISREG(s.st_mode) else s.st_rdev
            lists = tuple(os.getxattr(p, x, follow_symlinks=False) for x in sorted(os.listxattr(p, follow_symlinks=False)))
            out[p[len(str(top)):]] = (oct(s.st_mode), s.st_uid, s.st_gid, text, lists)
    return out


def compare(what, a, b):
    keys = a.keys() | b.keys()
    wrong = [k for k in sorted(keys) if a.get(k) != b.get(k)]
    print(f"{what}: {len(keys) - len(wrong)} of {len(keys)} the same")
    for k in wrong[: 1000 if "-v" in sys.argv else 25]:
        print("   ", k, "| debian", a.get(k), "| bsys", b.get(k))
    return len(wrong)


def run(who, tool, *args):
    return subprocess.run(["chroot", str(root), TOOLS[who][tool], *args], capture_output=True, text=True, timeout=60)


def accounts(top):
    out = {}
    for f in ("passwd", "group", "shadow", "gshadow"):
        for l in (top / "etc" / f).read_text().splitlines():
            p = l.split(":")
            if f == "shadow":
                p[2] = "day"
            if f == "group" or f == "gshadow":
                p[3] = ",".join(sorted(p[3].split(",")))
            out[f"{f} {p[0]}"] = ":".join(p)
    return out


def main():
    shutil.rmtree(WORK, ignore_errors=True)
    (WORK / "bin").mkdir(parents=True)
    for n in ("systemd-sysusers", "systemd-tmpfiles"):
        shutil.copy(HERE / "out/bsys", WORK / "bin" / n)
    # systemd's program looks for /proc in there.
    subprocess.run(["mount", "-t", "proc", "proc", str(root / "proc")], check=True)
    atexit.register(subprocess.run, ["umount", str(root / "proc")])
    bad = 0
    base = WORK / "base"
    for d in ("etc", "usr/lib/sysusers.d", "usr/lib/tmpfiles.d", "var/lib", "var/log", "var/cache", "run", "tmp", "root", "usr/share"):
        (base / d).mkdir(parents=True)
    for f in ("passwd", "group", "shadow", "gshadow", "os-release", "login.defs"):
        shutil.copy2(root / "etc" / f, base / "etc" / f, follow_symlinks=True)
        s = (root / "etc" / f).stat()
        os.chown(base / "etc" / f, s.st_uid, s.st_gid)
    for kind in ("sysusers.d", "tmpfiles.d"):
        for f in archive.glob(f"*/**/{kind}/*.conf"):
            if f.is_file():
                shutil.copy(f, base / "usr/lib" / kind / f.name)
        for f in (root / "usr/lib" / kind).glob("*.conf"):
            shutil.copy(f, base / "usr/lib" / kind / f.name)
    # Each package alone, on a small system.
    alone = collections.Counter()
    for f in sorted((base / "usr/lib/sysusers.d").iterdir()):
        got = []
        for who in TOOLS:
            top = WORK / f"one-{who}"
            shutil.rmtree(top, ignore_errors=True)
            shutil.copytree(base / "etc", top / "etc")
            r = run(who, 0, f"--root=/tmp/like-setup/one-{who}", "/tmp/like-setup/base/usr/lib/sysusers.d/" + f.name)
            got.append((accounts(top), r.returncode))
        alone[got[0] == got[1]] += 1
        if got[0] != got[1] and alone[False] < 8:
            print("  ", f.name, got[0][1], got[1][1], [(got[0][0].get(k), got[1][0].get(k)) for k in got[0][0].keys() | got[1][0].keys() if got[0][0].get(k) != got[1][0].get(k)][:4])
    print(f"sysusers.d, each file alone: {alone[True]} of {sum(alone.values())} the same")
    bad += alone[False]
    # All of them together, and then their files.
    said = {}
    for who in TOOLS:
        subprocess.run(["cp", "-a", str(base), str(WORK / who)], check=True)
        said[who] = [run(who, 0, f"--root=/tmp/like-setup/{who}")]
    bad += compare("all users and groups", *(accounts(WORK / w) for w in TOOLS))
    # The same users for both, so that what follows compares files only.
    for f in ("passwd", "group"):
        shutil.copy(WORK / "debian/etc" / f, WORK / "bsys/etc" / f)
    for who in TOOLS:
        said[who].append(run(who, 1, "--create", "--boot", f"--root=/tmp/like-setup/{who}"))
    skip = ("/etc/passwd", "/etc/group", "/etc/shadow", "/etc/gshadow", "/etc/.pwd.lock")
    bad += compare("all files", *({k: v for k, v in tree(WORK / w).items() if not k.startswith(skip)} for w in TOOLS))
    print("exit codes:", {w: [p.returncode for p in v] for w, v in said.items()})
    # Old files go, young ones and those that a line protects stay.
    r = random.Random(5)
    now = time.time()
    old = base.parent / "old"
    (old / "etc/tmpfiles.d").mkdir(parents=True)
    (old / "etc/tmpfiles.d/x.conf").write_text("d /t 1777 root root 10d\nx /t/keep*\nX /t/top\nD /r 0755 root root ~5d\nd /m - - - m:3d\ne /g/* - - - aA:7d\nr! /t/gone\nR /t/away\n")
    for top in ("t", "r", "m", "g/a", "g/b"):
        for i in range(120):
            d = old / top
            for _ in range(r.randrange(3)):
                d = d / r.choice(("a", "b", "keep1", "top", "c.d"))
            d.mkdir(parents=True, exist_ok=True)
            p = d / f"{r.choice(('f', 'keepf', '.h'))}{i}"
            p.write_text("x")
            if r.random() < 0.05:
                p.chmod(0o1644)
            os.utime(p, (now - r.randrange(20) * 86400, now - r.randrange(20) * 86400))
    for d, _, _ in os.walk(old, topdown=False):
        os.utime(d, (now - r.randrange(20) * 86400,) * 2)
    # Copying reads the files, and that changes their times, so they are set again on each copy.
    times = {os.path.join(d, n)[len(str(old)):]: os.lstat(os.path.join(d, n)) for d, a, b in os.walk(old) for n in a + b}
    for args in (["--clean"], ["--remove"], ["--remove", "--boot"], ["--create", "--remove", "--clean", "--boot"]):
        for who in TOOLS:
            shutil.rmtree(WORK / f"old-{who}", ignore_errors=True)
            subprocess.run(["cp", "-a", str(old), str(WORK / f"old-{who}")], check=True)
            for n in sorted(times, reverse=True):
                os.utime(str(WORK / f"old-{who}") + n, ns=(times[n].st_atime_ns, times[n].st_mtime_ns))
        for who in TOOLS:
            run(who, 1, *args, f"--root=/tmp/like-setup/old-{who}")
        bad += compare(" ".join(args), *(tree(WORK / f"old-{w}") for w in TOOLS))
    shutil.rmtree(WORK)
    return bad > 0


sys.exit(main())
