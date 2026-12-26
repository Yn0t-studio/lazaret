---
name: plan
description: Read a spec and draft the technical plan next to it. No code.
user-invocable: true
---

# Technical planning

1. Read the spec named in the request, or the most recently edited spec under
   specs/ if none is named.
2. Draft specs/<feature>/plan.md following specs/_templates/plan.md.
3. Cover approach, files touched, data models, error handling, and test
   strategy. Technical only: no user stories, no implementation code.
4. If the spec contains unconfirmed **[assumption]** marks or empty acceptance
   criteria, flag them at the top of the plan instead of deciding silently.
