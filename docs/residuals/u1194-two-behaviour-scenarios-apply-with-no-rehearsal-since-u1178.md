---
title: Two behaviour scenarios apply adopt move and sync removed with no rehearsal since U1178, so a whole behaviour capture never completes
found: at the build of #1696, U1194, 2026-12-22, driven.
issue: no
---

**The mechanism.** The scenarios `move_job_queued_driven_and_reported` in
`tests/behaviour/adopt.py` and `collection_removal` in `tests/behaviour/sync.py`
answer their gate and apply without `--rehearse`, which U1178 made both verbs
refuse. `scripts/behaviour_compare.py capture` needs every scenario to record,
so a capture with no `--only` exits 1, and the suite's two captures test fails
on the base for it.

**Measured cost.** These 2 of the 224 scenarios fail, run alone with `--only`
on this branch, and neither verb is this unit's. A card that restructures code
cannot take the whole comparison METHOD asks for until they rehearse first;
`--only` leaves them out. No shipped verb is affected.

**Closes when:** each scenario drives `--rehearse` before its apply and a
capture with no `--only` completes. Ledger only.
