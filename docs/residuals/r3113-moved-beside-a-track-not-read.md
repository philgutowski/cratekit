---
title: Where a track Tidal lists with no title or artist stands beside a row put in for another left in the collection, a move in rekordbox made while it does not read is half undone once it reads
found: at the join of R-3113 with the cards that landed beside it, #1931, 2026-12-28.
issue: no
---

**The mechanism.** Who changed the order is asked of the row as the track it is matched to now (R-3113), while whether a track that does not read is owed its place is asked by the links (`_unread_followed` in `pair_plan`, by `as_key`), where the row is no track. So rekordbox's order is sent, the track that does not read is said to be owed nothing, and the next sync puts it where Tidal has it. The snapshot does not say whose order it is either (`pairs.Pair.order_told`), so nothing holds it once the track reads.

**Measured cost.** Driven on fakes through `sync pair` with whole syncs alone, the pair in GIG READY and synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection.
- 1 served with no title and 9 moved to the front in rekordbox: both sides end 1, 9, 2, 3. With no row replaced they end 4, 1, 2, 3. Before R-3113 the move was undone whole, 1, 2, 3, 9.
- Tidal put to 4, 1, 2, 3 and synced, then 2 served with no title and 1 moved to the front in rekordbox: both end 1, 2, 9, 3, 9 behind a track nobody moved it past. With no row replaced they end 1, 4, 2, 3. Before R-3113 the move was undone and 9 kept its place, 9, 1, 2, 3.

No track is lost. Of 1,225 random scripts of the review, each run with the reading, without it and with no row replaced, none ended right without it and wrong with it. `test_a_move_beside_a_track_that_does_not_read_is_half_undone_as_it_reads` pins both.

**Closes when:** `_unread_followed` reads the rows there now by what they are matched to, and a snapshot left with a track not read says which tracks stand apart by whose order, driven through `sync pair`. Ledger only, by the board bar: it needs a track with no title or artist, and no track is lost.
