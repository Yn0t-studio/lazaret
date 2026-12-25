# Spec: Safe file handling

- Number: 003
- Status: draft
- Created: 2026-12-25
- Backfilled from: docs/design.md sections 3, 5, 6 and build order step 3

## Problem

The agent must work on real files without ever risking the originals. The
shared folder is copied into the sandbox, the model works on the copy, and
nothing changes in the real folder until the user accepts the staged changes
(design sections 3 and 6). This is build step 3; v1 is done when this spec and
spec 002 together let the agent complete a real task and leave the originals
untouched after a rejection.

## Users

The user who owns the shared folder and reviews every change before it is
applied.

## User stories

### Story 1: Work on a copy
As a user, I want the agent to work on a copy of the shared folder inside the
sandbox, so that the originals are never exposed to the model or its tools.

**Acceptance criteria**
- [ ] Given a task starts, when the harness runs, then only the shared folder
  is copied into the sandbox as the working copy; the rest of the Mac is never
  exposed. (AC1)
- [ ] Given a task ends, when the harness finishes, then the changed files are
  copied out to a staging area and the sandbox is deleted. (AC2)
- [ ] Given a review finishes, when the next task starts, then the working copy
  is reset to match the shared folder. (AC3)

### Story 2: Review before applying
As a user, I want to see every added, changed and deleted file and accept or
reject the whole task, so that nothing is applied without my review.

**Acceptance criteria**
- [ ] Given staged files, when the task ends, then added, changed and deleted
  files are shown, with deletions listed separately. (AC4)
- [ ] Given I accept, when the review closes, then the changes are applied to
  the shared folder. (AC5)
- [ ] Given I reject, when the review closes, then the staged files are
  discarded and the originals are untouched. (AC6)
- [ ] Given returned files, when they are staged, then symbolic links and any
  path outside the shared folder are rejected. (AC7)
- [ ] Given an original that changed during the task, when its staged change is
  applied, then the harness reports a conflict instead of overwriting it. (AC8)

## Non-goals

- Accepting changes file by file: whole task only in v1 (design section 9).
- The file tools themselves (`read_file`, `write_file`, `edit_file`): spec 004.
  In this spec the agent edits files through the `shell` tool.
- Plans and `NOTES.md`: spec 004.

## Open questions

- Q1: Which task comes first? Proposed default: turn a folder of documents
  into one structured summary (design section 9).
- Q2: Can changes be accepted file by file? Proposed default: whole task only
  in v1.
