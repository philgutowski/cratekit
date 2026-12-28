---
title: A sync pair plan led by rekordbox's order stops as moved for a track Tidal lists with no title or artist though the next plan is led by rekordbox too, where another sync of the pair stopped before its first move while the gate waited
found: at the review of R-3111, #1929, 2026-12-26.
issue: no
---

**The mechanism.** The check asks the merge who would lead a plan made now, of the pair as recorded (`pair_plan.unread_move_leads`). A write another sync left stopped is kept beside that record and the merge there is not told of it, while a plan finishes it and then counts no move (R-3054).

**Measured cost.** Driven on fakes through `sync pair` by the reviewer: 1 served with no title, rekordbox put to 1, 4, 2, 3 and the plan shown; another sync stopped before its first move; Tidal put to 2, 1, 3, 4, then both gates approved. The write stops with nothing written and names a new run, whose plan finishes the stop: both sides end 1, 4, 2, 3, as on `main`, where the write goes ahead at once. Of the random histories where such a stop came at the gate and a verdict could be compared, 14 of 24 did so, and four scripted ones of four. The cost is one more run, and no order or track is lost.

**Closes when:** the check asks of the stopped write as a plan does, driven through `sync pair`. Ledger only: the stop is on the safe side and takes two syncs at once. R-3105 names the same function for another case, a plan led by Tidal's order, which this does not touch.
