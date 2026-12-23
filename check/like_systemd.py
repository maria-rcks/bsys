#!/usr/bin/env python3
"""Run the same units under systemd and under bsys, and compare what both say about them.

usage: sudo check/like_systemd.py      on a machine that runs systemd, and that you can throw away

A second bsys runs them too, and its manager is killed again and again while the units start, run
and stop. Its answers must not change.
"""
import concurrent.futures, os, pathlib, shutil, signal, subprocess, sys, threading, time

HERE = pathlib.Path(__file__).resolve().parent.parent
TOP = pathlib.Path("/tmp/bsys-like")
SH = "/bin/sh -c"
# name: (unit file, what to compare besides the states)
UNITS = {
    "ok": "[Service]\nExecStart=/bin/sleep 1000\n",
    "exit0": "[Service]\nExecStart=/bin/true\n",
    "exit3": f"[Service]\nExecStart={SH} 'exit 3'\n",
    "ignored": "[Service]\nExecStart=-/bin/false\n",
    "missing": "[Service]\nExecStart=/no/such/program\n",
    "nouser": "[Service]\nUser=nobody-here\nExecStart=/bin/true\n",
    "nodir": "[Service]\nWorkingDirectory=/no/such/dir\nExecStart=/bin/true\n",
    "maydir": "[Service]\nWorkingDirectory=-/no/such/dir\nExecStart=/bin/sleep 1000\n",
    "signal": f"[Service]\nExecStart={SH} 'kill -9 $$$$'\n",
    "term": f"[Service]\nExecStart={SH} 'kill -TERM $$$$'\n",
    "okstatus": f"[Service]\nSuccessExitStatus=7 SIGKILL\nExecStart={SH} 'exit 7'\n",
    "one": "[Service]\nType=oneshot\nExecStart=/bin/true\nExecStart=/bin/true\n",
    "oneremain": "[Service]\nType=oneshot\nRemainAfterExit=yes\nExecStart=/bin/true\n",
    "onefail": "[Service]\nType=oneshot\nExecStart=/bin/false\nExecStart=/bin/touch {D}/never\n",
    "remain": "[Service]\nRemainAfterExit=yes\nExecStart=/bin/true\n",
    "remainfail": "[Service]\nRemainAfterExit=yes\nExecStart=/bin/false\n",
    "prefail": "[Service]\nExecStartPre=/bin/false\nExecStart=/bin/sleep 1000\n",
    "preok": "[Service]\nExecStartPre=-/bin/false\nExecStartPre=/bin/true\nExecStart=/bin/sleep 1000\n",
    "postfail": "[Service]\nExecStart=/bin/sleep 1000\nExecStartPost=/bin/false\n",
    "condno": "[Service]\nExecCondition=/bin/false\nExecStart=/bin/sleep 1000\n",
    "cond255": f"[Service]\nExecCondition={SH} 'exit 255'\nExecStart=/bin/sleep 1000\n",
    "nopath": "[Unit]\nConditionPathExists=/no/such/file\n[Service]\nExecStart=/bin/sleep 1000\n",
    "nopath2": "[Unit]\nConditionPathExists=|/no/such/file\nConditionPathExists=|/etc/passwd\n[Service]\nExecStart=/bin/sleep 1000\n",
    "assertno": "[Unit]\nAssertPathExists=/no/such/file\n[Service]\nExecStart=/bin/sleep 1000\n",
    "fork": f"[Service]\nType=forking\nPIDFile={{D}}/fork.pid\nExecStart={SH} 'sleep 1000 & echo $$! > {{D}}/fork.pid'\n",
    "forkguess": f"[Service]\nType=forking\nExecStart={SH} 'sleep 1000 &'\n",
    "forkfail": f"[Service]\nType=forking\nExecStart={SH} 'exit 4'\n",
    "forkgone": f"[Service]\nType=forking\nExecStart={SH} 'sleep 0.3 &'\n",
    "notify": f"[Service]\nType=notify\nNotifyAccess=all\nExecStart={SH} 'systemd-notify --ready --status=busy; exec sleep 1000'\n",
    "notifyno": "[Service]\nType=notify\nExecStart=/bin/true\n",
    "notifyslow": "[Service]\nType=notify\nTimeoutStartSec=1\nExecStart=/bin/sleep 1000\n",
    "exec": "[Service]\nType=exec\nExecStart=/bin/sleep 1000\n",
    "execno": "[Service]\nType=exec\nExecStart=/no/such/program\n",
    "again": f"[Service]\nRestart=on-failure\nRestartSec=50ms\nExecStart={SH} 'exit 1'\n",
    "again3": f"[Unit]\nStartLimitBurst=3\n[Service]\nRestart=always\nRestartSec=50ms\nExecStart=/bin/true\n",
    "never": f"[Service]\nRestart=always\nRestartSec=50ms\nRestartPreventExitStatus=9\nExecStart={SH} 'exit 9'\n",
    "stubborn": f"[Service]\nTimeoutStopSec=1\nExecStart={SH} 'trap \"\" TERM; while :; do sleep 0.1; done'\n",
    "children": f"[Service]\nExecStart={SH} 'sleep 1000 & sleep 1000 & wait'\n",
    "mixed": f"[Service]\nKillMode=mixed\nExecStart={SH} 'sleep 1000 & exec sleep 1000'\n",
    "stopcmd": f"[Service]\nExecStart=/bin/sleep 1000\nExecStop={SH} 'echo stop $MAINPID > {{D}}/stopcmd'\nExecStopPost={SH} 'echo $SERVICE_RESULT $EXIT_CODE $EXIT_STATUS > {{D}}/stoppost'\n",
    "stopfail": "[Service]\nExecStart=/bin/sleep 1000\nExecStop=/bin/false\n",
    "needsbad": "[Unit]\nRequires=bt-onefail.service\nAfter=bt-onefail.service\n[Service]\nExecStart=/bin/sleep 1000\n",
    "wantsbad": "[Unit]\nWants=bt-onefail.service bt-nowhere.service\nAfter=bt-onefail.service\n[Service]\nExecStart=/bin/sleep 1000\n",
    "needsgone": "[Unit]\nRequires=bt-nowhere.service\n[Service]\nExecStart=/bin/sleep 1000\n",
    "bound": "[Unit]\nBindsTo=bt-short.service\nAfter=bt-short.service\n[Service]\nExecStart=/bin/sleep 1000\n",
    "short": "[Service]\nExecStart=/bin/sleep 0.6\n",
    "envs": f"[Service]\nType=oneshot\nEnvironment=A=1 \"B=x y\"\nEnvironment=C=$A\nExecStart={SH} 'echo \"$A|$B|$C|$0|$1\" > {{D}}/envs' ${{B}} $B\n",
    "who": f"[Service]\nType=oneshot\nUser=nobody\nUMask=077\nExecStart=+{SH} 'id -u > {{D}}/who'\nExecStart={SH} 'id -un; pwd; umask; echo $HOME $USER; echo $PATH'\nStandardOutput=file:{{D}}/who2\n",
    "dirs": f"[Service]\nType=oneshot\nRuntimeDirectory=bt-dirs-{{W}}\nStateDirectory=bt-dirs-{{W}}\nUser=nobody\nExecStart={SH} 'echo $RUNTIME_DIRECTORY $STATE_DIRECTORY; stat -c %%U%%a $RUNTIME_DIRECTORY; touch $STATE_DIRECTORY/x'\nStandardOutput=file:{{D}}/dirs\n",
    "tmp": f"[Service]\nType=oneshot\nPrivateTmp=yes\nProtectSystem=strict\nProtectHome=yes\nExecStart={SH} 'ls /tmp | wc -l; touch /usr/x 2>&1 | wc -l; ls /home | wc -l; touch /tmp/x && echo ok'\nStandardOutput=file:/var/tmp/bt-tmp-{{W}}\n",
    "limits": f"[Service]\nType=oneshot\nLimitNOFILE=123:456\nNice=5\nOOMScoreAdjust=100\nExecStart={SH} 'ulimit -Sn; ulimit -Hn; nice; cat /proc/self/oom_score_adj' \nStandardOutput=file:{{D}}/limits\n",
    "caps": f"[Service]\nType=oneshot\nUser=nobody\nAmbientCapabilities=CAP_NET_BIND_SERVICE\nCapabilityBoundingSet=CAP_NET_BIND_SERVICE CAP_KILL\nNoNewPrivileges=yes\nExecStart={SH} 'grep -E \"Cap|NoNew\" /proc/self/status'\nStandardOutput=file:{{D}}/caps\n",
    "watchdog": f"[Service]\nWatchdogSec=1\nExecStart=/bin/sleep 1000\n",
    "twoexec": "[Service]\nExecStart=/bin/true\nExecStart=/bin/true\n",
    "noexec": "[Service]\nType=simple\n",
}
SHOW = "Id,LoadState,ActiveState,SubState,Result,ExecMainCode,ExecMainStatus,NRestarts,StatusText"
FILES = ["never", "stopcmd", "stoppost", "envs", "who", "who2", "dirs", "limits", "caps"]


