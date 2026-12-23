#!/usr/bin/env python3
"""Let systemd and bsys read every system unit of Debian's archive, and compare what they understood.

usage: check/archive_units.py IMAGES ARCHIVE [-v]      ARCHIVE from check/archive.py
"""
import collections, concurrent.futures, os, pathlib, re, shutil, subprocess, sys, tempfile

HERE = pathlib.Path(__file__).resolve().parent.parent
SAME = ["LoadState", "Description", "Type", "Restart", "RestartUSec", "TimeoutStartUSec", "TimeoutStopUSec", "User", "Group", "RemainAfterExit"]
SETS = ["Requires", "Requisite", "Wants", "BindsTo", "PartOf", "Conflicts", "OnFailure"]
OWN = re.compile(r".*\.(slice|mount|automount|swap|device|scope)$|systemd-journald.*|dbus.socket|sysinit.target|basic.target|shutdown.target")
SCRIPT = """mkdir -p /etc/systemd/system; tar -xf /run/t/units.tar -C /etc/systemd/system --skip-old-files; systemctl daemon-reload
xargs -n 200 systemctl show < /run/t/names > /var/log/shown 2>/dev/null; xargs -n 200 systemctl show < /run/t/names > /var/log/shown 2>/dev/null
gzip -1 < /var/log/shown > /dev/vdc; sync; systemctl poweroff
"""


def machine(images, which, folder):
    back = folder.parent / f"{which}.out"
    out = subprocess.run([str(HERE / "check/vm.sh"), images, which, str(folder / "script"), "80", "quiet", str(folder)], capture_output=True, text=True, errors="replace", env={**os.environ, "VM_OUT": str(back)}).stdout
    (folder.parent / f"{which}.console").write_text(out)
    text = subprocess.run(["gzip", "-dc"], stdin=open(back, "rb"), capture_output=True).stdout.decode(errors="replace")
    got = {}
    for block in text.split("\n\n"):
        d = collections.defaultdict(list)
        for l in block.strip().splitlines():
            k, _, v = l.partition("=")
            d[k].append(v)
        if d["Id"]:
            got[d["Id"][0]] = d
    return got


def main():
    images, archive = sys.argv[1], pathlib.Path(sys.argv[2])
    work = pathlib.Path(tempfile.mkdtemp(prefix="bsys-units."))
    folder, flat = work / "t", work / "flat"
    folder.mkdir()
    flat.mkdir()
    names = set()
    for f in sorted(archive.glob("*/**/systemd/system/*")):
        if f.is_file() and not f.is_symlink() and f.suffix in (".service", ".socket", ".timer", ".path", ".target"):
            if not (flat / f.name).exists():
                shutil.copy(f, flat / f.name)
                names.add(f.name.replace("@.", "@x."))
    subprocess.run(["tar", "-cf", str(folder / "units.tar"), "-C", str(flat), "."], check=True)
    (folder / "names").write_text("\n".join(sorted(names)) + "\n")
    (folder / "script").write_text(SCRIPT)
    with concurrent.futures.ThreadPoolExecutor() as pool:
        real, mine = pool.map(lambda w: machine(images, w, folder), ("debian", "bsys"))
    total, wrong, examples = 0, collections.Counter(), collections.defaultdict(list)
    for n, a in sorted(real.items()):
        b = mine.get(n)
        if b is None:
            wrong["missing"] += 1
            examples["missing"].append(n)
            continue
        for k in SAME + SETS + ["ExecStart"]:
            if k not in a and k not in b:
                continue
            total += 1
            if k == "ExecStart":
                x, y = ([re.sub(r"\s+", " ", " ".join(re.search(r"path=(.*?) ; argv\[\]=(.*?) ; ", v).groups())) for v in d.get(k, []) if "path=" in v] for d in (a, b))
            elif k in SETS:
                x, y = ({w for w in " ".join(d.get(k, [])).split() if not OWN.match(w)} for d in (a, b))
                x, y = [f"-{w}" for w in sorted(x - y)], [f"+{w}" for w in sorted(y - x)]
            else:
                x, y = a.get(k, [""]), b.get(k, [""])
            if x != y and not (k in SETS and not x and not y):
                wrong[k] += 1
                examples[k].append(f"{n}: {' '.join(x)} | {' '.join(y)}")
    print(f"{len(real)} units, {total - sum(wrong.values())} of {total} values are the same")
    for k, c in wrong.most_common():
        print(f"{k}: {c}")
        for e in examples[k][: 1000 if "-v" in sys.argv else 5]:
            print("   ", e[:230])
    refused = {n: d["MissingProtection"][0] for n, d in mine.items() if d.get("MissingProtection")}
    print(f"{len(refused)} units don't start, because they ask for a protection that bsys can't give:")
    for n, w in sorted(refused.items()):
        print("   ", n, w[:200])
    left = collections.Counter(w for d in mine.values() for w in " ".join(d.get("NotApplied", [])).split())
    print("read but not applied:", ", ".join(f"{k} {c}" for k, c in left.most_common(70)))


main()
