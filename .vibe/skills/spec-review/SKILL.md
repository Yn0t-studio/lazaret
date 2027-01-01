---
name: spec-review
description: Verify the implementation against the spec's acceptance criteria. Report only.
user-invocable: true
---

# Spec review

1. Read specs/<feature>/spec.md and the relevant code. Run the tests where
   useful.
2. For every user story and acceptance criterion, output a table: criterion,
   status (met / partial / missing), and evidence (file, test, or behavior).
3. Do not fix anything. For each gap, suggest the smallest change that would
   close it, and note whether it needs a code fix or a spec update.
4. Roadmap sync: if every acceptance criterion is met, close the tracking
   issue as completed (or tell the user to). Otherwise it stays open with
   the gaps listed. Skip if the repo has no roadmap project.
