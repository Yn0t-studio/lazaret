"""Sandbox lifecycle and command execution through the openshell CLI.

The sandbox starts empty (file copy in/out is spec 003) and its policy lists
no network_policies entries: OpenShell's networking is default-deny, so all
egress is blocked until a later spec allows specific sites. Each run() gets
a fresh shell: files persist between calls, but cd and environment variables
do not.

Every command runs under the guard script (guard.py), which enforces the
timeout inside the sandbox and kills surviving descendant processes;
OpenShell's own --timeout remains as a safety net.
"""

import os
import shutil
import subprocess
import tempfile
from typing import Protocol, TypedDict

from .guard import GUARD, TIMEOUT_EXIT_CODE

IMAGE = "python:3.13-slim"
CPU = "2"
MEMORY = "2Gi"

POLICY = """\
version: 1
filesystem_policy:
  include_workdir: true
  read_only: [/bin, /usr, /lib, /proc, /dev/urandom, /etc, /var/log, /sys/fs/cgroup]
  read_write: [/tmp, /dev/null]
landlock:
  compatibility: best_effort
"""


class Result(TypedDict):
    stdout: str
    stderr: str
    exit_code: int
    timed_out: bool


class Sandbox(Protocol):
    def start(self) -> None: ...
    def run(self, command: str, timeout: int) -> Result: ...
    def stop(self) -> None: ...


class SandboxError(Exception):
    """The openshell CLI is unavailable or a sandbox operation failed."""


def _run_cli(args, timeout):
    """Run the openshell CLI without a shell, capturing its output."""
    try:
        return subprocess.run(["openshell", *args], stdin=subprocess.DEVNULL,
                              capture_output=True, text=True,
                              errors="replace", timeout=timeout)
    except FileNotFoundError:
        raise SandboxError(
            "openshell is not on PATH. Install OpenShell 0.1.12 as described "
            "in checks/README.md.") from None
    except subprocess.TimeoutExpired:
        raise SandboxError(
            f"openshell {' '.join(args[:2])} did not answer within "
            f"{timeout} s. Check the gateway with: openshell status") from None


GATEWAY_HINT = """\
The OpenShell gateway isn't answering. Restart it with:
  brew services restart nvidia/openshell/openshell
If that doesn't help, read the end of its log:
  tail -n 40 "$(brew --prefix)/var/log/openshell/openshell-gateway.err.log\""""


def _failure(result):
    output = (result.stderr or result.stdout).strip()
    message = output[-600:]
    if "gateway" in output.lower():
        message += "\n" + GATEWAY_HINT
    return message


class OpenShellSandbox:
    """One OpenShell sandbox, created on start() and deleted on stop()."""

    def __init__(self, name=None):
        self.name = name or f"lazaret-{os.getpid()}"
        self._started = False

    def start(self):
        """Create the empty, egress-denied sandbox."""
        if self._started:
            raise SandboxError(f"sandbox {self.name!r} is already started")
        if shutil.which("openshell") is None:
            raise SandboxError(
                "openshell is not on PATH. Install OpenShell 0.1.12 as "
                "described in checks/README.md.")
        with tempfile.NamedTemporaryFile("w", suffix=".yaml",
                                         delete=False) as policy_file:
            policy_file.write(POLICY)
            policy_path = policy_file.name
        try:
            result = _run_cli(["sandbox", "create", "--name", self.name,
                               "--from", IMAGE, "--policy", policy_path,
                               "--cpu", CPU, "--memory", MEMORY, "--detach"],
                              timeout=900)
        finally:
            os.unlink(policy_path)
        if result.returncode != 0:
            raise SandboxError(f"could not create sandbox {self.name!r}: "
                               f"{_failure(result)}")
        self._started = True

    def run(self, command, timeout):
        """Run a command in a fresh shell and capture the result.

        The guard enforces `timeout` seconds and kills surviving descendants;
        it exits 124 when the command was stopped, reported as timed_out=True.
        """
        if not self._started:
            raise SandboxError("the sandbox is not started; call start() first")
        result = _run_cli(["sandbox", "exec", "--name", self.name, "--no-tty",
                           "--no-login-shell", "--timeout", str(timeout + 10),
                           "--", "python3", "-I", "-c", GUARD, str(timeout),
                           "bash", "-c", command],
                          timeout=timeout + 30)
        return Result(stdout=result.stdout, stderr=result.stderr,
                      exit_code=result.returncode,
                      timed_out=result.returncode == TIMEOUT_EXIT_CODE)

    def stop(self):
        """Delete the sandbox. Does nothing if it was never started."""
        if not self._started:
            return
        result = _run_cli(["sandbox", "delete", self.name], timeout=120)
        self._started = False
        if result.returncode != 0:
            raise SandboxError(f"could not delete sandbox {self.name!r}: "
                               f"{_failure(result)}")

    def upload(self, source):
        raise NotImplementedError("file copy in arrives with spec 003")

    def download(self, destination):
        raise NotImplementedError("file copy out arrives with spec 003")
