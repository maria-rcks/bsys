#!/usr/bin/env python3
"""Seconds from the kernel's start until each server answers: the same Debian with systemd and with bsys.

usage: bench/boot.py IMAGES [ROUNDS]      IMAGES from check/vm-images.sh; one machine at a time, in random order
"""
import collections, os, pathlib, random, re, shutil, statistics, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor

here = pathlib.Path(__file__).resolve().parent.parent
rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 5
# The very first start of an image does work that never comes again: systemd builds the linker's cache,
# its message catalog and the machine's number, and bsys learns what a start reads. So both are
# measured, and "later" is what counts on a machine that lives.
got = {(n, k): collections.defaultdict(list) for n in ("debian", "bsys") for k in ("first", "later")}
work = pathlib.Path(tempfile.mkdtemp(prefix="boot."))
(work / "once.sh").write_text("sleep 8; systemctl poweroff\n")


def once(name):
    subprocess.run([str(here / "check/vm.sh"), sys.argv[1], name, str(work / "once.sh"), "60", "quiet"], capture_output=True, env={**os.environ, "VM_KEEP": str(work / f"{name}.qcow2")})


with ThreadPoolExecutor(2) as p:
    list(p.map(once, ("debian", "bsys")))
for r in range(rounds):
    turn = list(got)
    random.Random(r).shuffle(turn)
    for name, kind in turn:
        env = {**os.environ, **({"VM_BASE": str(work / f"{name}.qcow2")} if kind == "later" else {})}
        out = subprocess.run([str(here / "check/vm.sh"), sys.argv[1], name, "/dev/null", "45", "quiet vmclock"], capture_output=True, text=True, errors="replace", env=env).stdout
        m = re.search(r"CLOCK (.*)", out)
        if not m:
            print(f"{name}, {kind}: no answer\n{out[-600:]}")
            continue
        for k, v in re.findall(r"(\w+)=([\d.]+)", m.group(1)):
            got[name, kind][k].append(float(v))
shutil.rmtree(work)
print(f"{rounds} rounds, median (slowest)")
for kind in ("later", "first"):
    for k in got["debian", kind]:
        print(f"{kind:6}{k:12}" + "".join(f"  {n} {statistics.median(v[k]):.2f} ({max(v[k]):.2f})" for (n, q), v in got.items() if q == kind and v[k]))
