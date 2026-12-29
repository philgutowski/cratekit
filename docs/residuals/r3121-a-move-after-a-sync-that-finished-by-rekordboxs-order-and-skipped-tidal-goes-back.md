---
title: After a sync pair that wrote rekordbox by its own order and stopped, and a sync that finished it there and skipped Tidal, a track Tidal lists with no title or artist that is then moved on Tidal keeps its old row, and Tidal's place for it is undone once it reads
found: at the build of R-3121, #1942, 2026-12-26.
issue: no
---

**The mechanism.** After a sync that skipped Tidal and finished the stop by rekordbox's order, that order is the one owed, never the stop's, so a move of the track after it is not followed (`plan_pair`, the clause before `pair_plan._finish_moved`): followed on the stop's own order it undid the later one.

**Measured cost.** Driven on fakes through `sync pair`, both sides ending as on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, 6 added on Tidal, rekordbox put to 2, 1, 4, 3 with 5 added last, and the sync stopped at its add, rekordbox written as 2, 1, 4, 6, 3, 5. A sync skipped Tidal, and Tidal was then put to 2, 3, 4, 6, 1, 5. The next left rekordbox at 2, 1, 4, 6, 3, 5 and Tidal at 2, 4, 6, 1, 3, 5, and with 1 read again Tidal was put back to rekordbox's. No track is lost.

With nothing skipped the track is followed, and so it is where the sync that follows it skips rekordbox (R-3117).

**Closes when:** a sync after a finish by rekordbox's order that skipped Tidal follows a move made since that sync onto that order, driven through `sync pair`. No issue: a song order after a stopped sync, which the board bar keeps in the ledger.