def run(env, *argv):
    try:
        return subprocess.run(argv, capture_output=True, text=True, env={**os.environ, **env}, timeout=15)
    except subprocess.TimeoutExpired:
        print(f"no answer in 15 s: {argv[1]}")
        return subprocess.CompletedProcess(argv, 124, "", "")


def props(env, ctl, names):
    out = {}
    for block in run(env, ctl, "show", "-p", SHOW, *names).stdout.split("\n\n"):
        d = dict(l.split("=", 1) for l in block.strip().splitlines() if "=" in l)
        if d:
            # Only once a process ended does its code count, and both must have looked at the same moment.
            out[d["Id"]] = {k: v for k, v in d.items() if k != "Id"}
    return out


def files(d):
    out = {}
    for f in FILES:
        p = d / f
        text = p.read_text().replace(f"bt-dirs-{d.name}", "bt-dirs") if p.exists() else None
        out[f] = " ".join("PID" if w.isdigit() and len(w) > 3 else w for w in text.split()) if text is not None else None
    p = pathlib.Path(f"/var/tmp/bt-tmp-{d.name}")
    out["tmp"] = p.read_text().split() if p.exists() else None
    return out


def killer(stop, who):
    """Kills the manager four times a second."""
    init = int(run({}, "systemctl", "show", "-P", "MainPID", f"bsys-{who}").stdout)
    count = 0
    while not stop.wait(0.25):
        for pid in pathlib.Path(f"/proc/{init}/task/{init}/children").read_text().split():
            try:
                if b"\0manager\0" in pathlib.Path(f"/proc/{pid}/cmdline").read_bytes():
                    os.kill(int(pid), signal.SIGKILL)
                    count += 1
            except (OSError, ProcessLookupError):
                pass
    print(f"the manager was killed {count} times")


