# Lazaret

A small AI coworker that runs on a Mac mini and works on files in one shared
folder. The harness stays on the Mac; the model acts only inside a sandbox.
See [docs/design.md](docs/design.md) for the design and
[specs/](specs) for the features being built.

Current state: **spec 002 (minimal loop) is implemented** — terminal chat
with a model on OpenRouter, the `shell` tool running inside an OpenShell
sandbox, limits (30 steps, 120 s per command, 20 000 characters per result)
and a session log under `~/.lazaret/logs`. File handling arrives with spec
003; until then, use the agent only with test files.

## Requirements

- The Mac mini (macOS): the OpenRouter key comes from macOS Keychain, so the
  harness does not run on other operating systems yet.
- Python 3.11 or later.
- An [OpenRouter](https://openrouter.ai) key.
- [OpenShell 0.1.12](checks/README.md) with Docker Desktop running: the
  harness creates one sandbox per session and deletes it on exit.

## Setup on the Mac mini

1. Install Lazaret into a virtual environment, from the repository root:

   ```shell
   python3 -m venv .venv
   . .venv/bin/activate
   pip install -e .
   ```

2. Store the OpenRouter key in macOS Keychain, once:

   ```shell
   security add-generic-password -s com.lazaret.openrouter -a default -w
   ```

   The command prompts for the key without echoing it, so the key does not
   end up in your shell history. It is never stored in a config file or an
   environment variable.

3. Start the harness:

   ```shell
   lazaret
   ```

   The first time, macOS may ask you to approve access to the Keychain item.
   Click **Allow** (or **Always Allow** to avoid the prompt in the future).
   If you deny access, Lazaret stops with a clear error rather than falling
   back to a less safe storage.

   Startup creates an empty, egress-denied sandbox for the session and prints
   the session log path. The model can then run shell commands in the
   sandbox; the sandbox is deleted when you exit.

4. Type a message and press Enter: the model's reply appears in the terminal.
   Type `/quit` (or press Ctrl-D) to exit.

   ```text
   you> Summarize what this project does in one sentence.
   lazaret> Lazaret is a small AI coworker that ...
   you> /quit
   ```

`python -m lazaret` works too, without installing the `lazaret` script.

## Configuration

Non-secret settings come from environment variables; there is no config file.
The OpenRouter key is the exception: it comes from the Keychain only (above).

| Variable | Default | Meaning |
|---|---|---|
| `LAZARET_MODEL` | `openai/gpt-4o-mini` | OpenRouter model identifier |
| `LAZARET_MAX_STEPS` | `30` | Step limit per task |
| `LAZARET_COMMAND_TIMEOUT` | `120` | Seconds per shell command |
| `LAZARET_MAX_RESULT_CHARS` | `20000` | Tool result truncation threshold |

For example: `LAZARET_MODEL=anthropic/claude-sonnet-4 lazaret`.

## Tests

```shell
pip install -e ".[dev]"
pytest
```

The unit tests mock the Keychain and the model: they need no network, no
Keychain access and no OpenRouter key. The OpenShell integration tests are
marked `slow` and skip when `openshell` is not on PATH; run them on the Mac
mini with `pytest -m slow` (the first run downloads images and takes
minutes).
