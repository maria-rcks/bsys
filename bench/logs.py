#!/usr/bin/env python3
"""How long it takes to find one line in a gigabyte of log.

usage: sudo bench/logs.py [MEGABYTES]      on a machine that runs systemd, and that you can throw away

The same lines go into bsys's log and into a journal of systemd's own format, and into one plain
file, which is how runit's svlogd, s6-log and dinit keep them. Each search runs five times,
interleaved, with the files in memory.
"""
import os, pathlib, random, shutil, statistics, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent.parent
MB = int(sys.argv[1]) if len(sys.argv) > 1 else 1000
D = pathlib.Path("/tmp/bsys-logs")
WORDS = "request connection user session worker cache timeout client upstream payload retry handler token queue index batch".split()


def lines(n):
    r = random.Random(1)
    some = [f"{r.choice(('GET', 'POST', 'PUT'))} /api/{r.choice(WORDS)}/{r.randrange(10**6)} {r.choice((200, 200, 200, 404, 500))} {r.randrange(5000)}ms {r.choice(WORDS)} {r.choice(WORDS)}\n" for _ in range(50000)]
    for i in range(n):
        yield f"{i:x} {some[i % 50000]}"


def bsys_log(n):
    """Writes the log as the logger would, with its index, spread over 20 services."""
    out = D / "bsys"
    out.mkdir()
    pipes = D / "pipes"
    pipes.mkdir()
    for k in range(20):
        os.mkfifo(pipes / f"app-{k}.service")
    os.mkfifo(pipes / "rare.service")
    p = subprocess.Popen([str(HERE / "out/bsys"), "log", str(pipes), str(out), "boot"], env={"BSYS_LOG_MAX": "8G"})
    fds = [os.open(pipes / f"app-{k}.service", os.O_RDWR) for k in range(20)]
    rare = os.open(pipes / "rare.service", os.O_RDWR)
    t = time.perf_counter()
    buf, k = [], 0
    for i, l in enumerate(lines(n)):
        buf.append(l)
        if len(buf) == 200:
            os.write(fds[k % 20], "".join(buf).encode())
            buf, k = [], k + 1
        if i == n // 2:
            os.write(rare, b"the needle-7f3a is here\n")
    os.write(fds[0], "".join(buf).encode())
    time.sleep(0.5)
    took = time.perf_counter() - t
    p.terminate()
    p.wait()
    return took


def main():
    shutil.rmtree(D, ignore_errors=True)
    D.mkdir()
    # A record is about 60 bytes of text and 55 bytes around it.
    n = MB * 1000000 // 125
    a = bsys_log(n)
    size = sum(f.stat().st_size for f in (D / "bsys").iterdir())
    print(f"{n} lines, {size / 1e6:.0f} MB in bsys's log, written in {a:.1f} s with the generator's own time")
    with open(D / "plain.log", "wb") as out:
        subprocess.run(["cat", *map(str, sorted((D / "bsys").glob("*.log")))], stdout=out)
    remote = shutil.which("systemd-journal-remote") or "/usr/lib/systemd/systemd-journal-remote"
    journal = D / "journal"
    if os.path.exists(remote):
        journal.mkdir()
        t = time.perf_counter()
        p = subprocess.Popen([remote, "--compress=no", "--seal=no", f"--output={journal}/x.journal", "-"], stdin=subprocess.PIPE, stderr=subprocess.DEVNULL)
        now, buf = int(time.time() * 1e6) - n, []
        for i, l in enumerate(lines(n)):
            unit = f"app-{i // 200 % 20}.service"
            if i == n // 2:
                buf.append(f"__REALTIME_TIMESTAMP={now + i}\n__MONOTONIC_TIMESTAMP={i + 1}\n_BOOT_ID=0123456789abcdef0123456789abcdef\nPRIORITY=6\n_SYSTEMD_UNIT=rare.service\nSYSLOG_IDENTIFIER=rare\nMESSAGE=the needle-7f3a is here\n\n")
            buf.append(f"__REALTIME_TIMESTAMP={now + i}\n__MONOTONIC_TIMESTAMP={i + 1}\n_BOOT_ID=0123456789abcdef0123456789abcdef\nPRIORITY=6\n_SYSTEMD_UNIT={unit}\nSYSLOG_IDENTIFIER=app\nMESSAGE={l}\n")
            if len(buf) == 5000:
                p.stdin.write("".join(buf).encode())
                buf = []
        p.stdin.write("".join(buf).encode())
        p.stdin.close()
        p.wait()
        size = sum(f.stat().st_size for f in journal.iterdir())
        print(f"{size / 1e6:.0f} MB in systemd's journal, written in {time.perf_counter() - t:.1f} s")
    env = {**os.environ, "BSYS_LOG": f"{D}/bsys"}
    ours, theirs = [str(HERE / "out/bsys"), "journalctl", "--no-pager", "-q"], ["journalctl", "--no-pager", "-q", "-D", str(journal)]
    plain = str(D / "plain.log")
    tests = {
        "a word, all services": {"bsys": [*ours, "-g", "Needle-7F3A", "--case-sensitive=no"], "systemd": [*theirs, "-g", "needle-7f3a"], "grep": ["grep", "-i", "needle-7f3a", plain], "rg": ["rg", "-i", "needle-7f3a", plain]},
        "a word, exact case": {"bsys": [*ours, "-g", "needle-7f3a", "--case-sensitive=yes"], "systemd": [*theirs, "-g", "needle-7f3a", "--case-sensitive=yes"], "grep": ["grep", "needle-7f3a", plain], "rg": ["rg", "needle-7f3a", plain]},
        "a quiet service": {"bsys": [*ours, "-u", "rare"], "systemd": [*theirs, "-u", "rare"], "grep": ["grep", " rare.service ", plain], "rg": ["rg", " rare.service ", plain]},
        "last 10 lines": {"bsys": [*ours, "-n", "10"], "systemd": [*theirs, "-n", "10"], "grep": ["tail", "-n", "10", plain], "rg": ["tail", "-n", "10", plain]},
    }
    print(f"\n{'median ms (slowest)':24}" + "".join(f"{w:>16}" for w in ("bsys", "systemd", "grep", "rg")))
    for what, ways in tests.items():
        got = {w: [] for w in ways}
        for r in range(5):
            for w, cmd in ways.items():
                if w == "systemd" and not journal.exists():
                    continue
                t = time.perf_counter()
                p = subprocess.run(cmd, capture_output=True, env=env)
                got[w].append((time.perf_counter() - t) * 1000)
                want = 10 if "last" in what else 1
                if p.stdout.count(b"\n") != want:
                    print(f"{what}, {w}: {p.stdout.count(bytes([10]))} lines instead of {want} {p.stderr[:200]}")
        print(f"{what:24}" + "".join(f"{f'{statistics.median(v):.0f} ({max(v):.0f})' if v else '-':>16}" for v in got.values()))
    shutil.rmtree(D)


main()