def one(who):
    """All steps with one of the two. Answers what it said after each."""
    d = TOP / who
    d.mkdir(parents=True)
    d.chmod(0o777)
    names = [f"bt-{n}.service" for n in UNITS]
    if who == "systemd":
        units, env, ctl = pathlib.Path("/run/systemd/system"), {}, "/usr/bin/systemctl"
    else:
        units, ctl = d / "units", str(d / "systemctl")
        env = {"BSYS_RUN": f"{d}/run", "BSYS_LOG": f"{d}/log", "SYSTEMD_UNIT_PATH": str(units)}
        units.mkdir()
        os.symlink(HERE / "out/bsys", ctl)
        for t in ("sysinit", "basic", "shutdown", "default"):
            (units / f"{t}.target").write_text(f"[Unit]\nDescription={t}\nDefaultDependencies=no\n")
    for n, text in UNITS.items():
        (units / f"bt-{n}.service").write_text(text.replace("{D}", str(d)).replace("{W}", who))
    # Without somebody who mentions them, systemd forgets units that ended well.
    (units / "bt-pin.target").write_text("[Unit]\nDefaultDependencies=no\nAfter=" + " ".join(names) + "\n")
    if who == "systemd":
        run(env, ctl, "daemon-reload")
    else:
        subprocess.run([str(HERE / "check/start.sh"), str(d)], check=True)
    run(env, ctl, "start", "bt-pin.target")
    stop = threading.Event()
    if who == "crash":
        threading.Thread(target=killer, args=(stop, who), daemon=True).start()
    seen = {}
    started = {n: subprocess.Popen([ctl, "start", n], env={**os.environ, **env}, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for n in names}
    seen["start"], end = {}, time.time() + 12
    for n, p in started.items():
        try:
            seen["start"][n] = {"code": p.wait(max(0.1, end - time.time()))}
        except subprocess.TimeoutExpired:
            p.kill()
            seen["start"][n] = {"code": "no answer"}
    time.sleep(3)
    seen["running"] = props(env, ctl, names)
    for n in names:
        p = run(env, ctl, "is-active", n)
        seen["running"].setdefault(n, {})["is-active"] = (p.stdout.strip(), p.returncode)
    run(env, ctl, "stop", *names)
    time.sleep(0.3)
    seen["stopped"] = props(env, ctl, names)
    stop.set()
    seen["files"] = {"files": files(d)}
    if who == "systemd":
        run(env, ctl, "stop", "bt-pin.target")
        for n in [*names, "bt-pin.target"]:
            (units / n).unlink()
        run(env, ctl, "reset-failed")
        run(env, ctl, "daemon-reload")
    else:
        subprocess.run(["systemctl", "stop", f"bsys-{who}"])
    return seen


def main():
    shutil.rmtree(TOP, ignore_errors=True)
    for p in pathlib.Path("/var/tmp").glob("bt-tmp-*"):
        p.unlink()
    for name in ("systemd", "bsys", "crash"):
        subprocess.run(["systemctl", "stop", f"bsys-{name}"], capture_output=True)
    with concurrent.futures.ThreadPoolExecutor() as pool:
        real, *ours = pool.map(one, ("systemd", "bsys", "crash"))
    bad = 0
    for name, mine in zip(("bsys", "crash"), ours):
        total = wrong = 0
        for step in real:
            for unit in real[step]:
                for k in real[step][unit]:
                    total += 1
                    x, y = real[step][unit][k], mine[step].get(unit, {}).get(k)
                    if x != y:
                        wrong += 1
                        print(f"{name:6} {step:8} {unit:24} {k:16} systemd {x!r}  bsys {y!r}")
        print(f"{name}: {total - wrong} of {total} answers are the same")
        bad += wrong
    return 1 if bad else 0


sys.exit(main())
