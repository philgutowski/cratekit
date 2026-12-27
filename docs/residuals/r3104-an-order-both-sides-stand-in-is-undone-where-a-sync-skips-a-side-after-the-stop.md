---
title: Where a sync pair skips a side after one that stopped, an order a person made on Tidal and then in rekordbox too is still undone on both once a track Tidal did not name reads
found: at review round one of R-3104, #1919, 2026-12-26.
issue: yes
---

**The mechanism.** R-3073 and R-3104 ask whether rekordbox stands as Tidal does, and whether it still holds the track and those it passed, where the stop is the last sync. Where one that finishes with a side skipped comes after it, still finishing its order, `plan_pair` takes what that sync kept and asks neither, with or without a skipped sync before the stop. So the stopped order is written over both sides.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3104. Synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal, and rekordbox skipped; rekordbox put to 2, 1, 3, 4 and Tidal skipped; rekordbox put to 1, 3, 2, 4 and that sync stopped before a move, rekordbox skipped; rekordbox put to 1, 2, 4, 3, as Tidal stands, and Tidal skipped again; 4 read again: the next sync left both sides 1, 3, 2, 4. The same with no sync that skipped Tidal before the stop, with that last skip before rekordbox is put so, and with the stop pending or continued. With 4 taken out of rekordbox and the rest put to 3, 2, 1, both end 1, 3, 2. No track is lost.

**Closes when:** both questions are asked there too, driven through `sync pair`. An issue: the order a person made is undone on both sides and the pair said synced.
