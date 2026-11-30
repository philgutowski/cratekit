---
title: A bare metal recovery stopped in its database half is refused by the gates as a copy made without the fork
found: at the review of #1105, U975, round one, 2026-11-30.
issue: no
---

**The mechanism.** A recovery records the replacement drive's identity only
when its session body completes (`records_target_volume` in
`core/restore_recovery.py`). One stopped in the database half leaves the lost
drive's volume record the mirror carried. A gated session on that drive then
refuses `library-copied-without-fork` and names the fork, from a drive that
is dead.

**Measured cost.** Driven by the round one review: the sentence is false and
its remedy cannot be followed. The recovery's own documented rerun completes
and records the new drive, which clears it.

**Closes when:** the recovery records the replacement drive's identity as
soon as the mirror half lands, or the gates name the recovery's rerun when a
recovery lock or record says one is in progress.
