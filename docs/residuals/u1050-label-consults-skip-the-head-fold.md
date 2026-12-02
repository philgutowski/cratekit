---
title: The label verbs ask the tombstone store without the head fold, so a track removed with its head before U1050 stays on its year playlist
found: at the review of #1320, U1050, 2026-12-02.
issue: no
---

**The mechanism.** U1050 folds the `KEY - BPM` head off a tombstone written
before it inside `acquire.match_cli.suppression_view`, the one view every
acquisition pass builds. `label.tombstoned.Tombstoned` and the label sweep's
suppression reader build their own consult from the store's identifiers and
do not fold, so a record written with its head before U1050 answers no label
question. Records written from U1050 on carry the headless title and are
answered there too.

**Measured cost.** Driven by the round one review on a store record
`04A - 122 - Iron Lake`: the acquisition view suppressed `Iron Lake`, and
`Tombstoned` and the sweep reader both answered not removed. Not a regression,
since `main` missed these too. The whole `label playlists` or `label sweep`
verb was not driven over such a record, and whether a label catalogue lists
one of the live library's old removals is unmeasured.

**Closes when:** the label consults ask through the same view as acquisition,
the one shared reader R-1530 asks for, or the old records are rewritten. Ledger
only.
