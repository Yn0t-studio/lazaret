---
name: plan
description: Read a spec and draft the technical plan next to it. No code.
user-invocable: true
---

# Technical planning

1. Read the spec named in the request, or the most recently edited spec under
   specs/ if none is named.
2. If the spec's status is "draft", stop: ask the user to approve the spec
   first. Approval gates the work, not the tracking issue.
3. Draft specs/<feature>/plan.md following specs/_templates/plan.md.
4. Cover approach, files touched, data models, error handling, and test
   strategy. Technical only: no user stories, no implementation code.
5. If the spec contains unconfirmed **[assumption]** marks or empty acceptance
   criteria, flag them at the top of the plan instead of deciding silently.
