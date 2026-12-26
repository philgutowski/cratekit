---
title: Where Tidal's order leads and a sync that skipped rekordbox added a row on Tidal and moved it up its list, the row a person put in rekordbox just before a track Tidal lists with no title or artist goes behind it on both sides
found: at the build of R-3081, #1900, 2026-12-25.
issue: yes
---

**The mechanism.** An order written on Tidal keeps a track with no title behind the one it follows there (R-1264), so a row put between the two lands behind it. R-3081 puts back before it only a row that still stands last on Tidal, as an add leaves it. One the same sync then moved up stands where our own order put it, not last, and is left.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 1, 3, 2 with 1 served with no title; 6 added in rekordbox between 4 and 1, and a sync with rekordbox skipped leaves Tidal at 4, 1, 6, 3, 2; the whole sync after puts rekordbox there, and both stay so once 1 reads. With every track read they end 4, 6, 1, 3, 2. No track is lost.

**Closes when:** a row a skipped sync added and moved stays before such a track while it stands where that write left it, a person's move of either still followed, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.
