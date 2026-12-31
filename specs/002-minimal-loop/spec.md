# Spec: Minimal loop

- Number: 002
- Status: implemented
- Created: 2026-12-25
- Backfilled from: docs/design.md sections 3, 4, 5, 6 and build order step 2

## Problem

Before any file handling exists, the core agent loop must work end to end:
terminal chat, a model on OpenRouter, the `shell` tool running in the sandbox,
limits and a log. This is build step 2 of the design; until build step 3 is
finished, the agent is used only with test files.

## Users

The user driving the agent from the terminal on the Mac mini.

## User stories

### Story 1: Chat in the terminal
As a user, I want to type a task in the terminal and see the model's reply, so
that I can drive the agent without any other interface.

**Acceptance criteria**
- [x] Given the harness is started with its config and OpenRouter key on the
  Mac, when I type a message, then the model's reply is shown in the terminal.
  (AC1)
- [x] Given the OpenRouter key, when the harness runs, then the key stays on
  the Mac and never enters the sandbox. (AC2)

### Story 2: Run the shell tool in the sandbox
As a user, I want the model to run shell commands only inside the sandbox, so
that the Mac itself is never touched.

**Acceptance criteria**
- [x] Given the model requests the `shell` tool, when the harness runs it in
  the sandbox, then stdout, stderr and exit code return to the model. (AC3)
- [x] Given a command that exceeds 120 seconds, when the timeout is reached,
  then the command is stopped and the model is told it timed out. (AC4)
- [x] Given any command, when it runs, then it gets a fresh shell (files
  persist, but `cd` and variables do not). (AC5)

### Story 3: Enforce limits and keep a log
As a user, I want every task bounded and recorded, so that a runaway agent
cannot spin forever and I can inspect what happened.

**Acceptance criteria**
- [x] Given a task, when it reaches 30 steps, then the loop stops. (AC6)
- [x] Given a tool result longer than 20,000 characters, when it returns to the
  model, then it is shortened. (AC7)
- [x] Given any task step, when it happens, then it is recorded in a session
  log outside the shared folder. (AC8)

## Non-goals

- File tools (`read_file`, `write_file`, `edit_file`), copy in/out, staging and
  review: spec 003 and spec 004.
- Plans and `NOTES.md`: spec 004.
- Local models as the default (Ollama works through the same API later).
- Sub-agents, MCP servers, email, calendar, Telegram (not in v1).

## Open questions

- Q1: Which OpenRouter model? Proposed default: compare two or three on the
  first task (design section 9).
- Q2: Which websites are allowed? Proposed default: none at first.
