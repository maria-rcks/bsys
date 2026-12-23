#!/usr/bin/env python3
"""How long until N small services run, how long until they are gone, and what the manager weighs.

usage: sudo bench/services.py [N] [ROUNDS]      on a machine that runs systemd, and that you can throw away

Every manager starts the same program: it writes one byte into a pipe and sleeps. The clock runs
from the start command until the last byte. Rounds are interleaved. All but systemd are started
for each round, and that start is part of their time; systemd runs already, as process 1.
"""
import os, pathlib, shutil, statistics, subprocess, sys, time

HERE = pathlib.Path(__file__).resolve().parent.parent
N, ROUNDS = int(sys.argv[1]) if len(sys.argv) > 1 else 200, int(sys.argv[2]) if len(sys.argv) > 2 else 7
D = pathlib.Path("/tmp/bsys-bench")
READY = f"{D}/ready {D}/pipe"
SYSTEMD = pathlib.Path("/run/systemd/system")
quiet = {"stdout": subprocess.DEVNULL, "stderr": subprocess.DEVNULL}


def pss(pids):
    total = 0
    for p in pids:
        try:
            total += next(int(l.split()[1]) for l in open(f"/proc/{p}/smaps_rollup") if l.startswith("Pss:"))
        except OSError:
            pass
    return total


def children(pid):
    out = [pid]
    for p in pathlib.Path(f"/proc/{pid}/task/{pid}/children").read_text().split():
        out += children(int(p))
    return out


def own(pid):
    """The manager's processes: everything below it but the services themselves."""
    return [p for p in children(pid) if b"/ready\0" not in pathlib.Path(f"/proc/{p}/cmdline").read_bytes()]


class Systemd:
    name = "systemd"

    def setup(self):
        for i in range(N):
            (SYSTEMD / f"bb-{i}.service").write_text(f"[Service]\nExecStart={READY}\n")
        (SYSTEMD / "bb.target").write_text("[Unit]\nWants=" + " ".join(f"bb-{i}.service" for i in range(N)) + "\n")
        subprocess.run(["systemctl", "daemon-reload"])

    def start(self):
        subprocess.Popen(["systemctl", "start", "--no-block", "bb.target"])

    def weight(self):
        j = int(subprocess.run(["systemctl", "show", "-P", "MainPID", "systemd-journald"], capture_output=True, text=True).stdout)
        return pss([1, j])

    def stop(self):
        subprocess.run(["systemctl", "stop", "bb.target", *[f"bb-{i}.service" for i in range(N)]], **quiet)

    def clean(self):
        for p in SYSTEMD.glob("bb*"):
            p.unlink()
        subprocess.run(["systemctl", "daemon-reload"])


class Own:
    """A manager that is started for the round."""

    def start(self):
        self.p = subprocess.Popen(self.command(), env={**os.environ, **self.env()}, **quiet)

    def env(self):
        return {}

    def weight(self):
        return pss(own(self.p.pid))

    def clean(self):
        pass


class Bsys(Own):
    name = "bsys"

    def setup(self):
        u = D / "bsys/units"
        u.mkdir(parents=True)
        for i in range(N):
            (u / f"bb-{i}.service").write_text(f"[Service]\nExecStart={READY}\n")
        (u / "bb.target").write_text("[Unit]\nWants=" + " ".join(f"bb-{i}.service" for i in range(N)) + "\n")
        for t in ("sysinit", "basic", "shutdown"):
            (u / f"{t}.target").write_text("[Unit]\nDefaultDependencies=no\n")

    def env(self):
        return {"BSYS_RUN": f"{D}/bsys/run", "BSYS_LOG": f"{D}/bsys/log", "SYSTEMD_UNIT_PATH": f"{D}/bsys/units"}

    def command(self):
        # In a group of its own that it may divide, as systemd has.
        return ["systemd-run", "-q", "--scope", "-p", "Delegate=yes", "--setenv=SYSTEMD_UNIT_PATH=" + self.env()["SYSTEMD_UNIT_PATH"], str(HERE / "out/init"), str(HERE / "out/bsys"), "manager", "bb.target"]

    def stop(self):
        self.p.terminate()
        self.p.wait()


class Runit(Own):
    name = "runit"

    def setup(self):
        for i in range(N):
            d = D / f"runit/{i}"
            d.mkdir(parents=True)
            (d / "run").write_text(f"#!/bin/sh\nexec {READY}\n")
            (d / "run").chmod(0o755)

    def command(self):
        return ["runsvdir", str(D / "runit")]

    def stop(self):
        self.p.send_signal(1)
        self.p.wait()


class S6(Own):
    name = "s6"

    def setup(self):
        for i in range(N):
            d = D / f"s6/{i}"
            d.mkdir(parents=True)
            (d / "run").write_text(f"#!/bin/sh\nexec {READY}\n")
            (d / "run").chmod(0o755)

    def command(self):
        return ["s6-svscan", "-c", str(N + 10), str(D / "s6")]

    def stop(self):
        subprocess.run(["s6-svscanctl", "-t", str(D / "s6")])
        self.p.wait()


class Dinit(Own):
    name = "dinit"

    def setup(self):
        d = D / "dinit"
        (d / "wants.d").mkdir(parents=True)
        for i in range(N):
            (d / f"bb-{i}").write_text(f"type = process\ncommand = {READY}\n")
        (d / "boot").write_text("type = internal\n" + "".join(f"depends-on = bb-{i}\n" for i in range(N)))

    def command(self):
        return ["/tmp/dinit/src/dinit", "-u", "-d", str(D / "dinit"), "-p", str(D / "dinit.sock"), "-q"]

    def stop(self):
        self.p.terminate()
        self.p.wait()


def main():
    shutil.rmtree(D, ignore_errors=True)
    D.mkdir()
    subprocess.run(["musl-gcc", "-O2", "-static", "-o", str(D / "ready"), str(HERE / "bench/ready.c")], check=True)
    os.mkfifo(D / "pipe")
    pipe = os.open(D / "pipe", os.O_RDWR)
    managers = [m() for m in (Systemd, Bsys, Runit, S6, Dinit) if m is not Dinit or os.path.exists("/tmp/dinit/src/dinit")]
    for m in managers:
        m.setup()
    out = {m.name: ([], [], []) for m in managers}
    for r in range(ROUNDS):
        for m in managers[r % len(managers):] + managers[: r % len(managers)]:
            t = time.perf_counter()
            m.start()
            left = N
            while left:
                left -= len(os.read(pipe, 4096))
            out[m.name][0].append((time.perf_counter() - t) * 1000)
            time.sleep(0.3)
            out[m.name][1].append(m.weight())
            t = time.perf_counter()
            m.stop()
            out[m.name][2].append((time.perf_counter() - t) * 1000)
            time.sleep(0.1)
    for m in managers:
        m.clean()
    print(f"{N} services, {ROUNDS} rounds: median (slowest)")
    print(f"{'':10}{'all run, ms':>18}{'all gone, ms':>18}{'manager, KB':>14}")
    for n, (a, w, z) in out.items():
        print(f"{n:10}{f'{statistics.median(a):.0f} ({max(a):.0f})':>18}{f'{statistics.median(z):.0f} ({max(z):.0f})':>18}{statistics.median(w):14.0f}")


main()
