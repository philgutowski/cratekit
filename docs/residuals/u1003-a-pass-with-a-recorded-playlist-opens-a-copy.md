---
title: Once Liked or Disliked is recorded, a swipe apply with nothing to do opens a copy and refuses while rekordbox runs
found: at the review of #1168, U1003, 2026-12-01.
issue: no
---

**The mechanism.** `apply.waiting_work` says there is work whenever a Liked or
Disliked is recorded, since a setting changed back may owe it removals, so the
pass opens a read only copy of the database to plan. With nothing waiting on
`main` before this card it opened none.

**Measured cost.** Driven at review: after a marked pass, a second run is a no
op; with rekordbox running the same run exits `rekordbox-running` instead.
Nothing would have been written either way.

**Closes when:** the no op is decided from the store alone where it can be, or
the refusal reads as a no op when the plan would write nothing. Ledger only.
