#!/usr/bin/env python3
"""Throwaway check: can OpenShell be Lazaret's sandbox on this machine?

Creates one temporary sandbox, answers the six questions in section 7 of
docs/design.md, then deletes the sandbox. No AI model is involved.

Usage: python3 spikes/check_sandbox.py
"""

import hashlib
import os
import platform
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
from pathlib import Path

NAME = f"lazaret-check-{os.getpid()}"
IMAGE = "python:3.13-slim"
MIN_FREE_MEMORY = 25  # percent of the Mac's memory, about 4 GB out of 16

# Only Python may connect, and only to pypi.org. Everything else is denied.
POLICY = """\
version: 1
filesystem_policy:
  include_workdir: true
  read_only: [/bin, /usr, /lib, /proc, /dev/urandom, /etc, /var/log, /sys/fs/cgroup]
  read_write: [/tmp, /dev/null]
landlock:
  compatibility: best_effort
network_policies:
  pypi:
    endpoints:
      - host: pypi.org
        port: 443
    binaries:
      - path: /usr/local/bin/python3.13
"""

# Runs inside the sandbox, around each command: guard.py SECONDS COMMAND...
# It stops the command after SECONDS, then stops everything the command left
# running. OpenShell's own timeout leaves processes behind, and Linux's
# `timeout` can't help: it signals a process group, which OpenShell forbids.
GUARD = """\
import ctypes, glob, os, signal, subprocess, sys, time

def descendants():
    parents = {}
    for path in glob.glob("/proc/[0-9]*/stat"):
        try:
            state, parent = open(path).read().rpartition(")")[2].split()[:2]
        except OSError:
            continue  # it ended while we were looking
        if state != "Z":
            parents[int(path.split("/")[2])] = int(parent)
    found = {os.getpid()}
    while new := {pid for pid, parent in parents.items() if parent in found} - found:
        found |= new
    return found - {os.getpid()}

# Become the parent of orphaned descendants (PR_SET_CHILD_SUBREAPER), so that
# a process can't get away by detaching itself.
if ctypes.CDLL(None).prctl(36, 1, 0, 0, 0) != 0:
    sys.exit("guard: prctl failed")

command = subprocess.Popen(sys.argv[2:])
try:
    code = command.wait(float(sys.argv[1]))
except subprocess.TimeoutExpired:
    code = 124

for attempt in range(50):
    left = descendants()
    if not left:
        break
    for pid in left:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
    time.sleep(0.05)
else:
    sys.exit("guard: some processes could not be stopped")
sys.exit(code if code >= 0 else 128 - code)
"""


# --- Helpers ---------------------------------------------------------------

def run(*args, timeout=120):
    """Run a program on the Mac, without a shell."""
    return subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True,
                          text=True, errors="replace", timeout=timeout)


def must(*args, timeout=120):
    """Same as run(), but raise an error if the program fails."""
    result = run(*args, timeout=timeout)
    if result.returncode != 0:
        output = (result.stderr or result.stdout).strip()
        raise RuntimeError(f"{' '.join(args[:3])} failed: {output[-600:]}")
    return result


def in_sandbox(*command, timeout=30):
    """Run a command in the sandbox.

    GUARD enforces `timeout`. The two longer timeouts are safety nets. Python's
    -I option stops files in the sandbox from replacing the modules GUARD uses.
    """
    return run("openshell", "sandbox", "exec", "--name", NAME, "--no-tty",
               "--no-login-shell", "--timeout", str(timeout + 10), "--",
               "python3", "-I", "-c", GUARD, str(timeout), *command,
               timeout=timeout + 30)


def snapshot(folder):
    """Map each file's relative path to a hash of its content."""
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(folder.rglob("*"))
            if p.is_file() and ".git" not in p.relative_to(folder).parts}


def can_connect(host):
    """Can the Mac itself reach this host?"""
    try:
        socket.create_connection((host, 443), timeout=10).close()
        return True
    except OSError:
        return False


# --- Checks: each returns (passed, detail) ----------------------------------

def check_output(tmp):
    r = in_sandbox("bash", "-c", "printf out; printf err >&2; exit 7")
    passed = r.returncode == 7 and r.stdout == "out" and "err" in r.stderr
    return passed, f"exit={r.returncode} stdout={r.stdout!r} stderr={r.stderr!r}"


def check_timeout(tmp):
    start = time.monotonic()
    r = in_sandbox("bash", "-c", "setsid sleep 4242 & sleep 4242 & sleep 4242",
                   timeout=5)
    elapsed = time.monotonic() - start
    time.sleep(3)

    # A timeout that only stops waiting would leave these three running: one
    # detached, one in the background and one in the foreground.
    count = ("import glob\n"
             "n = 0\n"
             "for f in glob.glob('/proc/[0-9]*/cmdline'):\n"
             "    try: n += open(f, 'rb').read() == b'sleep\\0' + b'4242\\0'\n"
             "    except OSError: pass\n"
             "print(n)")
    left = in_sandbox("python3", "-c", count)
    survivors = left.stdout.strip() if left.returncode == 0 else "unknown"
    passed = r.returncode == 124 and elapsed < 20 and survivors == "0"
    return passed, (f"exit={r.returncode} (124 expected) after {elapsed:.0f}s, "
                    f"processes still running: {survivors}")


