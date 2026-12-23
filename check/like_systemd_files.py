#!/usr/bin/env python3
"""Read every unit file of this machine with systemd and with bsys, and compare what they understood.

usage: sudo check/like_systemd_files.py [-v]      on a machine that runs systemd
"""
import collections, os, pathlib, re, shutil, subprocess, sys

HERE = pathlib.Path(__file__).resolve().parent.parent
D = pathlib.Path("/tmp/bsys-files")
SAME = ["LoadState", "Description", "FragmentPath", "Type", "Restart", "RestartUSec", "TimeoutStartUSec", "TimeoutStopUSec", "User", "Group", "RemainAfterExit", "UnitFileState", "Documentation"]
SETS = ["DropInPaths", "Requires", "Requisite", "Wants", "BindsTo", "PartOf", "Conflicts", "Before", "After", "OnFailure"]
# What systemd adds by itself for things bsys does in another way: slices, mounts, its own log socket.
OWN = re.compile(r".*\.(slice|mount|automount|swap|device|scope)$|systemd-journald.*|systemd-tmpfiles-setup.service|run-credentials.*")


def show(ctl, env, names):
    text = subprocess.run([ctl, "show", *names], capture_output=True, text=True, env={**os.environ, **env}, timeout=50).stdout
    out = {}
    for block in text.split("\n\n"):
        d = collections.defaultdict(list)
        for l in block.strip().splitlines():
            k, _, v = l.partition("=")
            d[k].append(v)
        if d["Id"]:
            out[d["Id"][0]] = d
    return out


def commands(d):
    return [re.sub(r"\s+", " ", " ".join(re.search(r"path=(.*?) ; argv\[\]=(.*?) ; ", v).groups())) for v in d.get("ExecStart", []) if "path=" in v]


def main():
    subprocess.run(["systemctl", "stop", "bsys-bsys-files"], capture_output=True)
    shutil.rmtree(D, ignore_errors=True)
    (D / "empty").mkdir(parents=True)
    names = set()
    for top in ("/usr/lib/systemd/system", "/etc/systemd/system"):
        for p in pathlib.Path(top).iterdir():
            if p.suffix in (".service", ".socket", ".timer", ".target", ".path") and "@." not in p.name:
                names.add(p.name)
    names = sorted(names)
    ctl = D / "systemctl"
    os.symlink(HERE / "out/bsys", ctl)
    env = {"BSYS_RUN": f"{D}/run", "BSYS_LOG": f"{D}/log"}
    subprocess.run(["systemd-run", "-q", "--unit", "bsys-bsys-files", "-p", "Delegate=yes", "-E", f"BSYS_RUN={D}/run", "-E", f"BSYS_LOG={D}/log",
                    str(HERE / "out/init"), str(HERE / "out/bsys"), "manager", "no-such-unit.target"], check=True)
    while not (D / "run/control").exists():
        pass
    # The first look loads them all; only then does each know who comes after it.
    show(ctl, env, names)
    real, mine = show("systemctl", {}, names), show(ctl, env, names)
    subprocess.run(["systemctl", "stop", "bsys-bsys-files"])
    total, wrong = 0, collections.Counter()
    examples = collections.defaultdict(list)
    for n, a in real.items():
        b = mine.get(n)
        if b is None:
            wrong["missing"] += 1
            examples["missing"].append(n)
            continue
        for k in SAME + SETS + ["ExecStart"]:
            if k not in a:
                continue
            total += 1
            if k == "ExecStart":
                x, y = commands(a), commands(b)
            elif k in SETS:
                x = sorted({w for w in " ".join(a[k]).split() if not OWN.match(w)})
                y = sorted({w for w in " ".join(b.get(k, [])).split() if not OWN.match(w)})
                if x != y:
                    x, y = [f"only systemd: {' '.join(sorted(set(x) - set(y)))}"], [f"only bsys: {' '.join(sorted(set(y) - set(x)))}"]
            else:
                x, y = a[k], b.get(k, [""])
            if x != y:
                wrong[k] += 1
                examples[k].append(f"{n}: {' '.join(x)} | {' '.join(y)}")
    print(f"{len(real)} units, {total - sum(wrong.values())} of {total} values are the same")
    for k, c in wrong.most_common():
        print(f"{k}: {c}")
        for e in examples[k][: 1000 if "-v" in sys.argv else 4]:
            print("   ", e[:300])
    left = collections.Counter(w for d in mine.values() for w in " ".join(d.get("NotApplied", [])).split())
    print("read but not applied yet:", ", ".join(f"{k} {c}" for k, c in left.most_common(60)))


main()
