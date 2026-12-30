"""Run as an ordinary user with python3 check/restart.py out/bsys.

A private manager starts the service. We are the parent of both, so we can
report real wait statuses on fd 3 even while replacing the manager.
"""
import json
import os
from pathlib import Path
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time


def request(verb, *args, unit="probe.service"):
    with socket.socket(socket.AF_UNIX) as client:
        client.settimeout(2)
        client.connect(str(root / "run/control"))
        client.sendall("\0".join([verb, unit, *args]).encode())
        client.shutdown(socket.SHUT_WR)
        reply = client.makefile().read()
        assert reply.startswith("0\n"), reply
        return dict(line.split("=", 1) for line in reply.splitlines() if "=" in line)


def wait_for(state, previous=0, unit="probe.service"):
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        info = request("show", unit=unit)
        pid = int(info["MainPID"])
        if info["SubState"] == state and (not previous or pid != previous):
            if state == "running" and str(pid) not in Path("/proc/thread-self/children").read_text().split():
                raise AssertionError("unexpected service pid")
            return pid, int(info["NRestarts"])
        if info["SubState"] == "failed":
            break
        time.sleep(.01)
    raise AssertionError((state, info["SubState"], info["Result"], info["NRestarts"]))


def manager():
    ready = root / "ready"
    with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as listener:
        listener.bind(str(ready))
        listener.settimeout(3)
        process = subprocess.Popen(
            [sys.argv[1], "manager", "--user", "probe.service"], pass_fds=(exits,),
            env=dict(HOME=root, XDG_CONFIG_HOME=root, XDG_STATE_HOME=root,
                     XDG_RUNTIME_DIR=root, SYSTEMD_UNIT_PATH=root, BSYS_RUN=root / "run",
                     BSYS_LOG=root / "logs", BSYS_GROUPS="no", NOTIFY_SOCKET=ready,
                     PATH="/usr/bin:/bin"))
        listener.recv(1024)
        ready.unlink()
        return process


def report_exit(pid):
    deadline = time.monotonic() + 3
    while time.monotonic() < deadline:
        child, status = os.waitpid(pid, os.WNOHANG)
        if child:
            os.write(writer, struct.pack("ii", child, status))
            return os.waitstatus_to_exitcode(status)
        time.sleep(.01)
    raise AssertionError("service did not exit")


def run_ctl(*args):
    return subprocess.run(
        [sys.argv[1], "systemctl", "--user", *args], capture_output=True, text=True, timeout=3,
        env=dict(HOME=root, XDG_RUNTIME_DIR=root, BSYS_RUN=root / "run", SYSTEMD_UNIT_PATH=root, PATH=root))


def ctl(code, stdout, *args, stderr=""):
    result = run_ctl(*args)
    actual = result.returncode, result.stdout, result.stderr
    assert actual == (code, stdout, stderr), (args, actual)


def check_state(unit):
    failed = unit == "failed"
    state = "degraded\n" if failed else "running\n"
    ctl(0 if failed else 1, state, "is-failed")
    ctl(0 if failed else 1, "", "is-failed", "--quiet")
    ctl(1 if failed else 0, state, "is-system-running")
    ctl(0 if failed else 1, unit + "\n", "is-failed", "probe")
    ctl(0 if unit == "active" else 3, unit + "\n", "is-active", "probe")
    for verb, code in [("is-active", 0 if unit == "active" else 3),
                       ("is-failed", 0 if failed else 1)]:
        # No matches must not turn into a query for every loaded unit.
        ctl(4, "", verb, "absent*.service")
        ctl(4, "", verb, "--quiet", "absent*.service")
        ctl(4, "inactive\n", verb, "missing", "absent*.service")
        ctl(code, f"inactive\n{unit}\n", verb, "missing", "absent*.service", "probe")
        ctl(code, "", verb, "--quiet", "probe", "absent*.service", "missing")
        ctl(code, unit + "\n", verb, "pro*.service")


