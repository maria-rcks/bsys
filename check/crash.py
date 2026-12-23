#!/usr/bin/env python3
"""Connect to a socket of bsys again and again while its manager is killed three times a second.

usage: sudo check/crash.py      on a machine that runs systemd, and that you can throw away
None may be refused. A connection is cut only when the manager dies in the moment between taking it
and handing it over. The slowest answer shows how long a crash is felt.
"""
import collections, os, pathlib, signal, socket, statistics, subprocess, sys, tempfile, threading, time

here = pathlib.Path(__file__).resolve().parent.parent
d = pathlib.Path(tempfile.mkdtemp(prefix="bsys-crash."))
(d / "units").mkdir()
for t in ("sysinit", "basic", "shutdown", "sockets"):
    (d / f"units/{t}.target").write_text("[Unit]\nDefaultDependencies=no\n")
(d / "units/default.target").write_text("[Unit]\nWants=echo.socket\nDefaultDependencies=no\n")
(d / "units/echo.socket").write_text(f"[Socket]\nListenStream={d}/echo\nAccept=yes\n[Unit]\nStartLimitBurst=0\n")
(d / "units/echo@.service").write_text("[Service]\nExecStart=/bin/cat\nStandardInput=socket\nStandardOutput=socket\n")
subprocess.run([here / "check/start.sh", d], check=True)
name = f"bsys-{d.name}"
init = subprocess.run(["systemctl", "show", "-P", "MainPID", name], capture_output=True, text=True).stdout.strip()
stop, kills = threading.Event(), 0


def killer():
    global kills
    while not stop.wait(0.3):
        for p in pathlib.Path(f"/proc/{init}/task/{init}/children").read_text().split():
            try:
                if b"\0manager\0" in pathlib.Path(f"/proc/{p}/cmdline").read_bytes():
                    os.kill(int(p), signal.SIGKILL)
                    kills += 1
            except OSError:
                pass


def ask():
    t = time.perf_counter()
    with socket.socket(socket.AF_UNIX) as s:
        s.settimeout(5)
        s.connect(f"{d}/echo")
        s.sendall(b"hello")
        s.shutdown(socket.SHUT_WR)
        got = b""
        while part := s.recv(100):
            got += part
    return (time.perf_counter() - t) * 1000 if got == b"hello" else None


time.sleep(0.5)
calm = [ask() for _ in range(300)]
threading.Thread(target=killer, daemon=True).start()
rough, end, errors = [], time.time() + 10, collections.Counter()
while time.time() < end:
    try:
        rough.append(ask())
    except OSError as e:
        rough.append(None)
        errors[str(e)] += 1
        time.sleep(0.01)
stop.set()
time.sleep(0.5)
print(f"left over: {len(list((d / 'run/log').iterdir()))} pipes, state {(d / 'run/state').stat().st_size // 1024} records")
subprocess.run(["systemctl", "stop", name])
good = [x for x in rough if x is not None]
print(f"calm: median {statistics.median(calm):.1f} ms, slowest {max(calm):.1f} ms")
print(f"{kills} kills, {len(rough)} connections, {len(rough) - len(good)} not answered, median {statistics.median(good):.1f} ms, slowest {max(good):.1f} ms")
for e, c in errors.items():
    print(c, e)
sys.exit(any('refused' in e for e in errors))
