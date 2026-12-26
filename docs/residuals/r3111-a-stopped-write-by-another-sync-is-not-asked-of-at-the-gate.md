---
title: A sync pair plan led by rekordbox's order stops as moved for a track Tidal lists with no title or artist though the next plan is led by rekordbox too, where another sync of the pair stopped before its first move while the gate waited
found: at the review of R-3111, #1929, 2026-12-26.
issue: no
---

**The mechanism.** The check asks the merge who would lead a plan made now, of the pair as recorded (`pair_plan.unread_move_leads`). A write another sync left stopped is kept beside that record and the merge there is not told of it, while a plan finishes it and then counts no move (R-3054).

**Measured cost.** One history in 66 judged of the reviewer's 130 random ones, on fakes through `sync pair`: the run's own rekordbox half written, another sync stopped before its first move, then the release that places a row moved on Tidal, where the row's other release reads. The run stops with nothing more written and names a new run, whose plan finishes the stop led by rekordbox. The cost is one more run, and no order or track is lost. The same stop with a row of one release goes ahead.

**Closes when:** the check asks of the stopped write as a plan does, driven through `sync pair`. Ledger only: the stop is on the safe side and takes two syncs at once. R-3105 names the same function for another case, a plan led by Tidal's order, which this does not touch.