def check_status():
    unit = "timeout.service"
    request("start", unit=unit)
    # Let the first attempt time out. The second exits with a normal exit code.
    for attempt, reason, code, status, description in [
        (0, "timeout", 2, 15, "code=killed, signal=TERM"),
        (1, "exit-code", 1, 42, "code=exited, status=42"),
    ]:
        pid, count = wait_for("running", unit=unit)
        assert count == attempt
        if attempt:
            os.write(logout, b"exit\n")
        observed = report_exit(pid)
        assert observed == (-signal.SIGTERM if not attempt else 42)
        wait_for("auto-restart", unit=unit)
        result = run_ctl("status", "-n", "0", unit)
        assert result.returncode == 3 and not result.stderr, result
        assert f"Active: activating (auto-restart) (Result: {reason})" in result.stdout, result
        assert f"Main PID: {pid} ({description})" in result.stdout, result
        ctl(0, f"Result={reason}\nExecMainCode={code}\nExecMainStatus={status}\nNRestarts={count}\n",
            "show", "-p", "Result,ExecMainCode,ExecMainStatus,NRestarts", unit)
    wait_for("failed", unit=unit)
    result = run_ctl("status", "-n", "0", unit)
    assert result.returncode == 3 and "Active: failed (Result: exit-code)" in result.stdout, result


def check_lists():
    def listed(verb, *args):
        result = run_ctl(verb, "--no-legend", *args)
        assert result.returncode == 0 and not result.stderr, result
        return [line.split()[-2] for line in result.stdout.splitlines()]

    for kind in ("timer", "socket"):
        verb = f"list-{kind}s"
        alpha, beta = f"alpha.{kind}", f"beta.{kind}"
        for unit in (alpha, beta):
            request("start", unit=unit)
        for patterns, expected in [
            ([], [alpha, beta]),
            (["alpha"], [alpha]),
            (["absent*", beta], [beta]),
            (["a*", "alp?a.*"], [alpha]),
            (["[ab]eta.*"], [beta]),
            (["absent*"], []),
            (["probe.service"], []),
        ]:
            units = sorted(listed(verb, *patterns))
            assert units == expected, (verb, patterns, units)
        request("stop", unit=beta)
        for args, expected in [
            ([], [alpha]),
            (["beta"], []),
            (["--all"], [alpha, beta]),
            (["--all", "b*"], [beta]),
            (["--state=inactive", "b*"], [beta]),
            (["--state=inactive", "alpha"], []),
            (["--all", "--state=active"], [alpha]),
            (["--state=dead"], [beta]),
            (["--state=loaded"], [alpha, beta]),
            (["--state=active,inactive"], [alpha, beta]),
            (["--failed"], []),
        ]:
            units = sorted(listed(verb, *args))
            assert units == expected, (verb, args, units)
        request("stop", unit=alpha)

    # Load the extra listeners without binding them. One shares a stopped unit's address.
    request("show", unit="Multi.socket")
    result = run_ctl("list-sockets", "--no-legend", "--state=inactive")
    assert result.returncode == 0 and not result.stderr, result
    assert [line.rsplit(None, 2) for line in result.stdout.splitlines()] == [
        [str(root / "a (local) path.sock"), "Multi.socket", "probe.service"],
        [str(root / "alpha.sock"), "alpha.socket", "probe.service"],
        [str(root / "alpha.sock"), "Multi.socket", "probe.service"],
        [str(root / "beta.sock"), "beta.socket", "probe.service"],
        [str(root / "z.sock"), "Multi.socket", "probe.service"],
    ], result

    # Sort by type first, then by name without regard to case, in both formats.
    expected = ["alpha.socket", "beta.socket", "Multi.socket", "alpha.timer", "beta.timer"]
    for output in ("--plain", "--output=json"):
        result = run_ctl("list-units", "--all", "--no-legend", output, "*.socket", "alpha.timer", "beta.timer")
        assert result.returncode == 0 and not result.stderr, result
        if output == "--plain":
            units = [line.split()[0] for line in result.stdout.splitlines()]
        else:
            units = [row["unit"] for row in json.loads(result.stdout)]
        assert units == expected, (output, units)

    # Aardvark and alpha tie. Beta is one microsecond earlier, in the same displayed second.
    for unit in ("alpha.timer", "beta.timer", "aardvark.timer"):
        request("start", unit=unit)
    assert listed("list-timers") == ["beta.timer", "aardvark.timer", "alpha.timer"]
    request("stop", unit="aardvark.timer")
    assert listed("list-timers", "--all") == ["aardvark.timer", "beta.timer", "alpha.timer"]
    assert listed("list-timers", "--state=active", "*.timer") == ["beta.timer", "alpha.timer"]
    for unit in ("alpha.timer", "beta.timer"):
        request("stop", unit=unit)


