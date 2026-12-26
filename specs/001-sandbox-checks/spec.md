# Spec: Sandbox checks

- Number: 001
- Status: agreed
- Created: 2026-12-25
- Backfilled from: docs/design.md section 7 and checks/README.md

## Problem

Every architecture decision in the design rests on OpenShell actually working
as the sandbox on the target machine (Mac mini, Apple Silicon, 16 GB). Before
any harness code is written, six questions must be answered with evidence, not
assumptions (design section 7).

## Users

The developer setting up Lazaret on a new machine, and again before changing
the OpenShell version.

## User stories

### Story 1: Verify the sandbox before building
As the developer, I want a script that answers the six sandbox questions
without an AI model, so that I can choose OpenShell or plain Docker with
evidence.

**Acceptance criteria**
- [ ] Given OpenShell 0.1.12 installed and Docker Desktop running, when I run
  `python3 checks/check_sandbox.py` from the repo root, then each check prints
  PASS or FAIL with details; "inconclusive" counts as a failure. (AC1)
- [ ] Given a command run in the sandbox, when it finishes, then its output,
  errors and exit code are returned. If this fails: try the OpenShell Python
  SDK. (AC2)
- [ ] Given a command that hangs, when the timeout is reached, then it can be
  stopped. If this fails: restart the sandbox after a timeout. (AC3)
- [ ] Given files copied in and out of the sandbox, when the round trip
  finishes, then the files survive intact. If this fails: transfer a single
  archive. (AC4)
- [ ] Given files listed in `.gitignore`, when the folder is copied in, then
  they are copied too, or the user is told what was skipped. (AC5)
- [ ] Given a website not on the allowed list, when the sandbox tries to reach
  it, then it is blocked. If this fails: do not use OpenShell. (AC6)
- [ ] Given the usual apps open on a 16 GB machine, when the memory check runs,
  then enough memory is left. If this fails: lower the limits or use plain
  Docker. (AC7)

## Non-goals

- Testing Lazaret's own code (the script is not part of Lazaret itself).
- Involving an AI model.
- Touching the user's own files: the script works in a temporary folder and
  deletes its temporary sandbox at the end.

## Open questions

- Q1: Have all six checks been run on the Mac mini, and did they pass? The
  script is implemented (`checks/check_sandbox.py`, PR #1); this spec stays
  "agreed" until the six answers are recorded. **[assumption]**
- Q2: OpenShell 0.1.13+ no longer ships the Docker driver on Mac; issue #2
  tracks this. Does a later OpenShell version restore it?