def check_files(tmp):
    source, returned = tmp / "project", tmp / "returned"
    expected = snapshot(source)

    must("openshell", "sandbox", "upload", NAME, str(source), "--no-git-ignore")
    # The agent's work: add one file, change one, delete one.
    work = in_sandbox("bash", "-c", "cd /sandbox/project && printf new > added.txt "
                                    "&& printf changed > notes.txt && rm old.txt")
    if work.returncode != 0:
        return False, f"could not edit the uploaded files: {work.stderr.strip()}"
    returned.mkdir()
    must("openshell", "sandbox", "download", NAME, "project", str(returned))

    expected["added.txt"] = hashlib.sha256(b"new").hexdigest()
    expected["notes.txt"] = hashlib.sha256(b"changed").hexdigest()
    del expected["old.txt"]
    expected.pop("ignored.txt")  # covered by the next check
    root = returned / "project" if (returned / "project").is_dir() else returned
    actual = snapshot(root)
    actual.pop("ignored.txt", None)

    wrong = sorted(k for k in expected.keys() | actual.keys()
                   if expected.get(k) != actual.get(k))
    return not wrong, f"{len(expected)} files compared, differences: {wrong or 'none'}"


def check_gitignore(tmp):
    r = in_sandbox("test", "-f", "/sandbox/project/ignored.txt")
    return r.returncode == 0, ("ignored file was copied" if r.returncode == 0
                               else "ignored file is missing")


def check_network(tmp):
    # If the Mac can't reach these, a failure in the sandbox proves nothing.
    offline = [h for h in ("pypi.org", "example.com", "1.1.1.1") if not can_connect(h)]
    if offline:
        return False, f"inconclusive: the Mac itself can't reach {offline}"

    fetch = "import sys, urllib.request as u; u.urlopen(sys.argv[1], timeout=15)"
    direct = "import socket; socket.create_connection(('1.1.1.1', 443), timeout=10)"
    allowed = in_sandbox("python3", "-c", fetch, "https://pypi.org/simple/pip/")
    blocked = in_sandbox("python3", "-c", fetch, "https://example.com/")
    bypass = in_sandbox("python3", "-c", direct)

    def show(r):
        return "reached" if r.returncode == 0 else (r.stderr.strip().splitlines() or ["failed"])[-1]

    # Exit code 1 is a Python error; other codes mean the test itself broke.
    passed = (allowed.returncode, blocked.returncode, bypass.returncode) == (0, 1, 1)
    return passed, (f"\n      pypi.org (allowed):       {show(allowed)}"
                    f"\n      example.com (not listed): {show(blocked)}"
                    f"\n      1.1.1.1 (direct):         {show(bypass)}")


def check_memory(tmp):
    stats = run("docker", "stats", "--no-stream", "--format", "{{.Name}}: {{.MemUsage}}")
    containers = "".join(f"\n      {line}" for line in stats.stdout.splitlines())
    if platform.system() != "Darwin":
        return False, f"inconclusive: free memory is only measured on macOS{containers}"
    match = re.search(r"free percentage: (\d+)%", run("memory_pressure", "-Q").stdout)
    if not match:
        return False, f"inconclusive: could not read free memory{containers}"
    free = int(match.group(1))
    return free >= MIN_FREE_MEMORY, f"{free}% free with the sandbox running{containers}"


CHECKS = [
    ("Output, errors and exit code are returned", check_output),
    ("A hanging command is stopped", check_timeout),
    ("Files survive the trip in and out", check_files),
    ("Files listed in .gitignore are copied", check_gitignore),
    ("Unlisted websites are blocked", check_network),
    ("Enough memory is left", check_memory),
]


# --- Main ------------------------------------------------------------------

def make_test_project(folder):
    """A small Git project with a few awkward files."""
    (folder / "sub folder").mkdir(parents=True)
    (folder / "notes.txt").write_text("original")
    (folder / "old.txt").write_text("to be deleted")
    (folder / "empty.txt").touch()
    (folder / "sub folder" / "random.bin").write_bytes(os.urandom(5_000_000))
    (folder / ".gitignore").write_text("ignored.txt\n")
    (folder / "ignored.txt").write_text("ignored by Git")
    must("git", "init", "-q", str(folder))


def main():
    missing = [tool for tool in ("openshell", "docker", "git") if not shutil.which(tool)]
    if missing:
        sys.exit(f"Not installed: {', '.join(missing)}")
    print(must("openshell", "--version").stdout.strip())
    if run("openshell", "status").returncode != 0:
        sys.exit("The OpenShell gateway isn't answering. Restart it with:\n"
                 "  brew services restart nvidia/openshell/openshell\n"
                 "If that doesn't help, read the end of its log:\n"
                 "  tail -n 40 \"$(brew --prefix)/var/log/openshell/openshell-gateway.err.log\"")

    failures = 0
    with tempfile.TemporaryDirectory() as folder:
        tmp = Path(folder)
        make_test_project(tmp / "project")
        policy = tmp / "policy.yaml"
        policy.write_text(POLICY)
        try:
            print(f"Creating sandbox {NAME} (the first run downloads images)...\n")
            must("openshell", "sandbox", "create", "--name", NAME, "--from", IMAGE,
                 "--policy", str(policy), "--cpu", "2", "--memory", "2Gi", "--detach",
                 timeout=900)
            for title, check in CHECKS:
                try:
                    passed, detail = check(tmp)
                except Exception as error:
                    passed, detail = False, f"{type(error).__name__}: {error}"
                failures += not passed
                print(f"{'PASS' if passed else 'FAIL'}  {title}\n      {detail.strip()}")
        finally:
            print(f"\nDeleting sandbox {NAME}...")
            if run("openshell", "sandbox", "delete", NAME).returncode != 0:
                print(f"Could not delete it. Run: openshell sandbox delete {NAME}")

    print(f"\n{len(CHECKS) - failures} of {len(CHECKS)} checks passed")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