def check():
    first = manager()
    pid, count = wait_for("running")
    assert count == 0
    # No arguments describe the manager. A pattern that matched nothing describes nothing.
    ctl(0, "SystemState=running\n", "show", "--all", "--property=SystemState")
    ctl(0, "", "show", "--all", "--property=Id")
    ctl(0, "", "show", "absent*.service")
    ctl(0, "", "show", "--property=Id", "absent*.service")
    ctl(0, "Id=probe.service\n", "show", "--property=Id", "absent*.service", "probe")
    ctl(0, "", "status", "-n", "0", "absent*.service")
    ctl(0, "", "status", "-n", "0", "--property=Id", "absent*.service")
    summary = run_ctl("status", "-n", "0")
    assert summary.returncode == 0 and "State: running" in summary.stdout, summary
    check_state("active")
    ctl(1, "", "is-active", stderr="Too few arguments.\n")
    os.kill(pid, signal.SIGKILL)
    report_exit(pid)
    pid, count = wait_for("running", pid)
    assert count == 1
    request("reset-failed")
    cleared = wait_for("running")
    assert cleared == (pid, 0)
    first.kill()
    first.wait()
    second = manager()
    restored = wait_for("running")
    print("restarts after manager replacement:", restored[1])
    assert restored[0] == pid
    # A normal logout must bring the console back too.
    os.write(logout, b"logout\n")
    status = report_exit(pid)
    assert status == 0
    pid, count = wait_for("running", pid)
    assert restored[1] == 0 and count == 1
    request("stop", "--no-block")
    report_exit(pid)
    stopped = wait_for("dead")
    assert stopped == (0, 1)
    time.sleep(.15)
    stopped = wait_for("dead")
    assert stopped == (0, 1)
    # The reset grants a fresh burst, not an exemption from the limit.
    request("start")
    pid, _ = wait_for("running")
    os.write(logout, b"logout\n")
    status = report_exit(pid)
    assert status == 0
    wait_for("failed")
    result = request("show")["Result"]
    assert result == "start-limit-hit", result
    check_state("failed")
    ctl(0, "", "reset-failed", "probe")
    check_state("inactive")
    request("restart")
    pid, _ = wait_for("running")
    check_state("active")
    request("stop", "--no-block")
    report_exit(pid)
    wait_for("dead")
    check_status()
    check_lists()
    second.kill()
    second.wait()


