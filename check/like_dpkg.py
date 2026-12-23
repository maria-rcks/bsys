#!/usr/bin/env python3
"""Install, upgrade, remove and purge real packages with Debian's dpkg and with bsys, each in its own
copy of the same Debian folder, and compare what is left after every step: dpkg's database byte for
byte, and all files with owner, mode, time and content.

usage (as root): check/like_dpkg.py DEBIAN_FOLDER OLD_DEBS NEW_DEBS [NAME ...]
Each NAME is a group of packages joined by "+", which go in together.
"""
import concurrent.futures, hashlib, os, pathlib, re, subprocess, sys, tempfile

here = pathlib.Path(__file__).resolve().parent.parent
base, old, new = map(pathlib.Path, sys.argv[1:4])
ENV = {"PATH": "/usr/sbin:/usr/bin:/sbin:/bin", "DEBIAN_FRONTEND": "noninteractive", "HOME": "/root", "LC_ALL": "C.UTF-8"}
OURS = {"usr/bin/" + n for n in ("dpkg", "dpkg-deb", "dpkg-query", "dpkg-divert", "dpkg-statoverride", "dpkg-trigger", "dpkg-realpath", "dpkg-maintscript-helper")}
# Written by the tools themselves, or with the time of day in them.
SKIP = re.compile(r"(var/lib/dpkg/(lock|lock-frontend|.*-old|updates|available|triggers/Lock)|var/lib/bsys|var/log/|var/cache/(ldconfig|man|debconf)|proc|sys|dev|run|tmp|debs|usr/lib/bsys|etc/ld.so.cache|etc/ssl/.*snakeoil|.*\.pyc$)")


def sh(*a):
    subprocess.run(a, check=True)


def changed(up):
    """All paths that a tool touched: what lies in the upper layer of its copy."""
    out = set()
    for d, dirs, files in os.walk(up):
        rel = os.path.relpath(d, up)
        dirs[:] = [x for x in dirs if not SKIP.match(os.path.normpath(f"{rel}/{x}"))]
        out.update(os.path.normpath(f"{rel}/{f}") for f in dirs + files)
    return {r for r in out if not SKIP.match(r) and r not in OURS}


def look(p):
    p = str(p)
    try:
        s = os.lstat(p)
    except OSError:
        return None
    what = [oct(s.st_mode), s.st_uid, s.st_gid]
    if os.path.islink(p):
        what.append(os.readlink(p))
    elif p.endswith("dpkg/diversions"):  # threes of lines, in no order
        l = open(p).read().splitlines()
        what.append(sorted(zip(l[::3], l[1::3], l[2::3])))
    elif p.endswith("dpkg/statoverride"):
        what.append(sorted(open(p)))
    elif os.path.isfile(p):
        what.append(hashlib.md5(open(p, "rb").read()).hexdigest())
        if s.st_mtime < 1.76e9:
            what.append(int(s.st_mtime))
    return what


def work(names):
    w = pathlib.Path(tempfile.mkdtemp(prefix="like-dpkg."))
    said, count, seen = [], [0, 0], []
    roots = {}
    for who in ("dpkg", "bsys"):
        for d in ("up", "work", "root"):
            (w / who / d).mkdir(parents=True)
        root = roots[who] = w / who / "root"
        sh("mount", "-t", "overlay", "overlay", "-o", f"lowerdir={base},upperdir={w / who / 'up'},workdir={w / who / 'work'}", str(root))
        sh("mount", "-t", "proc", "proc", str(root / "proc"))
        sh("mount", "--rbind", "/dev", str(root / "dev"))
        for d, src in (("old", old), ("new", new)):
            (root / "debs" / d).mkdir(parents=True)
            sh("mount", "--bind", str(src), str(root / "debs" / d))
        if who == "bsys":
            (root / "usr/lib/bsys").mkdir(exist_ok=True)
            sh("cp", str(here / "out/bsys"), str(root / "usr/lib/bsys/bsys"))
            for f in OURS:
                (root / f).unlink()
                (root / f).symlink_to("/usr/lib/bsys/bsys")

    def files(which):
        got = []
        for n in names:
            hit = sorted((old if which == "old" else new).glob(f"{n}_*.deb"))
            if hit:
                got.append(f"/debs/{which}/{hit[0].name}")
        return got

    def step(title, cmd):
        res = {}
        for who, root in roots.items():
            p = subprocess.run(["chroot", str(root), "sh", "-c", cmd], env=ENV, capture_output=True, text=True, errors="replace", stdin=subprocess.DEVNULL)
            res[who] = (p.returncode, changed(w / who / "up"), p.stdout + p.stderr)
        a, b = res["dpkg"], res["bsys"]
        see = {k: (look(roots["dpkg"] / k), look(roots["bsys"] / k)) for k in a[1] | b[1]}
        bad = [k for k in sorted(see) if see[k][0] != see[k][1]]
        count[1] += 1
        if a[0] == b[0] and not bad:
            count[0] += 1
            return
        if bad and bad == seen[:] and not os.environ.get("SHOW"):
            said.append(f"-- {'+'.join(names)}: {title}: the same {len(bad)} files again")
            return
        seen[:] = bad
        said.append(f"-- {'+'.join(names)}: {title}: dpkg {a[0]}, bsys {b[0]}; {len(bad)} files differ")
        for k in bad[:6]:
            said.append(f"     {k}: {see[k][0]} | {see[k][1]}")
            if "/dpkg/" in k and all(see[k]):
                d = subprocess.run(["diff", str(roots["dpkg"] / k), str(roots["bsys"] / k)], capture_output=True, text=True, errors="replace").stdout
                said.extend("       " + l for l in d.splitlines()[:8])
        if a[0] != b[0] or os.environ.get("SHOW"):
            said.append("   dpkg said: " + a[2][-700:].replace("\n", "\n      "))
            said.append("   bsys said: " + b[2][-700:].replace("\n", "\n      "))

    o, n = files("old"), files("new")
    force = "--force-depends"
    if o:
        step("install old", f"dpkg {force} -i {' '.join(o)}")
        step("change configuration", "for p in " + " ".join(names) + "; do dpkg-query -W -f '${Conffiles}\\n' $p; done | awk 'NF>1{print $1}' | head -40 | { i=0; while read f; do i=$((i+1)); case $((i%4)) in 1) echo '# mine' >>$f;; 2) rm -f $f;; esac; done; }; true")
    step("upgrade" if o else "install", f"dpkg {force} --force-confold -i {' '.join(n)}")
    step("install again", f"dpkg {force} --force-confold -i {' '.join(n)}")
    step("remove", f"dpkg {force} -r {' '.join(names)}")
    step("install after remove", f"dpkg {force} --force-confold --unpack {' '.join(n)}")
    step("configure", f"dpkg {force} --force-confold --configure -a")
    step("purge", f"dpkg {force} -P {' '.join(names)}")
    for root in roots.values():
        subprocess.run(["umount", "-R", "-l", str(root)])
    return count, said


groups = [g.split("+") for g in sys.argv[4:]] or [[re.sub("_.*", "", p.name)] for p in sorted(new.glob("*.deb"))]
good = total = 0
with concurrent.futures.ThreadPoolExecutor(8) as pool:
    for (g, t), said in pool.map(work, groups):
        good += g
        total += t
        print("\n".join(said), end="\n" if said else "")
print(f"{good} of {total} steps leave the same machine")
