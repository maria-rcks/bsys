#!/usr/bin/env python3
"""Read real packages with Debian's dpkg-deb and with bsys, and compare; and compare versions.

usage: check/like_deb.py FOLDER_OF_DEBS PACKAGES_FILE
"""
import concurrent.futures, hashlib, itertools, os, pathlib, random, re, subprocess, sys, time

here = pathlib.Path(__file__).resolve().parent.parent
tool = pathlib.Path("/tmp/bsys-dpkg-deb")
tool.unlink(missing_ok=True)
tool.symlink_to(here / "out/bsys")
os.makedirs("/tmp/bsys-names", exist_ok=True)
for n in ("dpkg-deb", "dpkg"):
    p = pathlib.Path("/tmp/bsys-names") / n
    p.unlink(missing_ok=True)
    p.symlink_to(here / "out/bsys")


def out(prog, *a):
    p = subprocess.run([prog, *a], capture_output=True)
    return p.returncode, hashlib.sha256(p.stdout).hexdigest(), p.stdout[:300], p.stderr[:200]


def one(f):
    bad = []
    for a in ("-c", "-f", "--ctrl-tarfile", "--fsys-tarfile"):
        x, y = out("/usr/bin/dpkg-deb", a, str(f)), out("/tmp/bsys-names/dpkg-deb", a, str(f))
        if x[:2] != y[:2]:
            bad.append((f.name, a, x, y))
    return bad


debs = sorted(pathlib.Path(sys.argv[1]).glob("*.deb"))
with concurrent.futures.ThreadPoolExecutor(8) as pool:
    bad = [b for r in pool.map(one, debs) for b in r]
print(f"archives: {len(debs) * 4 - len(bad)} of {len(debs) * 4} answers the same")
for b in bad[:6]:
    print("  ", b)
for name in ("/usr/bin/dpkg-deb", "/tmp/bsys-names/dpkg-deb", "/usr/bin/dpkg-deb", "/tmp/bsys-names/dpkg-deb"):
    t = time.perf_counter()
    for f in debs:
        subprocess.run([name, "--fsys-tarfile", str(f)], stdout=subprocess.DEVNULL)
    print(f"   {name}: {time.perf_counter() - t:.2f} s for all of them, one after the other")
r = random.Random(3)
vs = sorted(set(re.findall(r"^Version: (.*)", open(sys.argv[2]).read(), re.M)))
pairs = [(r.choice(vs), r.choice(vs)) for _ in range(300)] + [(a, b) for a, b in zip(vs, vs[1:])][:: max(1, len(vs) // 700)]
odd = ["1.0", "1.0-0", "1.0-1", "1.0~", "1.0~~", "1.0+", "1:0", "0:1.0", "1.0a", "1.0.", "1.00", "1.0-1~", "a", "1-", "1.0-a", "1.0-1+b1", "1.0-1+b10"]
pairs += list(itertools.product(odd, odd))
wrong = 0
for a, b in pairs:
    x, y = (subprocess.run([n, "--compare-versions", a, "lt", b], capture_output=True).returncode for n in ("/usr/bin/dpkg", "/tmp/bsys-names/dpkg"))
    if x != y:
        wrong += 1
        if wrong < 9:
            print("  ", a, "lt", b, "dpkg", x, "bsys", y)
print(f"versions: {len(pairs) - wrong} of {len(pairs)} the same")
