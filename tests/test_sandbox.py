"""Tests for the OpenShell sandbox (spec 002, task 2).

Unit tests mock the openshell CLI and run anywhere. Integration tests are
marked slow and skipped when openshell is not on PATH; run them on the Mac
mini with `pytest -m slow` (the first run downloads images and takes minutes).
They create one temporary sandbox and delete it afterwards.
"""

import os
import shlex
import shutil
import subprocess
import time

import pytest

from lazaret import sandbox as sandbox_module
from lazaret.guard import GUARD
from lazaret.sandbox import (IMAGE, OpenShellSandbox, Result, SandboxError)


def fake_cli(monkeypatch, returncode=0, stdout="", stderr="", responder=None):
    """Replace subprocess.run inside sandbox.py and capture the commands."""
    calls = []

    def fake_run(command, **kwargs):
        calls.append((command, kwargs))
        if responder is not None:
            return responder(command)
        return subprocess.CompletedProcess(command, returncode,
                                           stdout=stdout, stderr=stderr)

    monkeypatch.setattr(sandbox_module.subprocess, "run", fake_run)
    monkeypatch.setattr(sandbox_module.shutil, "which",
                        lambda tool: f"/usr/local/bin/{tool}")
    return calls


def test_default_name_includes_the_pid():
    assert OpenShellSandbox().name == f"lazaret-{os.getpid()}"
    assert OpenShellSandbox(name="other").name == "other"


def test_start_creates_an_empty_egress_denied_sandbox(monkeypatch):
    calls = fake_cli(monkeypatch)
    box = OpenShellSandbox(name="test-box")
    box.start()

    command, kwargs = calls[0]
    assert command[:4] == ["openshell", "sandbox", "create", "--name"]
    assert "test-box" in command
    assert command[command.index("--from") + 1] == IMAGE
    assert command[command.index("--cpu") + 1] == "2"
    assert command[command.index("--memory") + 1] == "2Gi"
    assert "--detach" in command
    assert kwargs["capture_output"] is True

    policy_path = command[command.index("--policy") + 1]
    assert not os.path.exists(policy_path)  # removed once creation finished


def test_start_policy_denies_all_egress(monkeypatch):
    captured = {}

    def fake_run(command, **kwargs):
        if "--policy" in command:
            with open(command[command.index("--policy") + 1]) as f:
                captured["policy"] = f.read()
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    monkeypatch.setattr(sandbox_module.subprocess, "run", fake_run)
    monkeypatch.setattr(sandbox_module.shutil, "which",
                        lambda tool: f"/usr/local/bin/{tool}")
    OpenShellSandbox(name="test-box").start()

    policy = captured["policy"]
    assert "network_policies" not in policy  # default-deny: nothing allowed
    assert "include_workdir: true" in policy


def test_start_without_openshell_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(sandbox_module.shutil, "which", lambda tool: None)
    with pytest.raises(SandboxError, match="openshell"):
        OpenShellSandbox(name="test-box").start()


def test_start_failure_reports_the_cli_error(monkeypatch):
    fake_cli(monkeypatch, returncode=1, stderr="gateway not answering")
    with pytest.raises(SandboxError, match="gateway not answering"):
        OpenShellSandbox(name="test-box").start()


def test_gateway_failure_includes_the_restart_hint(monkeypatch):
    fake_cli(monkeypatch, returncode=1,
             stderr="Error: failed to connect to gateway 'openshell' "
                    "at https://localhost:1767")
    with pytest.raises(SandboxError) as error:
        OpenShellSandbox(name="test-box").start()
    assert "brew services restart nvidia/openshell/openshell" in str(error.value)


def test_other_failures_do_not_include_the_gateway_hint(monkeypatch):
    fake_cli(monkeypatch, returncode=1, stderr="image not found")
    with pytest.raises(SandboxError) as error:
        OpenShellSandbox(name="test-box").start()
    assert "brew services restart" not in str(error.value)


def test_run_before_start_is_an_error(monkeypatch):
    fake_cli(monkeypatch)
    with pytest.raises(SandboxError, match="start"):
        OpenShellSandbox(name="test-box").run("true", timeout=30)


def test_run_captures_stdout_stderr_and_exit_code(monkeypatch):
    def responder(command):
        if "exec" in command:
            return subprocess.CompletedProcess(command, 7, stdout="out",
                                               stderr="err")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    calls = fake_cli(monkeypatch, responder=responder)
    box = OpenShellSandbox(name="test-box")
    box.start()
    result = box.run("printf out; printf err >&2; exit 7", timeout=30)

    assert result == Result(stdout="out", stderr="err", exit_code=7,
                            timed_out=False)
    command, kwargs = calls[1]
    assert command[:3] == ["openshell", "sandbox", "exec"]
    assert "--no-tty" in command and "--no-login-shell" in command
    assert command[-3:] == ["bash", "-c", "printf out; printf err >&2; exit 7"]
    assert command[command.index("--timeout") + 1] == "40"  # safety net
    assert kwargs["timeout"] == 60

    python = command.index("python3")
    assert command[python + 1:python + 3] == ["-I", "-c"]
    assert command[python + 3] == GUARD
    assert command[python + 4] == "30"  # the guard's timeout, in seconds


