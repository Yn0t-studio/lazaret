# Plan: Minimal loop

Spec: specs/002-minimal-loop/spec.md

## Approach

Build a Python harness that runs on the Mac (outside the sandbox) and drives a
model on OpenRouter through a terminal chat loop. The harness owns the
OpenRouter key, enforces all limits, and writes the session log. The only tool
in this spec is `shell`, which runs inside an OpenShell sandbox via the
`openshell` CLI — the same mechanism proven in spec 001. The obvious
alternative, letting the model call the OpenRouter API directly from inside the
sandbox, is rejected: the key would enter the sandbox, violating security rule
3 (design section 6). Another alternative, using the OpenShell Python SDK
instead of the CLI, is rejected per the design decision (section 4): the CLI
covers commands, timeouts, exit codes and file transfer with no extra
dependency.

For spec 002 there is no file copy in/out yet (that is spec 003). The sandbox
starts empty; the shell tool runs commands in it and returns stdout, stderr and
exit code. A guard script (adapted from `checks/check_sandbox.py`) wraps every
command inside the sandbox to enforce the 120-second timeout and kill
surviving processes — OpenShell's own `--timeout` leaves processes behind.

## Changes

- New: `pyproject.toml` — project metadata, Python >= 3.11, dependency on
  `openai` (OpenAI-compatible client for OpenRouter).
- New: `src/lazaret/__init__.py` — package marker.
- New: `src/lazaret/config.py` — loads `.env` (OpenRouter key, model name) and
  limits (30 steps, 120 s, 20 000 chars) from environment or defaults. The key
  never leaves the Mac process.
- New: `src/lazaret/model.py` — thin async wrapper around the OpenAI client
  pointed at OpenRouter. Exposes `chat(messages, tools) -> response`.
- New: `src/lazaret/sandbox.py` — `Sandbox` protocol plus `OpenShellSandbox`
  implementation using the `openshell` CLI. Methods: `start()`, `run(command,
  timeout) -> Result`, `stop()`. `upload`/`download` are stubs raised as
  `NotImplementedError` (spec 003). The `run` method wraps the command in the
  guard script for timeout enforcement.
- New: `src/lazaret/guard.py` — the guard script source string, adapted from
  `checks/check_sandbox.py`: subreaper + descendant kill on timeout. Injected
  into the sandbox at each `run` call via `python3 -I -c`.
- New: `src/lazaret/tools.py` — tool definitions in OpenAI function-calling
  format. Only `shell(command: str)` in this spec. Validates arguments.
- New: `src/lazaret/loop.py` — the agent loop: sends messages to the model,
  dispatches tool requests to the sandbox, truncates results over 20 000
  chars, counts steps and stops at 30, writes each step to the log.
- New: `src/lazaret/log.py` — appends JSON lines to a session log file outside
  any shared folder (default `~/.lazaret/logs/<timestamp>.log`).
- New: `src/lazaret/cli.py` — terminal REPL: reads user input, prints model
  replies, handles `/quit`. Entry point `lazaret` via `pyproject.toml` script.
- New: `src/lazaret/__main__.py` — `python -m lazaret` support.
- New: `tests/test_loop.py` — unit tests for step counting, truncation, and
  tool dispatch with a fake sandbox and fake model.
- New: `tests/test_sandbox.py` — integration test for `OpenShellSandbox.run`
  covering output/exit-code capture and timeout kill (marked slow, requires
  OpenShell installed).
- New: `tests/test_config.py` — tests that the key is loaded from `.env` and
  never written to the log.
- New: `.env.example` — template showing required variables without values.

## Data & interfaces

**Sandbox protocol** (from design section 5):

```python
class Result(TypedDict):
    stdout: str
    stderr: str
    exit_code: int
    timed_out: bool

class Sandbox(Protocol):
    def start(self) -> None: ...
    def run(self, command: str, timeout: int) -> Result: ...
    def stop(self) -> None: ...
```

