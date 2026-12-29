---
title: Where a sync pair stops as it adds a row put in rekordbox just before a track Tidal lists with no title or artist, and a person then moves another such track on Tidal, the row goes before the first though Tidal's order leads the rest
found: at the review of the merge of R-3131, #1954, 2026-12-29.
issue: no
---

**The mechanism.** The next sync reads the row's place from the stopped order (`pair_plan._added_unsent`) and puts it before the track it was put before. With every track read, the move makes Tidal's order lead for the row too, which the add left last.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1 with 1 and 2 served with no title; rekordbox put to 4, 3, 6, 2, 5, 1, a sync that stops at its first add, 1 put to the head on Tidal, a sync: both sides end 1, 4, 3, 6, 2, 5, where they end 1, 4, 3, 2, 6, 5 with every track read and without R-3131. 6 stands where rekordbox had it. 4 of 90 histories written to reach it end so. No track is lost.

**Closes when:** the row takes Tidal's place where a move there since the stop leads, driven through `sync pair`, one nobody moved anything beside still put before the track. Ledger only, by the board bar: it needs a stopped sync and a track with no title before it, and no track, row or file is lost.
