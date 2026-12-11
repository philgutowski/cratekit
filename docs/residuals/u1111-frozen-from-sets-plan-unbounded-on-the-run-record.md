---
title: The plan setbuild --from-sets freezes on its run record has no size bound and is kept after the gate passes
found: at the review of #1480, U1111, 2026-12-11.
issue: no
---

**The mechanism.** `from_sets.freeze` writes the whole report (every ranked
item, every set and its neighbours, every pick) into `RunState.frozen` beside
the gate's offer, and the record keeps it after the gate passes so a continue
after a broken apply reads the same plan. Nothing bounds it, unlike the kept
screen, which `gates.cut_shown` holds to `SCREEN_LIMIT` (U961).

**Measured cost.** On the fixture's sizes scaled to A263's run (269 items, an
assumed 100 sets, 279 picks) the frozen part is about 150 KB compact and the
record about 290 KB on disk; loading such a record took about 0.95 ms against
0.03 ms without it (five repeats of a hundred). Every scan of the run records
(status, run retire, the sibling warnings) pays that per from-sets run kept.
No slowdown a person would notice was measured.

**Closes when:** the frozen record keeps only what a continue reads (the
picks, the write sets and the report's rows), or `run retire` drops it from a
run whose gate passed and applied. Ledger only.
