---
title: Where a sync pair stops as it adds a row put in rekordbox just before a track Tidal lists with no title or artist, the next sync places the row by the stopped order alone, whatever a move on Tidal of another such track says, and not at all where the row itself then has no title
found: at the reviews of R-3131, #1954, 2026-12-27 and 2026-12-29.
issue: no
---

**The mechanism.** `pair_plan._added_unsent` reads the row's place from the stopped order, for a row that reads and stands last on Tidal still. It does not ask whether a move on Tidal since leads for the row too, and a row that no longer reads is followed where Tidal lists it, which is last, as the add left it.

**Measured cost.** Driven on fakes through `sync pair`. Another moved: a pair synced as 4, 3, 2, 1 with 1 and 2 served with no title; rekordbox put to 4, 3, 6, 2, 5, 1, a sync that stops at its first add, 1 put to the head on Tidal, a sync: both sides end 1, 4, 3, 6, 2, 5, where they end 1, 4, 3, 2, 6, 5 with every track read and without R-3131. 6 stands where rekordbox had it. 4 of 90 histories written to reach it end so. The row not read: a pair synced so with 1 served with no title; 6 added in rekordbox before 1, a sync that stops at the add, 6 served with no title at the next and read after: both end 4, 3, 2, 1, 6, with R-3131 and without it, where they end 4, 3, 2, 6, 1 with every track read. No track is lost.

**Closes when:** both scripts end as with every track read, a row nobody moved anything beside still put before the track, driven through `sync pair`. Ledger only, by the board bar: it needs a stopped sync and a track with no title before it, and no track, row or file is lost.
