#!/usr/bin/env python3
"""Ask Debian's dpkg-query, dpkg-divert and dpkg-statoverride and those of bsys the same questions.

usage: check/like_query.py DEBIAN_FOLDER
Reads the folder's database. Changes go to copies of it.
"""
import concurrent.futures, os, pathlib, random, re, shutil, subprocess, sys, tempfile

here = pathlib.Path(__file__).resolve().parent.parent
db = pathlib.Path(sys.argv[1]) / "var/lib/dpkg"
w = pathlib.Path(tempfile.mkdtemp(prefix="like-query."))
for n in ("dpkg-query", "dpkg-divert", "dpkg-statoverride"):
    (w / n).symlink_to(here / "out/bsys")
ENV = {"PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8", "DPKG_ROOT": "/nowhere"}
r = random.Random(5)


def ask(who, tool, args, admin):
    p = subprocess.run([f"{who}/{tool}", f"--admindir={admin}", *args], env=ENV, capture_output=True, text=True, errors="replace")
    return p.returncode, p.stdout, p.stderr


def same(args):
    a, b = ask("/usr/bin", "dpkg-query", args, db), ask(w, "dpkg-query", args, db)
    if args[0] in ("-c", "--control-list"):
        a, b = ((x[0], sorted(x[1].splitlines()), x[2]) for x in (a, b))
    if args[0] == "-S":  # which of several packages comes first has no order
        a, b = ((x[0], sorted(", ".join(sorted(l.split(": ")[0].split(", "))) + ": " + l.split(": ", 1)[-1] for l in x[1].splitlines()), x[2]) for x in (a, b))
    return a == b, args, a, b


names = sorted(re.findall(r"^Package: (.*)", (db / "status").read_text(), re.M))
some = r.sample(names, 40)
paths = [r.choice([l for l in f.read_text().splitlines() if l != "/."] or ["/"]) for f in r.sample(sorted((db / "info").glob("*.list")), 40)]
qs = [["-l"], ["-W"], ["-l", "lib*"], ["-l", "nothing-like-it"], ["-W", "nothing-like-it", "bash"], ["-S", "/bin/sh", "/usr"], ["-S", "bin/bash"], ["-S", "/lib64/ld-linux-x86-64.so.2"], ["-S", "/nothing"], ["-L", "nothing"], ["-L", "libc6"], ["-L", "libc6", "bash"], ["-s", "nothing"], ["-s"], ["-S", "*/sh"], ["-S", "/usr/bin/"], ["--control-list", "bash"], ["--control-show", "bash", "md5sums"], ["-c", "libc6"], ["-c", "libc6", "postinst"]]
fields = "binary:Package binary:Summary db:Status-Abbrev db:Status-Want db:Status-Status db:Status-Eflag db-fsys:Files db-fsys:Last-Modified source:Package source:Version source:Upstream-Version Package Version Status Conffiles Architecture Multi-Arch Depends Description Installed-Size Nothing Maintainer Section Essential Homepage Source Provides Important".split()
qs += [["-W", "-f", "${Package}: ${" + f + "}\\n"] for f in fields]
qs += [["-W", "-f=[${" + r.choice(fields) + ";" + str(r.randint(-30, 30)) + "}]\\t\\$x\\\\ ${Version}\\n"] for _ in range(20)]
qs += [["-s", n] for n in some] + [["-L", n] for n in some[:20]] + [["-S", p] for p in paths] + [["-S", p.split("/")[-1]] for p in paths[:12]]
with concurrent.futures.ThreadPoolExecutor(12) as pool:
    res = list(pool.map(same, qs))
bad = [x for x in res if not x[0]]
print(f"questions: {len(res) - len(bad)} of {len(res)} answers the same")
for _, args, a, b in bad[:8]:
    print("  ", args, a[0], b[0], repr(a[2][:150]), repr(b[2][:150]))
    x, y = (v[1].splitlines() if isinstance(v[1], str) else v[1] for v in (a, b))
    for i, (p, q) in enumerate(zip(x + [""] * len(y), y + [""] * len(x))):
        if p != q:
            print("     dpkg", repr(p[:150])), print("     bsys", repr(q[:150]))
            break

copies = {}
for who in ("/usr/bin", w):
    copies[who] = w / ("a" if who == w else "b")
    copies[who].mkdir()
    for f in ("diversions", "statoverride", "status"):
        shutil.copy(db / f, copies[who] / f)
    (copies[who] / "info").mkdir()
files = ["/usr/bin/x", "/usr/bin/y", "/etc/z", "/usr/bin/x.distrib", "/lib64/ld-linux-x86-64.so.2"]
good = total = 0
for _ in range(400):
    f = r.choice(files)
    if r.random() < 0.6:
        by = r.choice([["--local"], ["--package", "bash"], ["--package", "libc6"], []])
        to = r.choice([[], ["--divert", f + ".real"], ["--divert", r.choice(files)]])
        cmd = r.choice([["--add"], ["--remove"], [], ["--list"], ["--truename"], ["--listpackage"]])
        q = ("dpkg-divert", ["--no-rename", *by, *to, *cmd, f] if cmd[:1] not in (["--list"],) else [*cmd, r.choice(["*", f, "*sh*"])])
    else:
        cmd = r.choice(["--add", "--remove", "--list"])
        force = r.choice([[], ["--force-all"], ["--quiet"]])
        q = ("dpkg-statoverride", [*force, cmd, *([r.choice(["root", "#0", "nosuch", "#77"]), r.choice(["root", "adm", "#5"]), r.choice(["755", "4755", "0644", "9"])] if cmd == "--add" else []), f])
    a, b = (ask(who, *q, copies[who]) for who in ("/usr/bin", w))
    fa, fb = ([sorted((copies[who] / f).read_text().splitlines()) for f in ("diversions", "statoverride")] for who in ("/usr/bin", w))
    total += 1
    if "--list" in q[1]:  # dpkg's order is that of a hash table
        a, b = ((x[0], sorted(x[1].splitlines()), x[2]) for x in (a, b))
    if a == b and fa == fb:
        good += 1
    else:
        if total - good < 8:
            print("  ", *q, *("" if x == y else f"{x!r:.300} | {y!r:.300}" for x, y in zip(a, b)), "files same" if fa == fb else [x for x in fa + fb if (x in fa) != (x in fb)])
        for f in ("diversions", "statoverride"):
            shutil.copy(copies["/usr/bin"] / f, copies[w] / f)
print(f"diversions and overrides: {good} of {total} steps the same")
