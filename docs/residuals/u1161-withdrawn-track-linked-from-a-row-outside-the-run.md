---
title: A withdrawn track linked from two library rows, one of them outside the run, is offered once more to the row the run did not read
found: at the review of #1636, U1161, 2026-12-19, round one.
issue: no
---

**The mechanism.** `ledger.record_mirror_withdrawn` (`src/cratekit/modules/outbound/ledger_settle.py`) drops a withdrawn track from the refused record of every mirrored playlist, but drops the link of only the rows this run read. A second row linked to the same track in a folder the run refused (or did not mirror this run) keeps its link, and its next run plans the track's add, since it is no longer recorded refused.

**Measured cost.** Read, not driven. The add is refused by the provider and recorded refused again, so the following run reads it withdrawn and matches that row again: one refused add and one wasted run, nothing written that should not be. Two rows of one provider track in two folders, with one folder refused, is unmeasured on the live library.

**Closes when:** a withdrawn track's link is dropped from every row the ledger links to it. Ledger only.
