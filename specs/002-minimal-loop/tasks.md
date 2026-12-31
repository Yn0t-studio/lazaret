# Tasks: Minimal loop

Each task maps to acceptance criteria (AC) in spec.md and ends with the suite green.

- [x] 1. Build the terminal-chat walking skeleton with non-secret
  configuration, macOS Keychain retrieval, and an OpenRouter model wrapper.
  Files: `pyproject.toml`, `src/lazaret/__init__.py`,
  `src/lazaret/config.py`, `src/lazaret/secrets.py`,
  `src/lazaret/model.py`, `src/lazaret/cli.py`,
  `src/lazaret/__main__.py`, `tests/test_config.py`,
  `tests/test_secrets.py`, `README.md`.
  Done when: the documented Mac mini setup lets the user enter a message,
  see the model's reply, and quit with `/quit`; mocked Keychain tests cover
  success, missing items, and denied access without exposing the key; the key
  is never written to configuration, logs, or the sandbox; and the full test
  suite passes (AC1, AC2).
- [x] 2. Implement the OpenShell sandbox lifecycle and command execution
  with captured results and independent shells. Files:
  `src/lazaret/sandbox.py`, `tests/test_sandbox.py`.
  Done when: `start()`, `run()`, and `stop()` manage an empty, egress-denied
  sandbox; OpenShell integration tests on the Mac mini capture stdout, stderr,
  and exit code; tests prove that files persist while `cd` and variables do
  not; and the full test suite passes (AC3, AC5).
- [x] 3. Enforce the 120-second command timeout and kill surviving descendant
  processes. Files: `src/lazaret/guard.py`, `src/lazaret/sandbox.py`,
  `tests/test_sandbox.py`.
  Done when: an OpenShell integration test on the Mac mini proves that an
  over-limit command and its descendants are stopped, `timed_out=True` is
  returned, and the full test suite passes (AC4).
- [x] 4. Define the `shell` tool and dispatch model tool requests through the
  agent loop. Files: `src/lazaret/tools.py`, `src/lazaret/loop.py`,
  `tests/test_loop.py`.
  Done when: unit tests with a fake model and sandbox prove that valid shell
  requests execute in the sandbox, stdout, stderr, exit code, and timeout
  state return to the model, invalid arguments are rejected, and the full
  test suite passes (AC3, AC4, AC5).
- [x] 5. Stop each task when it reaches the configured 30-step limit. Files:
  `src/lazaret/config.py`, `src/lazaret/loop.py`, `tests/test_loop.py`.
  Done when: a unit test proves that the loop stops at 30 steps by default
  and honors `LAZARET_MAX_STEPS`, and the full test suite passes (AC6).
- [ ] 6. Shorten tool results longer than 20,000 characters before returning
  them to the model. Files: `src/lazaret/config.py`,
  `src/lazaret/loop.py`, `tests/test_loop.py`.
  Done when: unit tests prove the default truncation boundary and
  `LAZARET_MAX_RESULT_CHARS` override, and the full test suite passes (AC7).
- [ ] 7. Record every task step as JSON lines in a session log outside the
  shared folder without recording the OpenRouter key. Files:
  `src/lazaret/log.py`, `src/lazaret/loop.py`, `src/lazaret/cli.py`,
  `tests/test_loop.py`, `tests/test_secrets.py`.
  Done when: tests prove that user messages, model responses, tool requests,
  tool results, and limit events contain `timestamp`, `event`, and `data`;
  the default log lands under `~/.lazaret/logs`; no test or log contains the
  key; and the full test suite passes (AC2, AC8).
