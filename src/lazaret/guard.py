"""The guard script, injected into the sandbox around every command.

Adapted from the proven GUARD in checks/check_sandbox.py. It runs inside the
sandbox as `python3 -I -c GUARD SECONDS COMMAND...` and enforces the command
timeout that OpenShell's own --timeout cannot: after SECONDS it stops the
command and everything the command left running, then exits 124.

Two mechanisms make the kill reliable:

- PR_SET_CHILD_SUBREAPER makes the guard the parent of orphaned descendants,
  so a process cannot get away by detaching itself.
- Descendants are found by walking /proc parent links and killed with
  SIGKILL, repeatedly, until none survive.

Linux's `timeout` cannot be used instead: it signals a process group, which
OpenShell forbids.
"""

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

TIMEOUT_EXIT_CODE = 124
