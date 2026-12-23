"""Runs inside the test machine of check/devices.sh: compares what systemd's udev left with what bsys says."""
import collections, os, pathlib, subprocess, time

db = pathlib.Path("/run/udev/data")


def records():
    out = {}
    for p in db.iterdir():
        r = collections.defaultdict(list)
        for l in p.read_text(errors="replace").splitlines():
            r[l[:2]].append(l[2:])
        # Names from the database of hardware are for people only, and bsys has none yet.
        r["E:"] = [l for l in r["E:"] if "_FROM_DATABASE=" not in l]
        if any(r[k] for k in ("S:", "E:", "G:")) or p.name[0] in "bcn":
            out[p.name] = r
    return out


def nodes():
    out = {}
    for d, dirs, files in os.walk("/dev"):
        if d.startswith(("/dev/shm", "/dev/pts", "/dev/mqueue", "/dev/hugepages")):
            continue
        for f in files + [x for x in dirs if os.path.islink(f"{d}/{x}")]:
            p = f"{d}/{f}"
            s = os.lstat(p)
            out[p] = os.readlink(p) if os.path.islink(p) else (oct(s.st_mode & 0o7777), s.st_uid, s.st_gid)
    return out


theirs, their_nodes = records(), nodes()
# Everything that udev set goes back to what the kernel gives.
for p, v in their_nodes.items():
    if isinstance(v, str) and p.count("/") > 2 and not p.startswith(("/dev/block", "/dev/char")) or p in ("/dev/cdrom", "/dev/rtc", "/dev/root"):
        os.unlink(p)
    elif not isinstance(v, str) and v not in (("0o666", 0, 0), ("0o644", 0, 0)):  # those two are the kernel's
        os.chmod(p, 0o600)
        os.chown(p, 0, 0)
os.rename("/run/udev", "/run/udev.theirs")
os.mkdir("/run/udev")
t = time.perf_counter()
p = subprocess.run(["/tmp/bsys", "devices", "--once"], capture_output=True, text=True, errors="replace")
took = time.perf_counter() - t
ours, our_nodes = records(), nodes()
print(p.stderr[-1500:].strip())
print(f"{len(theirs)} devices of udev, {len(ours)} of bsys, in {took * 1000:.0f} ms (udev was told of them one by one at the start)")
same = total = 0
kinds, shown = collections.Counter(), collections.Counter()
for k in sorted(set(theirs) | set(ours)):
    a, b = theirs.get(k), ours.get(k)
    if a is None or b is None:
        total += 1
        kinds["only udev has it" if b is None else "only bsys has it"] += 1
        if shown["one"] < 12:
            shown["one"] += 1
            print("  ", k, "missing in", "bsys" if b is None else "udev", dict(a or b))
        continue
    for tag in ("S:", "L:", "E:", "G:", "Q:", "V:"):
        x, y = set(a.get(tag, [])), set(b.get(tag, []))
        if tag == "V:" and not any(a[k] for k in ("S:", "E:", "G:")):
            continue
        total += len(x | y)
        same += len(x & y)
        for l in sorted(x ^ y):
            name = tag + l.split("=")[0] if tag == "E:" else tag
            kinds[name + (" missing" if l in x else " extra")] += 1
            if shown[name] < 3:
                shown[name] += 1
                print("  ", k, tag, "udev" if l in x else "bsys", l)
print(f"records: {same} of {total} the same;", dict(kinds.most_common(40)))
diff = [p for p in sorted(set(their_nodes) | set(our_nodes)) if their_nodes.get(p) != our_nodes.get(p)]
print(f"nodes and links: {len(set(their_nodes) | set(our_nodes)) - len(diff)} of {len(set(their_nodes) | set(our_nodes))} the same")
for p in diff[:30]:
    print("  ", p, "udev", their_nodes.get(p), "bsys", our_nodes.get(p))
