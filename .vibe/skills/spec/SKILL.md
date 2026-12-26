---
name: spec
description: Draft a feature spec in specs/ from a one-line idea, after a short interview.
user-invocable: true
---

# Spec drafting

1. The request text after /spec is the feature idea. If who it is for, what
   "done" looks like, or what is out of scope is unclear, ask at most 3
   focused questions, in one batch.
2. Follow specs/_templates/spec.md. Create specs/NNN-kebab-case-name/spec.md
   using the next free number.
3. Draft the spec. Prefer asking over inventing; mark any assumption with
   **[assumption]** so the user can confirm it.
4. Do not write implementation code or a plan in this step.
5. End by listing the sections the user should review before moving to /plan.
