# Spec: Coworking

- Number: 004
- Status: draft
- Created: 2026-12-25
- Backfilled from: docs/design.md sections 3, 5 and build order step 4

## Problem

Daily use needs more than a shell: proper file tools, plan approval for larger
tasks, and continuity between sessions. This is build step 4 of the design and
turns the agent from a demo into a coworker.

## Users

The user working with the agent on real tasks in the shared folder, across
multiple sessions.

## User stories

### Story 1: Use file tools
As a user, I want the agent to read, write and edit files with dedicated tools
instead of shell commands, so that its actions are structured and checkable.

**Acceptance criteria**
- [ ] Given the model requests `read_file`, when the harness runs it, then it
  returns all or part of a file from the working copy. (AC1)
- [ ] Given the model requests `write_file`, when the harness runs it, then it
  creates or replaces a file in the working copy. (AC2)
- [ ] Given the model requests `edit_file`, when the harness runs it, then it
  replaces one exact passage in a file. (AC3)
- [ ] Given any file tool request, when the harness runs it, then it checks the
  arguments and runs inside the sandbox. (AC4)

### Story 2: Approve a plan for larger tasks
As a user, I want the agent to propose a short plan for larger tasks and wait
for my approval, so that I can correct it before work begins.

**Acceptance criteria**
- [ ] Given a larger task, when the model answers, then it first returns a
  short plan. (AC5)
- [ ] Given a plan, when I approve or correct it, then the loop only continues
  after my answer. (AC6)

### Story 3: Keep continuity between sessions
As a user, I want the agent to maintain a `NOTES.md` file with decisions,
progress and next steps, so that the next session starts where the last one
ended.

**Acceptance criteria**
- [ ] Given a session, when the agent works, then it records decisions,
  progress and next steps in `NOTES.md` in the shared folder. (AC7)
- [ ] Given `NOTES.md` changes, when the task is reviewed, then it goes through
  the same review as any other file. (AC8)

## Non-goals

- Long-term memory beyond the `NOTES.md` file.
- Sub-agents and MCP servers.
- Email, calendar and Telegram (not in v1).

## Open questions

- Q1: None carried over from the design; raise new ones here before /plan.
