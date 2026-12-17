---
title: A set landed in part stops at its earlier missing list when a later run asks for a track it did not
found: at the review of the U1135 branch, #1560, 2026-12-17.
issue: no
---

**The mechanism.** `intake land-set` lists each set's missing tracks under the
fixed name `intake-JOB` in the lists folder. A set landed once whose missing
list later asks for a track it did not (a review question answered since, R-503)
writes a list that differs from that earlier copy, and the emitter refuses to
replace it. The set stops at its missing step with that refusal, which names
the tracks gone and new and says to move the file aside; the next set goes on.

**Measured cost.** Driven in `tests/test_intake_land_set.py`: the second part
is not downloaded until a person moves the earlier list aside and runs the
command again. Nothing is reported as landed that is not (the round one
finding this replaced).

**Closes when:** the second part of a set gets a list of its own (named for the
landings recorded so far) and downloads with no hand step. Ledger only: the
refusal names its remedy, and nothing is lost or misreported.
