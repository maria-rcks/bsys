#!/usr/bin/env python3
"""Every init system as process 1 of the same machine, one boot at a time, in turn.

usage: bench/inits.py IMAGE_FOLDER [--case NAME ...] [--init NAME ...] [--rounds N] [--jobs N] [--raw FILE] [--show]
IMAGE_FOLDER comes from bench/vm/image.py. Without --case it runs all of them.
"""
import argparse, collections, concurrent.futures, json, os, pathlib, re, select, statistics, subprocess, tempfile, time

INITS = ["bsys", "systemd", "dinit", "runit", "s6", "openrc", "busybox", "rustysd", "horust"]
# name: services, kind, processors, memory, words for `first`, more for qemu, what happens to the disk
CASES = {
    "bare": (0, "", 4, 2048, "do=boot", [], ""),
    "20": (20, "", 4, 2048, "do=boot", [], ""),
    "200": (200, "", 4, 2048, "do=boot", [], ""),
    "20-plain": (20, "-plain", 4, 2048, "do=boot", [], ""),
    "200-plain": (200, "-plain", 4, 2048, "do=boot", [], ""),
    "20-bare": (20, "-plain-bare", 4, 2048, "do=boot", [], ""),
    "200-bare": (200, "-plain-bare", 4, 2048, "do=boot", [], ""),
    "slow-disk": (20, "", 4, 2048, "do=boot", ["throttle"], ""),
    "1-cpu": (20, "", 1, 2048, "do=boot", [], ""),
    "2-cpu": (20, "", 2, 2048, "do=boot", [], ""),
    "16-cpu": (20, "", 16, 2048, "do=boot", [], ""),
    "512-mb": (20, "", 4, 512, "do=boot", [], ""),
    "first": (20, "", 4, 2048, "do=boot", [], "new"),
    "first-keys": (20, "", 4, 2048, "do=boot", [], "keys"),
    "power-cut": (20, "", 4, 2048, "do=boot", [], "cut"),
    "hang": (20, "-hang", 4, 2048, "do=boot", [], ""),
    "real": (6, "-real", 4, 2048, "do=boot ask=1", [], ""),
    "real-slow-disk": (6, "-real", 4, 2048, "do=boot ask=1", ["throttle"], ""),
    "real-first": (6, "-real", 4, 2048, "do=boot ask=1", [], "new"),
    "real-2-cpu": (6, "-real", 2, 2048, "do=boot ask=1", [], ""),
    "trace": (20, "", 4, 2048, "do=trace", [], ""),
    "full-20": (20, "", 4, 2048, "do=full", [], ""),
    "full-200": (200, "", 4, 2048, "do=full", [], ""),
    "full-200-plain": (200, "-plain", 4, 2048, "do=full", [], ""),
    "full-20-plain": (20, "-plain", 4, 2048, "do=full", [], ""),
    "full-20-bare": (20, "-plain-bare", 4, 2048, "do=full", [], ""),
    "full-200-bare": (200, "-plain-bare", 4, 2048, "do=full", [], ""),
}


NEW = ("new", "keys")


