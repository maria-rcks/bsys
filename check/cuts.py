#!/usr/bin/env python3
"""Cut the power at every step of installing, upgrading or removing a package.

The kernel (dm-log-writes) records every write that reaches the disk and every point where the file
system waits for the disk. From that record the disk is rebuilt as it was at each of those points, and
at points in between with a random part of the writes that nobody waited for. Each such disk is
mounted, `dpkg --configure -a` runs once, as after a start, and the machine has to be exactly the old
or exactly the new one.

usage (as root): check/cuts.py ROOT_IMAGE dpkg|bsys OLD_DEB|- NEW_DEB|- [POINTS_BETWEEN]
OLD_DEB alone is removed. Both are an upgrade. NEW_DEB alone is an installation.
"""
import collections, concurrent.futures, hashlib, os, pathlib, random, re, shutil, struct, subprocess, sys, tempfile, time

here = pathlib.Path(__file__).resolve().parent.parent
image, who, old, new = sys.argv[1:5]
between = int(sys.argv[5]) if len(sys.argv) > 5 else 40
TOOLS = ["dpkg", "dpkg-deb", "dpkg-query", "dpkg-divert", "dpkg-statoverride", "dpkg-trigger", "dpkg-realpath", "dpkg-maintscript-helper"]
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "DEBIAN_FRONTEND": "noninteractive", "HOME": "/root", "LC_ALL": "C.UTF-8"}
# Left out: what the account tools leave beside their files, which maintainer scripts call.
SKIP = re.compile(r"etc/g?shadow|etc/(group|passwd|subuid|subgid)[-+.]|var/(log|cache|lib/(bsys|ucf|dpkg/(.*-old|lock.*|updates|available|triggers/Lock)))|etc/ld.so.cache|debs|proc|dev|sys|run|tmp|lost.found|root|usr/lib/bsys")
w = pathlib.Path(tempfile.mkdtemp(prefix="cuts."))
tag = w.name.replace(".", "-")
seconds = time.time()


def sh(*a, ok=False):
    p = subprocess.run([str(x) for x in a], capture_output=True, text=True, errors="replace")
    if p.returncode and not ok:
        raise SystemExit(f"{a}: {p.stdout}{p.stderr}")
    return p.stdout.strip()


def loop(f, *how):
    return sh("losetup", *how, "-f", "--show", f)


def over(name, dev, room=1 << 30):
    """A disk that begins as `dev` and keeps its changes elsewhere, so that nothing big is copied."""
    cow = w / f"{name}.cow"
    with open(cow, "wb") as c:
        c.truncate(room)
    c = loop(cow)
    sh("dmsetup", "create", f"{tag}-{name}", "--table", f"0 {sectors} snapshot {dev} {c} N 8")
    return f"/dev/mapper/{tag}-{name}", c


def drop(name, c):
    sh("dmsetup", "remove", "--retry", f"{tag}-{name}")
    sh("losetup", "-d", c)
    (w / f"{name}.cow").unlink()


def mount(dev, at):
    at.mkdir(exist_ok=True)
    sh("mount", "-o", "noatime", dev, at)
    sh("mount", "-t", "proc", "proc", at / "proc")
    sh("mount", "--bind", "/dev", at / "dev")


def leave(at):
    for d in ("proc", "dev", "."):
        for _ in range(50):
            if subprocess.run(["umount", str(at / d)], capture_output=True).returncode == 0:
                break
            time.sleep(0.05)


def run(at, *a):
    return subprocess.run(["chroot", str(at), *a], env=ENV, capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL)


def tree(at, only=None):
    """All files of the machine, or only those in some folders."""
    out = {}
    for d, dirs, files in os.walk(at) if only is None else (next(os.walk(f"{at}/{x}"), (f"{at}/{x}", [], [])) for x in sorted(only)):
        rel = os.path.relpath(d, at)
        dirs[:] = [x for x in dirs if not SKIP.match(os.path.normpath(f"{rel}/{x}"))]
        for f in dirs + files:
            r = os.path.normpath(f"{rel}/{f}")
            if SKIP.match(r):
                continue
            p = f"{d}/{f}"
            s = os.lstat(p)
            what = (s.st_mode, s.st_uid, s.st_gid)
            if os.path.islink(p):
                what += (os.readlink(p),)
            elif os.path.isfile(p):
                # Reading 1 GB for each point would take long: old files count by size and time.
                what += (hashlib.md5(open(p, "rb").read()).hexdigest(),) if s.st_mtime > seconds - 600 or "/dpkg/" in r else (s.st_size, int(s.st_mtime))
            out[r] = what
    return out


name = (pathlib.Path(new if new != "-" else old).name).split("_")[0]
img = loop(image, "-r")
sectors = int(sh("blockdev", "--getsz", img))
start, start_c = over("start", img)
at = w / "m"
dev = start
mount(dev, at)
(at / "debs").mkdir()
for f in (old, new):
    if f != "-":
        shutil.copy(f, at / "debs")
if who == "bsys":
    (at / "usr/lib/bsys").mkdir(exist_ok=True)
    shutil.copy(here / "out/bsys", at / "usr/lib/bsys/bsys")
    for t in TOOLS:
        (at / "usr/bin" / t).unlink()
        (at / "usr/bin" / t).symlink_to("/usr/lib/bsys/bsys")
force = ["--force-depends", "--force-confold", "--force-breaks"]
if old != "-":
    p = run(at, "dpkg", *force, "-i", "/debs/" + pathlib.Path(old).name)
    if p.returncode:
        raise SystemExit("the old one can't be installed: " + p.stdout + p.stderr)
else:
    run(at, "dpkg", *force, "-P", name)