if __name__ == "__main__":
    if not os.getuid():
        sys.exit("run as an ordinary user")
    exits, writer = os.pipe()
    if exits != 3:
        sys.exit("fd 3 must be free")
    with tempfile.TemporaryDirectory() as folder:
        root = Path(folder)
        # Exercise mask conflicts and denied writes as an ordinary user before starting the manager.
        units = root / "etc/systemd/system"
        units.mkdir(parents=True)
        alias = units / "example.service"
        original = "/usr/lib/systemd/system/original.service"
        alias.symlink_to(original)
        plain = units / "plain.service"
        plain.write_text("keep")
        mask = units / "blocked.service"
        command = [sys.argv[1], "systemctl", f"--root={root}", "mask"]
        result = subprocess.run([*command, alias.name, mask.name], env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 1 and str(alias) in result.stderr, result
        assert os.readlink(alias) == original and os.readlink(mask) == "/dev/null"
        result = subprocess.run([*command, "--quiet", mask.name], env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 0 and not result.stderr, result
        unmask = [sys.argv[1], "systemctl", f"--root={root}", "unmask", mask.name, "missing.service"]
        units.chmod(0o555)
        try:
            for flags in ([], ["--quiet"]):
                result = subprocess.run([*command, "--force", alias.name, "new.service", *flags],
                                        env=dict(HOME=root), capture_output=True, text=True, timeout=3)
                assert result.returncode == 1 and str(alias) in result.stderr and "new.service" in result.stderr, result
                assert "Created" not in result.stderr and "Removed" not in result.stderr, result
                assert os.readlink(alias) == original and not (units / "new.service").is_symlink()
                result = subprocess.run([*unmask, *flags], env=dict(HOME=root), capture_output=True, text=True, timeout=3)
                assert result.returncode == 1 and not result.stdout, result
                assert str(mask) in result.stderr and "Removed" not in result.stderr, result
                assert os.readlink(mask) == "/dev/null"
        finally:
            units.chmod(0o755)
        result = subprocess.run([*command, "--force", plain.name, alias.name],
                                env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 1 and plain.read_text() == "keep", result
        assert f"File '{plain}' already exists." in result.stderr, result
        assert os.readlink(alias) == "/dev/null"
        result = subprocess.run(unmask, env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 0 and not mask.is_symlink(), result
        assert result.stderr == f"Removed '{mask}'.\n", result

        vendor = root / "usr/lib/systemd/system"
        vendor.mkdir(parents=True)
        (vendor / "original.service").write_text("[Unit]\nDescription=original\n")
        (vendor / "app.service").write_text("[Install]\nAlias=app-alias.service\n")
        app_alias = units / "app-alias.service"
        app_alias.symlink_to(original)
        enable = [sys.argv[1], "systemctl", f"--root={root}", "enable", "app.service"]
        result = subprocess.run([*enable, "--quiet"], env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 1 and str(app_alias) in result.stderr, result
        assert os.readlink(app_alias) == original
        result = subprocess.run([*enable, "--force"], env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 0 and os.readlink(app_alias) == "/usr/lib/systemd/system/app.service", result
        result = subprocess.run(enable, env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 0 and not result.stderr, result

        (vendor / "dep.service").write_text(
            "[Install]\nWantedBy=multi-user.target\nRequiredBy=multi-user.target extra.target\nUpheldBy=multi-user.target\n")
        (vendor / "multi-user.target").write_text("[Unit]\nDescription=test\n")
        (vendor / "extra.target").write_text("[Unit]\nDescription=extra\n")
        wants = units / "multi-user.target.wants/dep.service"
        requires = units / "multi-user.target.requires/dep.service"
        upholds = units / "multi-user.target.upholds/dep.service"
        wants.parent.mkdir()
        requires.parent.mkdir()
        upholds.parent.mkdir()
        upholds.symlink_to(original)
        relative = "../../../../usr/lib/systemd/system/dep.service"
        wants.symlink_to(relative)
        requires.write_text("keep")
        enable = [sys.argv[1], "systemctl", f"--root={root}", "enable", "dep.service"]
        for flags in ([], ["--force", "--quiet"]):
            result = subprocess.run([*enable, *flags], env=dict(HOME=root), capture_output=True, text=True, timeout=3)
            assert result.returncode == 1 and str(requires) in result.stderr, result
            assert requires.read_text() == "keep" and os.readlink(wants) == relative
            assert os.readlink(units / "extra.target.requires/dep.service") == "/usr/lib/systemd/system/dep.service"
            assert os.readlink(upholds) == "/usr/lib/systemd/system/dep.service"
        requires.unlink()
        requires.symlink_to(original)
        result = subprocess.run(enable, env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 0 and os.readlink(requires) == "/usr/lib/systemd/system/dep.service", result

        (root / "opt").mkdir()
        (root / "opt/external.service").write_text("[Unit]\nDescription=external\n")
        (units / "external.service").symlink_to("../../../opt/external.service")
        (units / "dangling.service").symlink_to("/opt/dangling.service")
        direct = units / "direct.service"
        indirect = root / "opt/indirect.service"
        direct.symlink_to("/dev/null")
        indirect.symlink_to("/dev/null")
        (units / indirect.name).symlink_to("/opt/indirect.service")
        for verb, link in (("add-wants", wants), ("add-requires", requires)):
            add = [sys.argv[1], "systemctl", f"--root={root}", verb, "multi-user.target"]
            external = link.parent / "external.service"
            for blocked in (direct, indirect):
                result = subprocess.run([*add, external.name, blocked.name],
                                        env=dict(HOME=root), capture_output=True, text=True, timeout=3)
                assert result.returncode == 1 and not result.stdout, result
                assert result.stderr == f"Failed to add dependency on unit: Unit {blocked} is masked\n", result
                assert not external.is_symlink() and not (link.parent / blocked.name).is_symlink()
                assert os.readlink(blocked) == "/dev/null"
            result = subprocess.run([*add, external.name, "dangling.service"],
                                    env=dict(HOME=root), capture_output=True, text=True, timeout=3)
            assert result.returncode == 1 and not external.is_symlink(), result
            assert not (link.parent / "dangling.service").is_symlink()
            result = subprocess.run([*add, external.name], env=dict(HOME=root), capture_output=True, text=True, timeout=3)
            assert result.returncode == 0 and os.readlink(external) == "/opt/external.service", result
            result = subprocess.run([*add, "dep.service"], env=dict(HOME=root), capture_output=True, text=True, timeout=3)
            assert result.returncode == 0 and not result.stderr, result
            assert os.readlink(link) == (relative if link == wants else "/usr/lib/systemd/system/dep.service")
            other = link.parent / "original.service"
            result = subprocess.run([*add, "original.service", "missing.service"],
                                    env=dict(HOME=root), capture_output=True, text=True, timeout=3)
            assert result.returncode == 1 and not other.is_symlink(), result
            link.unlink()
            link.write_text("keep")
            result = subprocess.run([*add, "--force", "dep.service", "original.service"],
                                    env=dict(HOME=root), capture_output=True, text=True, timeout=3)
            assert result.returncode == 1 and link.read_text() == "keep", result
            assert os.readlink(other) == original

        offline = [sys.argv[1], "systemctl", f"--root={root}"]
        (vendor / "watch@.service").write_text(
            "[Install]\nDefaultInstance=blue\nUpheldBy=old.target\nUpheldBy=\nUpheldBy=multi-user.target\n")
        watch = upholds.parent / "watch@blue.service"
        for verb, status, output in (("is-enabled", 1, "disabled"), ("preset", 0, ""),
                                     ("is-enabled", 0, "enabled"), ("disable", 0, ""),
                                     ("is-enabled", 1, "disabled")):
            result = subprocess.run([*offline, verb, "watch@.service"], env=dict(HOME=root),
                                    capture_output=True, text=True, timeout=3)
            assert result.returncode == status and result.stdout.strip() == output, result
            if verb == "preset":
                assert os.readlink(watch) == "/usr/lib/systemd/system/watch@.service"
                assert not (units / "old.target.upholds").exists()
            if verb == "disable":
                assert not watch.is_symlink()
        result = subprocess.run([*offline, "enable", "watch@red.service"], env=dict(HOME=root),
                                capture_output=True, text=True, timeout=3)
        assert result.returncode == 0 and not watch.is_symlink(), result
        result = subprocess.run([*offline, "is-enabled", "watch@.service"], env=dict(HOME=root),
                                capture_output=True, text=True, timeout=3)
        assert result.returncode == 0 and result.stdout.strip() == "indirect", result
        watch.write_text("keep")
        for flags in ([], ["--force", "--quiet"]):
            result = subprocess.run([*offline, *flags, "enable", watch.name], env=dict(HOME=root),
                                    capture_output=True, text=True, timeout=3)
            assert result.returncode == 1 and str(watch) in result.stderr and watch.read_text() == "keep", result

        # An instance leaves its siblings and aliases to the shared template in place.
        template = "/usr/lib/systemd/system/watch@.service"
        shared = units / "worker@.service"
        shared.symlink_to(template)
        for folder in (wants.parent, requires.parent, upholds.parent):
            (folder / "blue-alias.service").symlink_to("/usr/lib/systemd/system/watch@blue.service")
            (folder / "shared.service").symlink_to(template)
        result = subprocess.run([*offline, "--quiet", "disable", "worker@blue.service"],
                                env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 0 and not result.stderr and watch.read_text() == "keep", result
        assert os.readlink(shared) == template and os.readlink(upholds.parent / "watch@red.service") == template
        for folder in (wants.parent, requires.parent, upholds.parent):
            assert not (folder / "blue-alias.service").is_symlink()
            assert os.readlink(folder / "shared.service") == template
        result = subprocess.run([*offline, "disable", "watch@.service"],
                                env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 0 and not shared.is_symlink() and watch.read_text() == "keep", result
        assert not (upholds.parent / "watch@red.service").is_symlink()
        for folder in (wants.parent, requires.parent, upholds.parent):
            assert not (folder / "shared.service").is_symlink()

        # Follow removed aliases by path, leaving unrelated names and non-unit links alone.
        (units / "redirect.service").symlink_to("/usr/lib/systemd/system/dep.service")
        (units / "second.service").symlink_to("redirect.service")
        (units / "notes.txt").symlink_to("/usr/lib/systemd/system/dep.service")
        for suffix in ("wants", "requires", "upholds"):
            folder = units / f"old.target.{suffix}"
            folder.mkdir()
            (folder / "stale.service").symlink_to("../second.service")
            (folder / "other.service").symlink_to("/opt/second.service")
            (folder / "redirect.service").symlink_to(original)
        result = subprocess.run([*offline, "reenable", "redirect.service"],
                                env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 1 and str(wants) in result.stderr and str(requires) in result.stderr, result
        assert wants.read_text() == requires.read_text() == "keep"
        assert os.readlink(upholds) == "/usr/lib/systemd/system/dep.service"
        assert not (units / "redirect.service").is_symlink() and not (units / "second.service").is_symlink()
        assert os.readlink(units / "notes.txt") == "/usr/lib/systemd/system/dep.service"
        for suffix in ("wants", "requires", "upholds"):
            folder = units / f"old.target.{suffix}"
            assert not (folder / "stale.service").is_symlink()
            assert os.readlink(folder / "other.service") == "/opt/second.service"
            assert os.readlink(folder / "redirect.service") == original
        assert os.readlink(direct) == "/dev/null"

        # A renamed external file is not an alias for a vendor unit of the same basename.
        (root / "opt/original.service").write_text("[Install]\nUpheldBy=multi-user.target\n")
        external = units / "linked.service"
        external.symlink_to("/opt/original.service")
        (upholds.parent / external.name).symlink_to("/opt/original.service")
        result = subprocess.run([*offline, "reenable", external.name],
                                env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 0 and not external.is_symlink(), result
        assert not (upholds.parent / external.name).is_symlink()
        assert os.readlink(wants.parent / "original.service") == original
        assert os.readlink(upholds.parent / "original.service") == "/opt/original.service"
        assert os.readlink(units / "original.service") == "/opt/original.service"

        # link protects existing aliases, while set-default replaces the old selection.
        (root / "outside").mkdir(exist_ok=True)
        (root / "outside/new.timer").write_text("[Timer]\nOnBootSec=1\n")
        (vendor / "new.target").write_text("[Unit]\nDescription=new\n")
        timer = units / "new.timer"
        default = units / "default.target"
        timer.symlink_to("/dev/null")
        default.symlink_to("/missing.target")
        link_timer = [*offline, "link", "/outside/new.timer"]
        select = [*offline, "set-default", "new.target"]
        result = subprocess.run(link_timer, env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 1 and os.readlink(timer) == "/dev/null", result
        result = subprocess.run([*link_timer, "--force", "/outside/missing.service"],
                                env=dict(HOME=root), capture_output=True, text=True, timeout=3)
        assert result.returncode == 1 and os.readlink(timer) == "/dev/null", result
        for args, dest, target in (([*link_timer, "--force"], timer, "/outside/new.timer"),
                                   (select, default, "/usr/lib/systemd/system/new.target")):
            old = os.readlink(dest)
            units.chmod(0o555)
            try:
                result = subprocess.run([*args, "--quiet"], env=dict(HOME=root), capture_output=True, text=True, timeout=3)
                assert result.returncode == 1 and str(dest) in result.stderr and os.readlink(dest) == old, result
            finally:
                units.chmod(0o755)
            result = subprocess.run(args, env=dict(HOME=root), capture_output=True, text=True, timeout=3)
            assert result.returncode == 0 and os.readlink(dest) == target, result
            dest.unlink()
            relative = os.path.relpath(root / target.lstrip("/"), units)
            dest.symlink_to(relative)
            result = subprocess.run(args, env=dict(HOME=root), capture_output=True, text=True, timeout=3)
            assert result.returncode == 0 and not result.stderr and os.readlink(dest) == relative, result
            dest.unlink()
            dest.write_text("keep")
            result = subprocess.run(args, env=dict(HOME=root), capture_output=True, text=True, timeout=3)
            assert result.returncode == 1 and dest.read_text() == "keep", result
            dest.unlink()

        # Install uses only the unit and template drop-ins. Reenable installs the
        # fragment itself, except when an instance still needs its drop-ins.
        name = "job-run.service"
        (vendor / name).write_text("[Install]\nWantedBy=multi-user.target\nAlias=first.service\n")
        (vendor / "side.service").write_text("[Install]\nWantedBy=extra.target\n")
        for parent, folder, settings in (
            (vendor, name + ".d", "WantedBy=old.target"),
            (units, name + ".d", "WantedBy=\nWantedBy=extra.target\nAlias=\nAlias=second-job.service\nAlso=side.service"),
            (units, "job-.service.d", "RequiredBy=old.target"),
            (units, "service.d", "UpheldBy=old.target"),
        ):
            (parent / folder).mkdir()
            filename = "10-job.conf" if folder == name + ".d" else f"20-{folder}.conf"
            (parent / folder / filename).write_text("[Install]\n" + settings + "\n")
        result = subprocess.run([*offline, "cat", name], env=dict(HOME=root),
                                capture_output=True, text=True, timeout=3)
        assert result.returncode == 0 and "WantedBy=old.target" not in result.stdout, result
        assert "RequiredBy=old.target" in result.stdout and "UpheldBy=old.target" in result.stdout, result
        for verb in ("enable", "enable", "reenable", "disable"):
            result = subprocess.run([*offline, "--quiet", verb, name], env=dict(HOME=root),
                                    capture_output=True, text=True, timeout=3)
            assert result.returncode == 0 and not result.stdout and not result.stderr, result
            assert (units / "extra.target.wants" / name).is_symlink() == (verb == "enable")
            assert (units / "extra.target.wants/side.service").is_symlink() == (verb == "enable")
            assert (units / "second-job.service").is_symlink() == (verb == "enable")
            assert (units / "first.service").is_symlink() == (verb == "reenable")
            assert (wants.parent / name).is_symlink() == (verb == "reenable")
            assert not any((folder / name).is_symlink() for folder in units.glob("old.target.*"))

        (vendor / "job-run@.service").write_text("[Install]\nDefaultInstance=blue\nWantedBy=multi-user.target\n")
        for parent, folder, settings in (
            (units, "job-run@.service.d", "WantedBy=extra.target"),
            (vendor, "job-run@blue.service.d", "RequiredBy=extra.target"),
        ):
            (parent / folder).mkdir()
            (parent / folder / "10-same.conf").write_text("[Install]\n" + settings + "\n")
        instance = "job-run@blue.service"
        for verb, arg in (("enable", instance), ("reenable", instance), ("reenable", "job-run@.service")):
            result = subprocess.run([*offline, "--quiet", verb, arg], env=dict(HOME=root),
                                    capture_output=True, text=True, timeout=3)
            assert result.returncode == 0 and not result.stdout and not result.stderr, result
            assert os.readlink(wants.parent / instance) == "/usr/lib/systemd/system/job-run@.service"
            assert not (units / "extra.target.wants" / instance).is_symlink()
            assert (units / "extra.target.requires" / instance).is_symlink() == (arg == instance)

        # Read a journal without a manager, including the default user directory.
        journal = [sys.argv[1], "journalctl"]
        logs = root / "state/log/bsys"
        logs.mkdir(parents=True)
        (logs / "0000000001.log").write_text("2026-12-23T10:00:00.000001Z 6 u.service t[1]: hello\n")
        for flags, env in ((["--user"], dict(XDG_STATE_HOME=root / "state")),
                           ([], dict(BSYS_LOG=logs)), (["-D", str(logs)], dict(BSYS_LOG=root))):
            result = subprocess.run([*journal, *flags, "-o", "json"], env=dict(HOME=root, **env),
                                    capture_output=True, text=True, timeout=3)
            assert result.returncode == 0 and not result.stderr, result
            record = json.loads(result.stdout)
            assert record["MESSAGE"] == "hello" and record["_HOSTNAME"] == socket.gethostname(), result
        result = subprocess.run([*journal, "--priority", "invalid", "--version"], env=dict(HOME=root),
                                capture_output=True, text=True, timeout=3)
        assert result.returncode == 1 and "Unknown log level" in result.stderr and not result.stdout, result

        os.mkfifo(root / "logout")
        logout = os.open(root / "logout", os.O_RDWR)
        (root / "probe.service").write_text(
            "[Unit]\nDefaultDependencies=no\nStartLimitBurst=2\nStartLimitIntervalSec=30s\n"
            f"[Service]\nWorkingDirectory={root}\nExecStart=/bin/sh -c 'read line < logout'\n"
            "Restart=always\nRestartSec=40ms\n")
        (root / "timeout.service").write_text(
            "[Unit]\nDefaultDependencies=no\nStartLimitBurst=2\nStartLimitIntervalSec=30s\n"
            f"[Service]\nWorkingDirectory={root}\nExecStart=/bin/sh -c 'read line < logout; exit 42'\n"
            "RuntimeMaxSec=500ms\nRestart=on-failure\nRestartSec=1s\n")
        deadline = (int(time.monotonic()) + 3600) * 1_000_000
        for name, offset in (("alpha", 1), ("beta", 0), ("aardvark", 1)):
            (root / f"{name}.timer").write_text(
                f"[Unit]\nDefaultDependencies=no\n[Timer]\nOnBootSec={deadline + offset}us\nUnit=probe.service\n")
        for name in ("alpha", "beta"):
            (root / f"{name}.socket").write_text(
                f"[Unit]\nDefaultDependencies=no\n[Socket]\nListenStream={root}/{name}.sock\nService=probe.service\n")
        (root / "Multi.socket").write_text(
            "[Unit]\nDefaultDependencies=no\n[Socket]\nService=probe.service\n"
            f"ListenStream={root}/z.sock\nListenStream={root}/alpha.sock\n"
            f"ListenDatagram={root}/a (local) path.sock\n")
        try:
            check()
        finally:
            # CLONE_PARENT makes the logger, socket keeper and service our children too.
            for child in Path("/proc/thread-self/children").read_text().split():
                try:
                    os.kill(int(child), signal.SIGKILL)
                except ProcessLookupError:
                    pass
            while True:
                try:
                    os.wait()
                except ChildProcessError:
                    break
