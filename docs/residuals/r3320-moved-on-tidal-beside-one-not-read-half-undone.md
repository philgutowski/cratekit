---
title: A row put in for one that was itself put in, that one gone from the collection, beside a track that does not read and an order made on Tidal, ends half as each side had it
found: at the review of R-3320, #2071, 2026-12-29.
issue: no
---

**The mechanism.** With the gone row read as its track (`pairs.Pair.put_in`), rekordbox's order counts as changed beside a track that does not read, as it did already for one still in the collection, and once every track reads the two orders are joined track by track. R-3113 left the same end for a row moved beside such a track.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 9, 2, 3, 4, 9 put in for 1; 4 stops reading, 8 is put in for 9 as 2, 3, 8, 4 with 9 gone from the collection, and Tidal is put to 1, 2, 3, 4. A sync, two more with 3 not read, and one with every track read end rekordbox 2, 3, 4, 8 beside Tidal's 2, 3, 4, 1, an order nobody made. Before R-3320 both ended 8, 2, 3, 4, and with 9 left in the collection they ended as now. No track is lost.

**Closes when:** a move made beside a track that does not read is taken or left whole, as for a row moved so (`test_a_move_beside_a_track_that_does_not_read_is_half_undone_as_it_reads`). Ledger only, by METHOD's rule of 2026-12-27 on song order findings, since it needs a track Tidal lists with no title.
