---
title: Where rekordbox had given a track Tidal lists with no title or artist a place, a stopped sync pair then took Tidal's for it, and the sync after a reorder on Tidal skips rekordbox, the track goes back to rekordbox's place, and once it reads both sides are put there
found: at the review of R-3082, #1901, 2026-12-25.
issue: yes
---

**The mechanism.** Two records say whose place such a row stands in, and here they differ. The stop's own order for rekordbox's rows (`row_order`) holds it, since only such tracks had moved on Tidal by then. The order kept beside it still names the row as owed rekordbox's place, since what a plan follows changes none of that until a write puts the row there (R-3053). `pair_plan._since_followed` reads the first, and a sync that skips rekordbox says the second again (`_says_owed`), which the next sync judges by.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3082: a pair synced as 1, 2, 3, 4 with 3 served with no title, rekordbox put to 1, 2, 4, 3 and synced; 5 put first in rekordbox, Tidal put to 3, 1, 2, 4, rekordbox skipped and the sync stopped at its add; Tidal put to 3, 4, 1, 2, 5, and a sync that skipped rekordbox. Both sides ended 4, 3, 1, 2, 5. With nothing skipped they end 3, 4, 1, 2, 5. Two skipped syncs and no stop lose it the same way. No track is lost.

R-3118 names the same function and is another loss, after a stop that rekordbox's order led, with no side skipped.

**Closes when:** a sync that skips a side says a row is owed rekordbox's place only where the stop before it did not follow Tidal for it, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.
