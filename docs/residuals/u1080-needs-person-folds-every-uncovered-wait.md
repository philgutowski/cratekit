---
title: A phone's status reads a run refused by the Trash, the rehearsal or the plan as waiting on a person, since `reason` folds every wait it has no code for into `needs_person`
found: at the review of #1398, U1080, 2026-12-08.
issue: no
---

**The mechanism.** `swipe/status.py`'s `reason` has codes only for rekordbox open and a stale backup; a last unattended run that waited on a Trash the service cannot write, a rehearsal that failed or differed, or a plan that refused reads as `needs_person`, the same code as a setting turned off or a genre waiting. U1080's live `blockers` reads only the gate's rekordbox, backup age and volume checks, so it cannot tell these apart either. Sift says `N answers waiting on the Mac`, or `N answers waiting for your OK` beside the Approve, and the Approve then gets 409 `approval-waits` naming the real cause; History carries the run's own words beside each answer.

**Measured cost.** Driven at the U1080 review with the U1036 `trash sealed` plant and the rehearsal and plan refusals through real unattended runs: the status reads `needs_person` and an empty list, and the phone offers an Approve that refuses. This was the base behaviour before U1080; U1080 no longer claims nothing is in the way there. No data is at risk: every such run writes nothing.

**Closes when:** the status carries the last run's uncovered wait as its own code (or the run's message), and Sift and the menu say it. Ledger only: a wording and a tap that refuses with its reason.
