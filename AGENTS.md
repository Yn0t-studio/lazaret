# AGENTS.md

Guidance for AI coding agents working in this repository.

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