def boot(images, disk, init, case, limit=90, cut=False, words=""):
    n, kind, cpus, mem, do, more, _ = CASES[case]
    drive = f"file={disk},if=none,id=d,cache=unsafe,discard=unmap"
    if "throttle" in more:  # like a slow memory card: 25 MB and 400 requests a second
        drive += ",throttling.bps-total=26214400,throttling.iops-total=400"
    # All memory from the start: else the host looks for it when the machine first touches it, and that stopped
    # whole machines for up to 0.4 s in the middle of a measurement.
    t = time.perf_counter()
    p = subprocess.Popen(["qemu-system-x86_64", "-enable-kvm", "-cpu", "host", "-smp", str(cpus), "-m", str(mem), "-mem-prealloc", "-nographic", "-no-reboot", "-nodefaults", "-serial", "stdio", "-kernel", f"{images}/vmlinuz", "-initrd", f"{images}/initrd",
                          "-append", f"console=ttyS0 quiet panic=-1 bench={init}/{n}{kind} n={n} {do} {words}", "-drive", drive, "-device", "virtio-blk-pci,drive=d"], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text, off = b"", None
    os.set_blocking(p.stdout.fileno(), False)
    while p.poll() is None and time.perf_counter() - t < limit:
        if select.select([p.stdout], [], [], 0.2)[0]:
            text += p.stdout.read() or b""
        if off is None and b"\nOFF" in text:
            off = time.perf_counter()
        if cut and b"\nBOOT" in text and text.rfind(b"\n", text.find(b"\nBOOT") + 1) > 0:
            break
    end = time.perf_counter()
    dead = p.poll() is not None
    if not dead:
        p.kill()
    p.wait()
    text = (text + (p.stdout.read() or b"")).decode(errors="replace")
    r = {}
    for tag in ("BOOT", "REST", "IDLE", "CRASH", "ONE", "ALL", "AGAIN"):
        if m := re.search(rf"^{tag} (.*)", text, re.M):
            r.update({f"{tag.lower()}_{k}": float(v) for k, v in re.findall(r"(\w+)=(-?[\d.]+)", m[1].split(" names=")[0])})
            if tag == "REST":
                r["names"] = m[1].split(" names=")[1].strip()
    if off:
        r["off"] = (end - off) * 1000 if dead else -1
    return r, text


def disk(new, under, kind):
    subprocess.run(["qemu-img", "create", "-q", "-f", "qcow2", "-F", kind, "-b", str(under), str(new)], check=True)


def there(init, case):
    """Only bsys can leave out what the others don't do."""
    return init == "bsys" or not CASES[case][1].endswith("-bare")


def before(images, init, n, kind):
    """A machine that ran before, for eight seconds and twice, and was turned off properly. Some systems prepare the next start when this one is over."""
    seen = pathlib.Path(images) / f"seen-{init}-{n}{kind}.qcow2"
    if not seen.exists():
        new = seen.with_suffix(".new")
        disk(new, pathlib.Path(images) / "disk.img", "raw")
        case = next(k for k, c in CASES.items() if (c[0], c[1]) == (n, kind) and not c[6] and not c[5] and c[4].startswith("do=boot") and c[2] == 4)
        for _ in range(2):
            boot(images, new, init, case, 60, words="stay=8")
        os.replace(new, seen)
    return seen


def one(images, init, case, show):
    d = pathlib.Path(tempfile.mkdtemp(prefix="inits."))
    how = CASES[case][6]
    if how in NEW:  # never started, no machine id, and with "new" no keys for SSH either
        disk(d / "disk", pathlib.Path(images) / f"{how}.img", "raw")
    else:
        disk(d / "disk", before(images, init, *CASES[case][:2]), "qcow2")
        if how == "cut":
            boot(images, d / "disk", init, case, cut=True)
    r, text = boot(images, d / "disk", init, case)
    if show or "boot_last" not in r:
        print(f"--- {init} {case}\n{text[-3000:]}")
    subprocess.run(["rm", "-r", str(d)])
    r.update(init=init, case=case)
    if r.get("boot_missing"):  # a start in which something never answered is no result
        print(f"!!! {init} {case}: {r['boot_missing']:.0f} never answered")
        for k in ("last", "ssh"):
            r[f"boot_{k}"] = r[f"own_{k}"] = -1
        return r
    for k in ("last", "ssh"):
        if r.get(f"boot_{k}"):
            r[f"own_{k}"] = r[f"boot_{k}"] - r["boot_init"]
    return r


ROWS = [("last service ready", "boot_last"), ("  of that after the kernel", "own_last"), ("SSH answers", "boot_ssh"), ("  of that after the kernel", "own_ssh"), ("turned off after", "off"), ("processor time", "boot_cpu"), ("processes started", "boot_forks"), ("system calls", "boot_calls"), ("memory of its processes, KB", "rest_pss"), ("its processes", "rest_procs"), ("memory used by the machine, KB", "rest_used"),
        ("idle processor time in 8 s", "idle_cpu"), ("idle wakeups in 8 s", "idle_wakes"), ("back after a crash", "crash_mean"), ("one stopped", "one_stop"), ("one started", "one_start"), ("all stopped", "all_stop"), ("all started", "all_start"), ("one restarted", "again_one"), ("all restarted", "again_all")]


def table(res):
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in res:
        for _, k in ROWS:
            if k in r and not (k == "boot_calls" and not r[k]) and not (r["case"] == "trace" and k in ("boot_last", "boot_ssh", "own_last", "own_ssh", "boot_cpu", "off")) and not (k in ("boot_last", "boot_ssh") and not r[k]):
                by[(r["case"], k)][r["init"]].append(r[k])
    names = [i for i in INITS if any(i in v for v in by.values())]
    print("median (spread: middle half), ms where nothing else is said; * is best; -1 is never\n" + " " * 44 + "".join(f"{n:>17}" for n in names))
    for case in CASES:
        for title, k in ROWS:
            v = by.get((case, k))
            if not v:
                continue
            med = {i: statistics.median(x) for i, x in v.items()}
            ok = [m for m in med.values() if m >= 0]
            line = f"{case:15}{title:29}"
            for i in names:
                if i not in v:
                    line += f"{'-':>17}"
                    continue
                q = sorted(v[i])
                spread = q[(3 * len(q)) // 4 if len(q) > 1 else 0] - q[len(q) // 4]
                cell = f"{med[i]:.{0 if med[i] >= 100 or med[i] < 0 or med[i] == int(med[i]) else 1}f} ({spread:.{0 if spread >= 10 or spread == int(spread) else 1}f})" + ("*" if ok and med[i] == min(ok) else " ")
                line += f"{cell:>17}"
            print(line)


WORDS = {"real": "twelve servers of Debian", "real-slow-disk": "the same, slow disk", "real-first": "the same, very first start", "real-2-cpu": "the same, 2 processors", "bare": "SSH and nothing else", "20": "20 services", "200": "200 services", "20-plain": "20 services, output not kept", "200-plain": "200 services, output not kept", "slow-disk": "20 services, slow disk (25 MB/s, 400 requests/s)", "1-cpu": "20 services, 1 processor", "2-cpu": "20 services, 2 processors", "16-cpu": "20 services, 16 processors", "512-mb": "20 services, 512 MB of memory", "first": "20 services, very first start", "first-keys": "the same, SSH's keys made beforehand", "power-cut": "20 services, after a power cut", "hang": "20 services and one that hangs in its start"}


def markdown(res):
    """The same as tables for docs/numbers.md. The best of each row is bold, and so is what lies within its spread."""
    by = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in res:
        for k, v in r.items():
            if isinstance(v, (int, float)):
                by[(r["case"], k)][r["init"]].append(v)

    def rows(title, picks):
        print(f"\n| {title} | " + " | ".join(INITS) + " |\n|---|" + "---|" * len(INITS))
        for name, case, k in picks:
            v = by.get((case, k))
            if not v:
                continue
            med = {i: statistics.median(x) for i, x in v.items()}
            ok = {i: m for i, m in med.items() if m >= 0}
            if not ok:
                continue
            best = min(ok, key=ok.get)
            q = sorted(v[best])
            edge = max(med[best] * 1.02, q[-1] if len(q) < 4 else q[3 * len(q) // 4])
            cells = []
            for i in INITS:
                m = med.get(i)
                t = "-" if m is None else "never" if m < 0 else f"{m:.0f}" if m >= 20 or m == int(m) else f"{m:.1f}"
                cells.append(f"**{t}**" if m is not None and 0 <= m <= edge else t)
            print(f"| {name} | " + " | ".join(cells) + " |")

    order = [c for c in CASES if c in WORDS]
    rows("Until SSH answers, ms from the kernel's start", [(WORDS[c], c, "boot_ssh") for c in order])
    rows("Until SSH answers, ms after the kernel", [(WORDS[c], c, "own_ssh") for c in order])
    rows("Until the last service runs, ms from the kernel's start", [(WORDS[c], c, "boot_last") for c in order if c != "bare"])
    rows("Until the last service runs, ms after the kernel", [(WORDS[c], c, "own_last") for c in order if c != "bare"])
    rows("Until the machine is off, ms", [(WORDS[c], c, "off") for c in order] + [("20 services, after it has run for a while", "full-20", "off"), ("200 services, after it has run for a while", "full-200", "off")])
    rows("What a start with 20 services takes", [("processes started", "20", "boot_forks"), ("system calls, with those of the services", "trace", "boot_calls"), ("processor time, ms", "20", "boot_cpu")])
    for c, n in (("full-20", "20 services"), ("full-200", "200 services"), ("full-200-plain", "200 services, output not kept")):
        rows(f"While running, {n}", [("memory of its processes, KB", c, "rest_pss"), ("its processes", c, "rest_procs"), ("processor time in 8 idle seconds, ms", c, "idle_cpu"), ("wakeups in 8 idle seconds", c, "idle_wakes"), ("a killed service runs again after, ms", c, "crash_mean"), ("stop one, ms", c, "one_stop"), ("start one, ms", c, "one_start"), ("stop all, ms", c, "all_stop"), ("start all, ms", c, "all_start"), ("restart one, ms", c, "again_one"), ("restart all, ms", c, "again_all")])


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("images")
    a.add_argument("--case", nargs="*", default=list(CASES))
    a.add_argument("--init", nargs="*", default=INITS)
    a.add_argument("--rounds", type=int, default=3)
    a.add_argument("--raw")
    a.add_argument("--markdown", nargs="*", metavar="RAW", help="only print the tables of these files of results")
    a.add_argument("--show", action="store_true")
    a.add_argument("--seconds", type=float, default=1e9, help="start no more boots after this long")
    o = a.parse_args()
    if o.markdown:
        markdown([json.loads(l) for f in o.markdown for l in open(f)])
        raise SystemExit
    # Side by side, because nobody measures these.
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda x: before(o.images, *x), sorted({(i, *CASES[c][:2]) for c in o.case for i in o.init if CASES[c][6] not in NEW and there(i, c)})))
    begin, res = time.time(), []
    for r in range(o.rounds):
        for c in o.case:
            order = o.init[r % len(o.init):] + o.init[: r % len(o.init)]
            for i in order:
                if time.time() - begin > o.seconds:
                    break
                if not there(i, c):
                    continue
                res.append(one(o.images, i, c, o.show))
                if o.raw:
                    with open(o.raw, "a") as f:
                        f.write(json.dumps(res[-1]) + "\n")
    if o.raw:
        res = [json.loads(l) for l in open(o.raw)]
    table(res)
