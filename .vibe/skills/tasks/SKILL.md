---
name: tasks
description: Turn a plan into an ordered, incremental task checklist.
user-invocable: true
---

# Task breakdown

1. Read specs/<feature>/plan.md (or the most recently edited plan if none is
   named) and create or replace specs/<feature>/tasks.md from
   specs/_templates/tasks.md.
2. Each task: one sentence of outcome, files touched, and a "Done when" tied
   to one or more acceptance criteria (AC) of the spec.
3. Keep tasks small enough to be one commit each, and order them so criteria
   land incrementally, a thin walking skeleton first.
4. Every task ends with the test suite green. Do not start implementing.
5. End by reminding: when implementation starts, the tracking issue's
   roadmap Status moves to "Now". Skip if the repo has no roadmap project.