def test_run_reports_the_guard_timeout(monkeypatch):
    def responder(command):
        if "exec" in command:
            return subprocess.CompletedProcess(command, 124, stdout="",
                                               stderr="")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    fake_cli(monkeypatch, responder=responder)
    box = OpenShellSandbox(name="test-box")
    box.start()
    result = box.run("sleep 4242", timeout=5)
    assert result["exit_code"] == 124
    assert result["timed_out"] is True


def test_guard_becomes_subreaper_and_kills_descendants():
    assert "prctl(36, 1" in GUARD  # PR_SET_CHILD_SUBREAPER
    assert "SIGKILL" in GUARD
    assert "124" in GUARD


def test_stop_deletes_the_sandbox(monkeypatch):
    calls = fake_cli(monkeypatch)
    box = OpenShellSandbox(name="test-box")
    box.start()
    box.stop()
    assert calls[-1][0] == ["openshell", "sandbox", "delete", "test-box"]
    with pytest.raises(SandboxError, match="start"):
        box.run("true", timeout=30)


def test_stop_before_start_does_nothing(monkeypatch):
    calls = fake_cli(monkeypatch)
    OpenShellSandbox(name="test-box").stop()
    assert calls == []


def test_file_transfer_is_not_implemented_yet(monkeypatch):
    fake_cli(monkeypatch)
    box = OpenShellSandbox(name="test-box")
    with pytest.raises(NotImplementedError):
        box.upload("folder")
    with pytest.raises(NotImplementedError):
        box.download("folder")


requires_openshell = pytest.mark.skipif(
    shutil.which("openshell") is None, reason="openshell is not on PATH")


@pytest.fixture(scope="module")
def box():
    sandbox = OpenShellSandbox(name=f"lazaret-test-{os.getpid()}")
    sandbox.start()
    yield sandbox
    sandbox.stop()


@pytest.mark.slow
@requires_openshell
def test_integration_output_errors_and_exit_code(box):
    result = box.run("printf out; printf err >&2; exit 7", timeout=30)
    assert result["stdout"] == "out"
    assert "err" in result["stderr"]
    assert result["exit_code"] == 7
    assert result["timed_out"] is False


@pytest.mark.slow
@requires_openshell
def test_integration_sandbox_starts_empty(box):
    result = box.run('test -z "$(ls -A)"', timeout=30)
    assert result["exit_code"] == 0, result["stderr"]


@pytest.mark.slow
@requires_openshell
def test_integration_files_persist_but_shell_state_does_not(box):
    first = box.run("mkdir -p /tmp/lazaret-it && echo hello > "
                    "/tmp/lazaret-it/f.txt && cd /tmp/lazaret-it && "
                    "export LAZARET_IT=42", timeout=30)
    assert first["exit_code"] == 0, first["stderr"]

    kept = box.run("cat /tmp/lazaret-it/f.txt", timeout=30)
    assert kept["stdout"].strip() == "hello"  # files persist

    cwd = box.run("pwd", timeout=30)
    assert cwd["stdout"].strip() != "/tmp/lazaret-it"  # cd does not persist

    variable = box.run('echo "${LAZARET_IT:-unset}"', timeout=30)
    assert variable["stdout"].strip() == "unset"  # variables do not persist


@pytest.mark.slow
@requires_openshell
def test_integration_egress_is_denied(box):
    result = box.run("python3 -c \"import urllib.request; "
                     "urllib.request.urlopen('https://example.com', "
                     "timeout=10)\"", timeout=30)
    assert result["exit_code"] != 0


@pytest.mark.slow
@requires_openshell
def test_integration_timeout_kills_the_command_and_its_descendants(box):
    start = time.monotonic()
    result = box.run("setsid sleep 4242 & sleep 4242 & sleep 4242", timeout=5)
    elapsed = time.monotonic() - start
    time.sleep(3)

    # One detached, one background and one foreground sleeper: a timeout that
    # only stopped waiting would leave all three running.
    count = ("import glob\n"
             "n = 0\n"
             "for f in glob.glob('/proc/[0-9]*/cmdline'):\n"
             "    try: n += open(f, 'rb').read() == b'sleep\\0' + b'4242\\0'\n"
             "    except OSError: pass\n"
             "print(n)")
    left = box.run(f"python3 -c {shlex.quote(count)}", timeout=30)
    survivors = (left["stdout"].strip() if left["exit_code"] == 0
                 else "unknown")

    assert result["timed_out"] is True
    assert result["exit_code"] == 124
    assert elapsed < 20
    assert survivors == "0"
