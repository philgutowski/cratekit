---
title: A row put in for another before its track was taken off Tidal brings the track back where a sync that skipped rekordbox came after that, and one that skipped a side before it
found: at the build of R-3354, #2089, 2026-12-30.
issue: no
---

**The mechanism.** What says that a row stood beside its track, and so that the track went after it, is the order the last sync that skipped a side kept (`pair_plan._another_put_in`). A second such sync, run once the track is off Tidal, keeps its own order in place of that one, and it does not have the track. The pair's record names the row by then whichever came first, so it does not tell them apart (`Pair.matched`).

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put in for 3; a sync that skipped either side; `t3` taken off Tidal; a sync that skipped rekordbox. The next whole sync puts `t3` on Tidal again, where before R-3354 it took 9 out. Row 3 itself put in again ends so already. Taken off once more after that, it stays off.

**Closes when:** a sync keeps which rows it saw beside their tracks. Ledger only, by Phillip's rule of 2026-12-27, since two skipped syncs have to come before it.
