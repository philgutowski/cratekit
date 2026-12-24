---
title: A track taken off Tidal and added back there since the last sync pair reads as a Tidal reorder, and leads over an order made in rekordbox
found: at review round one of R-3044, #1856, 2026-12-24.
issue: no
---

**The mechanism.** Tidal puts an added track last, so one taken off and added back has changed place among the others. The order rule reads places alone, so Tidal counts as reordered, and where rekordbox was reordered as well Tidal leads. After a whole sync, or one with a side skipped, that is as it was; R-3044 judges a stop alone by the same rule, where the snapshot, which that track was not in, judged before. Beside a stopped write still standing the track is left out where an order was kept later than that write's own (`plan_pair`), told by the date Tidal gives it and by standing last. After one stop that wrote rekordbox and owed Tidal an order it is not: that stop's own record is read, Tidal off the order owed reads as moved, and the owed order is dropped, the same before R-3044.

**Measured cost.** Driven on fakes through `sync pair`. 4 added second on Tidal, the sync stopped at its add of 5, then 4 taken off Tidal and added back last, and rekordbox put to 3, 2, 1, 4, 5: the next sync left both sides 1, 2, 3, 5, 4, and before R-3044 3, 2, 1, 4, 5. With one stop that owed an order, the same on `main`: 1, 2, 3 synced, rekordbox put to 1, 4, 3, 2, the add of 4 landed and stopped there, 2 taken off Tidal and added back: the next sync left both sides 1, 3, 4, 2. It needs the same track off and on again and a rekordbox reorder between two syncs. No track is lost, and rekordbox put in the order again leads.

**Closes when:** a track added back on Tidal since the last sync, told by the date Tidal gives it and by standing last, is left out of what says Tidal was reordered, driven through `sync pair` after a whole sync, one that skipped a side and one that stopped. Ledger only: the rule is the one the guide states, a person who put a track elsewhere on Tidal moved it.
