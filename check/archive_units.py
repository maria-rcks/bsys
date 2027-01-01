#!/usr/bin/env python3
"""Let systemd and bsys read every system unit of Debian's archive, and compare what they understood.

usage: check/archive_units.py IMAGES ARCHIVE [-v]      ARCHIVE from check/archive.py
       check/archive_units.py IMAGES ARCHIVE --start [-v]
With --start bsys starts every service with its own settings and /usr/bin/true as its program: on Debian's kernel and, with
VM_KERNEL=FILE, on that one too. What doesn't start there is tried again with X-BsysUnprotected=yes.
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


# What belongs to the program and not to its protection is left out.
DROP = re.compile(
    r"Exec(StartPre|StartPost|Condition|Stop|StopPost|Reload|Search.*)|Environment.*|PassEnvironment|UnsetEnvironment|WorkingDirectory|Root.*|Type|BusName|PIDFile|Restart.*|Timeout.*|Watchdog.*"
    r"|RemainAfterExit|NotifyAccess|Sockets|Standard.*|TTY.*|Syslog.*|Load.*|SetCred.*|ImportCred.*|PAMName|RuntimeMax.*|Slice|KillMode|KillSignal|SendSIG.*|SuccessExit.*|FileDescriptor.*|GuessMainPID"
    r"|Start.*|.*Action|OOMPolicy|Delegate|Memory(Max|High|Low|Min|Limit|Swap.*)|CPU(Quota|Weight|Shares|Accounting).*|Tasks.*|IO(Weight|Read|Write).*|NonBlocking|FinalKill.*|UtmpI.*|ExitType|RestartKill.*|Log.*|X-.*")
PATHS = re.compile(r"(ReadWrite|ReadOnly|Inaccessible|Bind|BindReadOnly|NoExec|Exec)(Paths|Directories)")
START = r"""import os, re, subprocess, time
D = "/etc/systemd/system"
run = lambda *a: subprocess.run(a, capture_output=True, text=True, errors="replace")
run("tar", "-xf", "/run/t/services.tar", "-C", D)
names, users, groups, paths = (open("/run/t/" + n).read().split("\n") for n in ("services", "users", "groups", "paths"))
have = [{l.split(":")[0] for l in open(f)} for f in ("/etc/passwd", "/etc/group")]
with open("/etc/passwd", "a") as p, open("/etc/group", "a") as g:
    for n, u in enumerate(users + groups, 20000):
        if not u or "%" in u: continue
        if n - 20000 < len(users) and u not in have[0]: p.write(f"{u}:x:{n}:{n}::/:/usr/sbin/nologin\n")
        if u not in have[1]: g.write(f"{u}:x:{n}:\n"); have[1].add(u)
for p in paths:
    if p.startswith("/") and "%" not in p and not os.path.exists(p):
        try: os.makedirs(p)
        except OSError: pass
part, parts = map(int, re.search(r"part=(\d+)/(\d+)", open("/proc/cmdline").read()).groups())
names = [n for i, n in enumerate(names) if n and i % parts == part]
def start(names, kind):
    off = [n for n in names if run("systemctl", "start", n).returncode != 0]
    out.writelines(f"{kind}\t{n}\tstarted\n" for n in names if n not in off)
    # The log is a moment behind.
    time.sleep(2)
    for n in off:
        said = [l for l in run("journalctl", "-u", n, "-o", "cat", "-n", "12", "--no-pager").stdout.split("\n") if "bsys: " in l or "Not started, because" in l]
        out.write(f"{kind}\t{n}\t{said[-1].split('because ')[-1].removeprefix('bsys: ') if said else 'its program failed'}\n")
    return off
with open("/var/log/started", "w") as out:
    run("systemctl", "daemon-reload")
    off = start(names, "strict")
    for n in off: os.makedirs(f"{D}/{n}.d", exist_ok=True); open(f"{D}/{n}.d/allow.conf", "w").write("[Service]\nX-BsysUnprotected=yes\n")
    run("systemctl", "daemon-reload")
    start(off, "switch")
