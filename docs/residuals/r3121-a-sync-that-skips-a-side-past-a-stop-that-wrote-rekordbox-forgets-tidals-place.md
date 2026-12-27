---
title: After a sync pair that wrote rekordbox by its own order and stopped, and a sync that skipped a side, a track Tidal lists with no title or artist that was moved on Tidal keeps its old row, and Tidal's place for it is undone once it reads
found: at the build of R-3121, #1942, 2026-12-26.
issue: no
---

**The mechanism.** Two ways to one loss. A sync that follows such a move at a finish and skips rekordbox writes the finished order to Tidal, which then reads as reordered since the stop, and what it kept does not say whose place the row stands in (`pair_write._owed` answers None while a stopped order is being finished, as R-3117 has it). And after a sync that skipped Tidal and finished the stop by rekordbox's order, that order is the one owed, never the stop's, so a move of the track after it is not followed (`plan_pair`, the clause before `pair_plan._finish_moved`): followed on the stop's own order it undid the later one.

**Measured cost.** Driven on fakes through `sync pair`, both sides ending as on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, 6 added on Tidal, rekordbox put to 2, 1, 4, 3 with 5 added last, and the sync stopped at its add, rekordbox written as 2, 1, 4, 6, 3, 5. Tidal put to 2, 3, 4, 1, 6, 5 and a sync skipped rekordbox. The next left rekordbox at 2, 1, 4, 6, 3, 5 and Tidal at 2, 4, 6, 3, 1, 5, and with 1 read again Tidal was put back to rekordbox's. The same where a sync skipped Tidal straight after the stop and Tidal was then put to 2, 3, 4, 6, 1, 5. No track is lost.

With nothing skipped the track is followed.

**Closes when:** a sync that finishes a stopped order and skips a side says which rows followed Tidal, and one after a finish by rekordbox's order follows a move made since that sync onto that order, driven through `sync pair`. No issue: a song order after a stopped sync, which the board bar keeps in the ledger.
