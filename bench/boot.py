#!/usr/bin/env python3
"""Seconds from the kernel's start until each server answers: the same Debian with systemd and with bsys.

usage: bench/boot.py IMAGES [ROUNDS]      IMAGES from check/vm-images.sh; one machine at a time, interleaved
"""
import collections, pathlib, re, statistics, subprocess, sys

here = pathlib.Path(__file__).resolve().parent.parent
rounds = int(sys.argv[2]) if len(sys.argv) > 2 else 5
got = {"debian": collections.defaultdict(list), "bsys": collections.defaultdict(list)}
for r in range(rounds):
    for name in list(got)[:: 1 if r % 2 else -1]:
        out = subprocess.run([str(here / "check/vm.sh"), sys.argv[1], name, "/dev/null", "45", "quiet vmclock"], capture_output=True, text=True, errors="replace").stdout
        m = re.search(r"CLOCK (.*)", out)
        if not m:
            print(f"{name}: no answer\n{out[-600:]}")
            continue
        for k, v in re.findall(r"(\w+)=([\d.]+)", m.group(1)):
            got[name][k].append(float(v))
print(f"{rounds} rounds, median (slowest)")
for k in got["debian"]:
    print(f"{k:12}" + "".join(f"  {n} {statistics.median(v[k]):.2f} ({max(v[k]):.2f})" for n, v in got.items() if v[k]))
