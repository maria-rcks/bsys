#!/usr/bin/python3
"""Runs in the test machine from early on. Says how many seconds after the kernel's start each server
answered, and what the managers weigh. Then it turns the machine off."""
import os, socket, time

PORTS = {"ssh": 22, "web": 80, "t3": 3773}


def answers(port):
    try:
        with socket.create_connection(("127.0.0.1", port), 1) as s:
            s.settimeout(2)
            if port != 22:
                s.sendall(b"GET / HTTP/1.0\r\nHost: localhost\r\n\r\n")
            return bool(s.recv(1))
    except OSError:
        return False


def weight(names):
    total = 0
    for p in filter(str.isdigit, os.listdir("/proc")):
        try:
            if any(n in open(f"/proc/{p}/cmdline").read() for n in names):
                total += next(int(l.split()[1]) for l in open(f"/proc/{p}/smaps_rollup") if l.startswith("Pss:"))
        except OSError:
            pass
    return total


left, seen = dict(PORTS), {}
if not os.path.exists("/etc/systemd/system/t3-test.service"):
    del left["t3"]
while left and time.monotonic() < 40:
    for n in [n for n, p in left.items() if answers(p)]:
        seen[n] = time.monotonic()
        del left[n]
    time.sleep(0.004)
time.sleep(1)
# Everything that each system brings for its duties: process 1, log, devices, logins, addresses.
kb = weight(["/usr/lib/bsys/", "bsys-"]) or weight(["/sbin/init", "/usr/lib/systemd/", "dhclient"])
free = {l.split(":")[0]: int(l.split()[1]) for l in open("/proc/meminfo")}
# Opened only now: the login prompt hangs up everybody who had the console open before it.
print("\nCLOCK", " ".join(f"{k}={v:.2f}" for k, v in seen.items()), f"manager_kb={kb} used_mb={(free['MemTotal'] - free['MemAvailable']) // 1024}", file=open("/dev/ttyS0", "w"), flush=True)
time.sleep(0.2)
open("/proc/sysrq-trigger", "w").write("o")
time.sleep(9)