"""


def start(images, archive, loud):
    work = pathlib.Path(tempfile.mkdtemp(prefix="bsys-start."))
    folder, flat = work / "t", work / "flat"
    folder.mkdir()
    flat.mkdir()
    files, users, groups, paths = {}, set(), set(), set()
    for f in sorted(archive.glob("*/**/systemd/system/*.service")):
        if f.is_file() and not f.is_symlink():
            files.setdefault(f.name, f)
    names = {}
    for n, f in files.items():
        text = re.sub(r"\\\n", " ", "\n".join(l for l in f.read_text(errors="replace").split("\n") if not l.lstrip().startswith(("#", ";"))))
        part, keep, how = "", [], None
        for l in map(str.strip, text.split("\n")):
            if l.startswith("["):
                part = l
            if part != "[Service]" or "=" not in l:
                continue
            k, v = (x.strip() for x in l.split("=", 1))
            if k == "ExecStart" and v and how is None:
                how = re.sub("[-@:]", "", re.match(r"[-@:+!|]*", v)[0])
            if k == "ExecStart" or DROP.fullmatch(k):
                continue
            v = re.sub("%[iIj]", "x", v)
            keep.append(f"{k}={v}")
            if k == "User" and not v.isdigit():
                users.add(v)
            if k in ("Group", "SupplementaryGroups"):
                groups |= {x for x in v.split() if not x.isdigit()}
            if PATHS.fullmatch(k):
                paths |= {x.lstrip("-+").split(":")[0] for x in v.split()}
        names[f"t{len(names)}.service"] = n
        (flat / f"t{len(names) - 1}.service").write_text("[Service]\n" + "\n".join(keep) + f"\nType=oneshot\nExecStart={how or ''}/usr/bin/true\n")
    subprocess.run(["tar", "-cf", str(folder / "services.tar"), "-C", str(flat), "."], check=True)
    for k, v in (("services", names), ("users", users), ("groups", groups), ("paths", paths)):
        (folder / k).write_text("\n".join(sorted(v)))
    (folder / "start.py").write_text(START)
    (folder / "script").write_text("python3 -I /run/t/start.py; cat /var/log/started > /dev/vdc; sync; systemctl poweroff\n")
    kernels = ["", os.environ["VM_KERNEL"]] if os.environ.get("VM_KERNEL") else [""]

    def one(job):
        kernel, part = job
        back = work / f"{'other' if kernel else 'debian'}.{part}"
        out = subprocess.run([str(HERE / "check/vm.sh"), images, "bsys", str(folder / "script"), "300", f"quiet part={part}/2", str(folder)], capture_output=True, text=True, errors="replace", env={**os.environ, "VM_OUT": str(back), "VM_KERNEL": kernel}).stdout
        back.with_suffix(f".{part}.console").write_text(out)
        return [l.split("\t") for l in back.read_bytes().rstrip(b"\0").decode(errors="replace").splitlines()]

    good = True
    with concurrent.futures.ThreadPoolExecutor(2) as pool:
        got = list(pool.map(one, [(k, p) for k in kernels for p in (0, 1)]))
    for i, k in enumerate(kernels):
        said = {(a, names[b]): c for a, b, c in got[2 * i] + got[2 * i + 1]}
        strict = {n: w for (a, n), w in said.items() if a == "strict"}
        off = {n: w for n, w in strict.items() if w != "started"}
        still = {n: w for (a, n), w in said.items() if a == "switch" and w != "started"}
        print(f"{k or 'the kernel of the image'}: {len(strict) - len(off)} of {len(names)} services start, {len(off)} are refused, {len(still)} of them also with X-BsysUnprotected=yes")
        if len(strict) != len(names):
            good = False
            print(f"    NOT FINISHED: {len(names) - len(strict)} were never tried, see {work}")
        for title, which in (("refused", off), ("refused with the switch", still)):
            why = collections.defaultdict(list)
            for n, w in which.items():
                m = re.match(r"(.*?) can't be put in place: (.*)", w)
                why[m[2] if m else re.sub(r"'.*?'|/\S+", "..", w)].append(n)
            for w, l in sorted(why.items(), key=lambda x: -len(x[1])):
                print(f"    {title}: {len(l):4}  {w[:170]}{'  ' + ' '.join(l) if loud or len(l) < 6 else ''}")
    return 0 if good else 1


def main():
    if "--start" in sys.argv:
        sys.exit(start(sys.argv[1], pathlib.Path(sys.argv[2]), "-v" in sys.argv))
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
