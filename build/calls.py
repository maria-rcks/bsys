#!/usr/bin/env python3
"""Write src/calls.blood: the numbers of Linux's system calls, and the groups that unit files name.

usage: build/calls.py GROUPS > src/calls.blood
GROUPS is what `systemd-analyze syscall-filter` prints on the Debian that bsys has to match. The
numbers come from the kernel's own headers on this machine.
"""
import re, sys


def numbers(bits):
    return {n: int(v) for n, v in re.findall(r"#define __NR_(\w+) (\d+)", open(f"/usr/include/x86_64-linux-gnu/asm/unistd_{bits}.h").read())}


x64, x86 = numbers(64), numbers(32)
groups, name = {}, None
for l in open(sys.argv[1]):
    l = l.rstrip()
    if l.startswith("@"):
        name = l
        groups[name] = []
    elif name and l.startswith("    ") and not l.strip().startswith("#"):
        groups[name].append(l.strip())
print("/// Written by build/calls.py. The numbers of Linux's system calls, and the groups that unit files name.\nnamespace bsys\n")
print("/// Each line: a call, its number for 64-bit programs, and for 32-bit ones; `-` where there is none.")
print('const CALLS: str = """')
for n in sorted(x64.keys() | x86.keys()):
    print(f"    {n} {x64.get(n, '-')} {x86.get(n, '-')}")
print('    """\n')
print("/// Each line: a group and what is in it, which can be other groups. From systemd, LGPL-2.1-or-later: see THIRD-PARTY.md.")
print('const CALL_GROUPS: str = """')
for g, m in groups.items():
    if g != "@known":
        print(f"    {g} {' '.join(m)}")
print('    """')
