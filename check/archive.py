#!/usr/bin/env python3
"""Fetch every systemd unit file of Debian's archive.

usage: check/archive.py FOLDER [SUITE]      about 3,000 packages; only their unit files are kept
"""
import concurrent.futures, gzip, io, pathlib, re, subprocess, sys, tempfile, urllib.request

top, suite = pathlib.Path(sys.argv[1]), sys.argv[2] if len(sys.argv) > 2 else "trixie"
base = "http://deb.debian.org/debian"
top.mkdir(parents=True, exist_ok=True)


def get(path):
    for n in range(4):
        try:
            return urllib.request.urlopen(f"{base}/{path}", timeout=60).read()
        except OSError:
            if n == 3:
                raise


names = set()
for arch in ("amd64", "all"):
    for l in gzip.decompress(get(f"dists/{suite}/main/Contents-{arch}.gz")).decode(errors="replace").splitlines():
        if re.match(r"(usr/)?lib/systemd/(system|user|system-preset|user-preset)/|usr/lib/(sysusers|tmpfiles)\.d/", l):
            names |= {p.split("/")[-1] for p in l.split()[-1].split(",")}
where = {}
for b in re.split(r"\n\n", __import__("lzma").decompress(get(f"dists/{suite}/main/binary-amd64/Packages.xz")).decode()):
    n, f, s = (re.search(rf"^{k}: (.*)", b, re.M) for k in ("Package", "Filename", "Size"))
    if n and n.group(1) in names and int(s.group(1)) < 150e6:
        where[n.group(1)] = f.group(1)


def one(name):
    out = top / name
    if out.exists():
        return
    with tempfile.NamedTemporaryFile(suffix=".deb") as t:
        t.write(get(where[name]))
        t.flush()
        out.mkdir()
        p = subprocess.Popen(["dpkg-deb", "--fsys-tarfile", t.name], stdout=subprocess.PIPE)
        subprocess.run(["tar", "-x", "-C", str(out), "--no-same-owner", "--wildcards", "*/systemd/system/*", "*/systemd/user/*", "*/systemd/*-preset/*", "*/sysusers.d/*", "*/tmpfiles.d/*"], stdin=p.stdout, stderr=subprocess.DEVNULL)
        p.wait()


print(len(names), "packages,", len(where), "to fetch", flush=True)
with concurrent.futures.ThreadPoolExecutor(24) as pool:
    for f in concurrent.futures.as_completed([pool.submit(one, n) for n in where]):
        if f.exception():
            print(f.exception())
print("done")
