---
title: Where a whole sync comes straight after a sync pair that stopped before its first move, and Tidal's order was changed since, a track Tidal lists with no title or artist still keeps rekordbox's place, and once it reads both sides are put in rekordbox's order
found: at the build of R-3079, #1896, 2026-12-25.
issue: yes
---

**The mechanism.** R-3079 has a sync that skips a side past a stopped one say whose place each unread track stands in, and the sync after places the row by it. The sync that itself passes the stop places none (`plan_pair` empties `followed` where no order was kept since the stop). Where that sync is whole, its snapshot moves with the row where rekordbox had it, so the sides stand apart there and nothing says why.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 1, 2, 4, 3, the sync stopped before its first move with rekordbox skipped; then rekordbox put to 2, 4, 3, 1, Tidal to 1, 4, 3, 2, and a whole sync. It left rekordbox at 4, 3, 1, 2 and Tidal at 1, 4, 3, 2, and with 1 read again the next put Tidal to 4, 3, 1, 2. No track is lost.

The review drove the same with the clause that empties it taken out: both sides ended 1, 4, 3, 2, a place still owed to rekordbox stood, and 432 random scripts showed no loss.

**Closes when:** the sync that passes a stop which sent no move places such a row by what that stop kept as owed, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.
