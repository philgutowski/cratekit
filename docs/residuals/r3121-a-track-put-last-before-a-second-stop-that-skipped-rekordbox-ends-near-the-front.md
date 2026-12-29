---
title: Where a track Tidal lists with no title or artist was put last on Tidal after a sync pair that wrote rekordbox by its own order and stopped, and a second stop then skipped rekordbox, both sides put it near the front
found: at the merge review of R-3121, #1942, 2026-12-28.
issue: no
---

**The mechanism.** The second stop's own order has the track right, but the finish judges what moved from where the first stop began, so it takes the track for one moved since and leaves it out of that order, and the second stop's order for rekordbox's rows leaves out a track followed for a move too (`plan_pair`, `row_order`). `pair_plan._finish_followed` then puts it behind the track Tidal's half written list has it behind.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 3, 4, 1, 2 with 5 added first, and the sync stopped at its add, rekordbox written as 5, 3, 4, 1, 2. 1 put last on Tidal, 7 added behind 3 in rekordbox, and a sync that skipped rekordbox stopped at its add. Both sides end 5, 1, 3, 7, 4, 2, where 5, 3, 7, 4, 2, 1 is right. Before R-3121 Tidal ended so until 1 read, rekordbox kept 5, 3, 7, 4, 1, 2, and Tidal was then put to it. No track is lost.

With no second stop, or one that wrote rekordbox, both sides end 5, 3, 7, 4, 2, 1.

**Closes when:** a track not moved since a second stop began is placed by the order that stop owed, driven through `sync pair`. No issue: a song order after two stopped syncs, which the board bar keeps in the ledger.
