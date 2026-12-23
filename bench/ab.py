#!/usr/bin/env python3
"""Two or more versions, or init systems, in turn on the same machine: is the difference real?

usage: bench/ab.py IMAGE_FOLDER CASE ROUNDS NAME=INIT:DISK ...      such as  old=bsys:/tmp/old.img busybox=busybox:/tmp/new.img
Prints the median of each row after the kernel, and in how many of the rounds each one beat the first.
"""
import os, pathlib, subprocess, sys, tempfile, statistics
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import inits
from concurrent.futures import ThreadPoolExecutor

images, case, rounds = sys.argv[1], sys.argv[2], int(sys.argv[3])
who = [(a.split("=")[0], *a.split("=")[1].split(":")) for a in sys.argv[4:]]
d = tempfile.mkdtemp(prefix="ab.")


def disk(new, old, kind):
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-F", kind, "-b", old, new], check=True)


def ready(x):
    name, init, img = x
    disk(f"{d}/{name}", img, "raw")
    plain = {"20": "20", "200": "200", "0": "bare", "20-hang": "hang", "20-plain": "20-plain", "200-plain": "200-plain"}[f"{inits.CASES[case][0]}{inits.CASES[case][1]}"]
    for _ in range(2):
        inits.boot(images, f"{d}/{name}", init, plain, 40, words="stay=8")


with ThreadPoolExecutor(4) as p:
    list(p.map(ready, who))
res = {w[0]: [] for w in who}
for r in range(rounds):
    for name, init, _ in who[r % len(who):] + who[: r % len(who)]:
        disk(f"{d}/run", f"{d}/{name}", "qcow2")
        x, text = inits.boot(images, f"{d}/run", init, case, 60)
        if "boot_last" in x:
            res[name].append((x["boot_last"] - x["boot_init"], x["boot_ssh"] - x["boot_init"], x["boot_cpu"], x.get("off", -1)))
        else:
            print(name, "did not start:", text[-800:])
first = res[who[0][0]]
for name, v in res.items():
    out = f"{case:10} {name:10}"
    for k, t in enumerate(("last", "ssh", "cpu", "off")):
        c = [x[k] for x in v]
        won = sum(a[k] < b[k] for a, b in zip(v, first))
        out += f"  {t} {statistics.median(c):6.1f} ({min(c):.0f}..{max(c):.0f}" + ("" if v is first else f", {won}/{len(v)}") + ")"
    print(out)
subprocess.run(["rm", "-r", d])
