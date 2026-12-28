# AGENTS.md

Guidance for AI coding agents working in this repository.

## Repository command discovery

- For `/command ...`, check `.vibe/skills/<command>/SKILL.md` in this
  repository before declaring the command unavailable.

## Feature branch discovery

- For feature work, check the feature's PR branch first for specs, plans,
  tasks, and repository commands; `main` may not contain the latest work.

## Spec-driven development workflow

- Specs in `specs/NNN-name/spec.md` are the single source of truth. Plans and
  tasks live next to them.
- If asked to implement a feature that has no spec, say so and offer to draft
  one with /spec instead of coding right away.
- If a request conflicts with an existing spec, point out the conflict and
  propose a spec update before writing code.
- Never edit a spec silently: propose the change and let the user accept it.
- When implementing, follow specs/<feature>/tasks.md in order, checking off
  tasks as they are completed.

## Branch and pull request workflow

- Never commit or push to `main`. This includes specs, docs and one-line fixes.
- Before the first change, update `main` and create a branch from it:
  `feat/NNN-name` for a spec, otherwise `fix/name` or `docs/name`.
- One feature, one branch, one pull request. The spec, plan, tasks and code of
  a feature go in the same pull request.
- Open the pull request as a draft once the spec is agreed. Push after each
  completed task.
- Mark it ready only when every task is checked off, the tests pass, and
  /spec-review reports every acceptance criterion as met. Put the
  /spec-review table and the test output in the description.
- If a criterion needs a check only the user can do, list the exact steps in
  the description and leave the criterion unchecked until the user confirms.
- Never merge, and never enable auto-merge. Give the user the link and stop.
- After the user merges, update `main` and delete the local branch.
