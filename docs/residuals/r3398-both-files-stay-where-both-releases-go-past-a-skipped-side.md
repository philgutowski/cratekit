---
title: Where a paired playlist holds two releases of one recording and both are taken off Tidal with a sync that skipped rekordbox between, a file of each stays in rekordbox
found: by the review of R-3398, #2115, 2026-12-30.
issue: no
---

**The mechanism.** Read from the ends driven, and not traced to a line. The first release's file is left without its track at the next whole sync (`docs/restart/r3398.md`), and the second's is recorded as left too, though it is the one its own link names and would go with it.

**Measured cost.** Driven on fakes through `sync pair`: 1, 2, 3, 4, 6 with `t3` and `t6` two releases of one recording; `t3` off Tidal, 9, of that recording, added, and synced twice; `t3` off, a sync that skipped rekordbox, `t6` off, and a whole sync. Rekordbox ends 1, 2, 4, 6, 9 and Tidal `t1`, `t2`, `t4`, and it holds. Before R-3398 the sync took 6 out and put `t3` back. With Tidal skipped instead, both end as now. `t6` put on Tidal again gives 6 its track, and 6 taken out leaves 9.

**Closes when:** the file the second release's link names goes with it there. Ledger only: a side has to be skipped first, both releases stay off as the person asked, and one spare file stays in rekordbox.