**Tool definition** (OpenAI function-calling format):

```json
{
  "type": "function",
  "function": {
    "name": "shell",
    "description": "Run a shell command inside the sandbox. Files persist between calls; cd and environment variables do not.",
    "parameters": {
      "type": "object",
      "properties": {
        "command": {"type": "string", "description": "The shell command to run."}
      },
      "required": ["command"]
    }
  }
}
```

**Session log**: JSON lines, one per event. Each line has `timestamp`,
`event` (one of `user_message`, `model_response`, `tool_request`,
`tool_result`, `limit_hit`), and a `data` object. Written to
`~/.lazaret/logs/<ISO-timestamp>.log`. The OpenRouter key is never logged.

**Config** (environment variables, loaded from `.env` in the working
directory):

| Variable | Default | Meaning |
|---|---|---|
| `OPENROUTER_API_KEY` | (required) | OpenRouter key, stays on the Mac |
| `LAZARET_MODEL` | `openai/gpt-4o-mini` | OpenRouter model identifier |
| `LAZARET_MAX_STEPS` | `30` | Step limit per task |
| `LAZARET_COMMAND_TIMEOUT` | `120` | Seconds per shell command |
| `LAZARET_MAX_RESULT_CHARS` | `20000` | Tool result truncation threshold |

**OpenShell sandbox creation**: adapted from `checks/check_sandbox.py`.
Image `python:3.13-slim`, network policy denying all egress (no allowed sites
yet — open question Q2), 2 CPU, 2 GiB memory. Sandbox name includes the
process PID. Deleted on `stop()`.

## Test strategy

| Test | Level | Acceptance criterion |
|---|---|---|
| `test_config.py`: key loaded from `.env`, absent from log lines | unit | AC2 |
| `test_loop.py`: loop stops at 30 steps | unit | AC6 |
| `test_loop.py`: tool result over 20 000 chars is truncated before going to the model | unit | AC7 |
| `test_loop.py`: every step writes a log line | unit | AC8 |
| `test_loop.py`: shell tool request dispatches to sandbox and returns stdout/stderr/exit_code to the model | unit (fake sandbox) | AC3 |
| `test_loop.py`: fresh shell per command (no `cd` persistence) | unit (fake sandbox asserts each call is independent) | AC5 |
| `test_sandbox.py`: command exceeding 120 s is killed, `timed_out=True` returned | integration (requires OpenShell) | AC4 |
| `test_sandbox.py`: stdout, stderr, exit code captured correctly | integration (requires OpenShell) | AC3 |
| Manual on Mac mini: start harness, type a message, see the reply | manual | AC1 |

Unit tests use `pytest` with fake implementations of `Sandbox` and the model
client — no network or OpenShell needed. Integration tests are marked
`@pytest.mark.slow` and skipped when `openshell` is not on `PATH`.

## Risks / open questions

- **Q1 (from spec): Which OpenRouter model?** The plan defaults to
  `openai/gpt-4o-mini` as a cheap, fast default configurable via
  `LAZARET_MODEL`. The spec's proposed approach — compare two or three models
  on the first real task — is deferred until spec 003 (file handling) makes
  real tasks possible.
- **Q2 (from spec): Which websites are allowed?** Default: none. The sandbox
  network policy denies all egress. No web tool exists in this spec anyway.
- **OpenShell 0.1.13+ drops the Docker driver on Mac** (issue #2). This spec
  pins OpenShell 0.1.12, same as spec 001. If the user has a newer version,
  the sandbox tests fail at creation time with a clear error.
- **Guard script duplication**: `guard.py` adapts the GUARD string from
  `checks/check_sandbox.py`. The two will drift; spec 003 or a later refactor
  can extract a shared module. Accepted for now to keep spec 002 self-contained.
- **No file copy in/out**: the sandbox starts empty and has no access to the
  shared folder. This is intentional — file handling is spec 003. The agent
  can only be used with test files until then, as the spec states.
