---
title: In a paired playlist outside GIG READY, a file left in rekordbox without its track is still moved when another file of the recording is added later
found: by the review of R-3407, #2122, 2026-12-31.
issue: no
---

**The mechanism.** As R-3407: the match gives the track to the first of its files, and the order puts that one at the track's place. `pair_plan._stands_at` is asked only where the Tidal order is written (`pair_plan._keeps_order`). Elsewhere an order made in rekordbox never reaches Tidal, so the snapshot is taken with the sides apart and does not say which file stands at the track's place.

**Measured cost.** Driven on fakes through `sync pair`: 1, 2, 4 with 9 left of `t3`, 5 and then 8, of the same recording, added and synced. The next sync ends rekordbox at 1, 2, 4, 5, 8, 9, and it then holds. No file or track is lost. Cured there too, as R-3407 was first built, 8 moved first by hand held for one sync and was undone at the next, where now it is undone at once.

**Closes when:** the file at the track's place can be told there without the Tidal order. Ledger only: the order alone changes, once, and such a pair keeps no order made by hand anyway.
