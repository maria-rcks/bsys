#!/usr/bin/env python3
"""Make the README's picture and its sentences from docs/numbers.md and STATUS.md, so that all three say the same.

usage: python3 bench/picture.py      after one of them has new numbers
"""
import html, pathlib, re
from races import races, words

here = pathlib.Path(__file__).resolve().parent.parent
tables = {}
for part in (here / "docs/numbers.md").read_text().split("\n\n"):
    lines = [[c.strip() for c in l.strip("|").split("|")] for l in part.splitlines() if l.startswith("|")]
    if len(lines) > 2 and lines[0][1] == "bsys":
        tables[lines[0][0]] = lines[0][1:], {l[0]: l[1:] for l in lines[2:]}


def value(cell):
    m = re.fullmatch(r"\**([\d,.]+)\**", cell)
    return float(m[1].replace(",", "")) if m else None


NAMES = {"openrc": "OpenRC", "busybox": "BusyBox", "horust": "Horust"}


def test(title, unit, table, row):
    who, rows = tables[next(t for t in tables if t.startswith(table))]
    return title, unit, {NAMES.get(w, w): value(c) for w, c in zip(who, rows[row]) if value(c) is not None}


debian = re.search(r"\| Kernel start until SSH answers \| \**([\d.]+) s\S* \S+ \| \**([\d.]+) s", (here / "STATUS.md").read_text()).groups()
status = (here / "STATUS.md").read_text()


def pair(prefix, unit, factor, other="systemd"):
    line = next(line for line in status.splitlines() if line.startswith("| " + prefix))
    cells = line.split("|")[2:4]
    data = {}
    for name, cell in zip(("bsys", other), cells):
        amount, scale = cell.replace("**", "").split()[:2]
        assert scale == unit
        data[name] = float(amount) * factor
    return data


tests = [
    test("Start until SSH answers", "ms", "Until SSH answers, ms from", "20 services"),
    ("The same in a whole Debian 13", "ms", {w: 1000 * float(v) for w, v in zip(("bsys", "systemd"), debian)}),
    ("Whole Debian 13 memory", "MB", pair("Memory of everything each brings", "MB", 1)),
    ("Search 884 MB of log, warm", "ms", pair("a word |", "s", 1000, "journalctl")),
    test("Turn the machine off", "ms", "Until the machine is off", "20 services"),
    test("Last of 200 services, after the kernel", "ms", "Until the last service runs, ms after", "200 services"),
    test("Memory with 20 services", "KB", "While running, 20 services", "memory of its processes, KB"),
    test("Size on disk", "KB", "On disk", "what a machine with it needs"),
    test("Last of 20 services on a slow disk", "ms", "Until the last service runs, ms after",
         "20 services, slow disk (25 MB/s, 400 requests/s)"),
    test("Restart 200 services at once", "ms", "While running, 200 services", "restart all, ms"),
]
for mode, svg in races("bsys", tests).items():
    (here / f"docs/numbers-{mode}.svg").write_text(svg)

# Each test counts once. Bold is the best and whatever lies within the spread of the best. Starts count
# without the kernel's own part, where differences show best. The number of processes says nothing
# about good or bad, and how long to wait after a crash is a setting of each service.
won = tied = lost = 0
for title, (who, rows) in tables.items():
    if "ms from the kernel's start" in title:
        continue
    for name, cells in rows.items():
        if name in ("its processes", "a killed service runs again after, ms"):
            continue
        best = [w for w, c in zip(who, cells) if c.startswith("**")]
        if "bsys" not in best: lost += 1
        elif len(best) == 1: won += 1
        else: tied += 1
p = here / "README.md"
s = p.read_text()
s = re.sub(r'(<img src="docs/numbers-light.svg" alt=")[^"]*', lambda m: m[1] + html.escape(words(tests)), s)
s, n = re.subn(r"Fastest or smallest in \d+ of \d+ tests, tied in \d+, behind in \d+\.", f"Fastest or smallest in {won} of {won + tied + lost} tests, tied in {tied}, behind in {lost}.", s)
if n != 1: raise SystemExit("README.md has no sentence with the count")
p.write_text(s)
print(won, tied, lost, "\n" + words(tests))