before = tree(at)
leave(at)
dev, dev_c = over("rec", start)

# Record.
log = w / "log"
with open(log, "wb") as f:
    f.truncate(3 << 30)
logdev = loop(log)
sh("dmsetup", "create", tag, "--table", f"0 {sectors} log-writes {dev} {logdev}")
mount(f"/dev/mapper/{tag}", at)
prep = time.time() - seconds
sh("dmsetup", "message", tag, "0", "mark", "begin")
act = ["-i", "/debs/" + pathlib.Path(new).name] if new != "-" else ["-P", name]
t = time.perf_counter()
p = run(at, "dpkg", *force, *act)
took = time.perf_counter() - t
if p.returncode:
    raise SystemExit("it fails without a power cut too: " + p.stdout + p.stderr)
sh("dmsetup", "message", tag, "0", "mark", "end")
after = tree(at)
after_status = (at / "var/lib/dpkg/status").read_text(errors="replace")
leave(at)
sh("dmsetup", "remove", tag)
# Later only the folders in which something changed are looked at.
moved = [x for x in set(before) | set(after) if before.get(x) != after.get(x)]
folders = {os.path.dirname(x) or "." for x in moved} | {"var/lib/dpkg", "var/lib/dpkg/info", "var/lib/dpkg/triggers", "etc"}
before, after = ({k: v for k, v in x.items() if (os.path.dirname(k) or ".") in folders} for x in (before, after))

# Read the record.
Entry = collections.namedtuple("Entry", "sector count flags at size")
entries = []
with open(log, "rb") as f:
    magic, version, n, ss = struct.unpack("<QQQI", f.read(28))
    pos = ss
    for _ in range(n):
        f.seek(pos)
        sector, count, flags, size = struct.unpack("<QQQQ", f.read(32))
        pos += ss
        entries.append(Entry(sector, count, flags, pos, size))
        if not flags & 12:
            pos += count * 512
marks = [i for i, e in enumerate(entries) if e.flags & 8]
first, last = marks[0], marks[-1]
flushes = [i for i, e in enumerate(entries) if first < i and e.flags & 3]
inside = [i for i in flushes if i < last]
r = random.Random(1)
points = [(i, None) for i in inside] + [(r.randrange(first, last), k) for k in range(between)]
points.sort(key=lambda x: x[0])


def put(f, src, e):
    if e.flags & 8 or not e.count:
        return
    f.seek(e.sector * 512)
    if e.flags & 4:
        return
    src.seek(e.at)
    f.write(src.read(e.count * 512))


def worker(k, mine):
    d, d_c = over(f"disk{k}", start)
    res = []
    done = 0
    with open(d, "r+b", buffering=0) as f, open(log, "rb") as src:
        for i, seed in mine:
            # What was on the disk for sure: everything up to the last point where somebody waited.
            sure = i + 1 if seed is None else max([x for x in flushes if x < i], default=first) + 1
            while done < sure:
                put(f, src, entries[done])
                done += 1
            os.fsync(f.fileno())
            snap, c = over(f"cut{k}", d)
            if seed is not None:
                q = random.Random(seed)
                with open(snap, "r+b", buffering=0) as g:
                    for e in entries[sure:i]:
                        if q.random() < 0.5:
                            put(g, src, e)
                    os.fsync(g.fileno())
            m = w / f"m{k}"
            mount(snap, m)
            p = run(m, "dpkg", *force, "--configure", "-a")
            now = tree(m, folders)
            audit = sh("dpkg", f"--root={m}", "--audit", ok=True)
            verdict = "old" if now == before else "new" if now == after else "neither"
            why = ""
            if verdict == "neither":
                a = [x for x in sorted(set(now) | set(after)) if now.get(x) != after.get(x)]
                b = [x for x in sorted(set(now) | set(before)) if now.get(x) != before.get(x)]
                st = re.search(rf"^Package: {re.escape(name)}\nStatus: (.*)", (m / "var/lib/dpkg/status").read_text(errors="replace"), re.M)
                gap = subprocess.run(["diff", "-", str(m / "var/lib/dpkg/status")], input=after_status, capture_output=True, text=True, errors="replace").stdout[:300]
                why = f"{st and st[1]}; not like new: {len(a)} {a[:4]}; not like old: {len(b)} {b[:4]}; status {gap!r}; said {p.returncode} {(p.stdout + p.stderr)[-300:]!r}"
            res.append((i, seed, verdict, bool(audit), why))
            leave(m)
            drop(f"cut{k}", c)
    drop(f"disk{k}", d_c)
    return res


W = min(8, os.cpu_count() or 1)
chunks = [points[len(points) * k // W: len(points) * (k + 1) // W] for k in range(W)]
with concurrent.futures.ThreadPoolExecutor(W) as pool:
    res = [x for y in pool.map(worker, range(W), chunks) for x in y]
drop("rec", dev_c), drop("start", start_c), sh("losetup", "-d", logdev), sh("losetup", "-d", img)
count = collections.Counter(v for _, _, v, _, _ in res)
what = "upgrade" if old != "-" and new != "-" else "install" if new != "-" else "purge"
print(f"{who}: {what} of {name} in {took:.2f} s, {last - first} writes, {len(inside)} waits: cut at {len(res)} points: {count['old']} old, {count['new']} new, {count['neither']} neither, {sum(a for *_, a, _ in res)} with something left for a person")
seen = set()
for i, seed, v, a, why in res:
    key = re.sub(r"\d+", "", why)[:120]
    if v == "neither" and key not in seen and len(seen) < 5:
        seen.add(key)
        print(f"   point {i - first} of {last - first}{'' if seed is None else ' (random part)'}: {why[:900]}")
shutil.rmtree(w)
