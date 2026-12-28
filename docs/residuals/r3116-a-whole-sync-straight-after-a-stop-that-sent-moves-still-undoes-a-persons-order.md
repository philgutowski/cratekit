---
title: A whole sync straight after a sync pair that stopped among its moves on Tidal still undoes a place a person gave there to a track Tidal lists with no title or artist, where a sync that skips a side now keeps it
found: at the merge of R-3116, #1936, with R-3118, #1938, 2026-12-27.
issue: no
---

**The mechanism.** The sync that passes a stop with nothing left to finish places rows by what is owed only where that stop sent no move (R-3118, #1938), and R-3116 says what is owed after one that did, for the next sync. Each card put the other's half out of scope, so where no side is skipped at the sync that passes the stop, `only_says` in `plan_pair` leaves the row where rekordbox had it. That sync moves the snapshot, and the next reads the sides standing apart as a place Tidal is still owed.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 1, 2, 4, 3, the sync stopped at its first move; Tidal put to 1, 3, 2, 4 and then to 1, 4, 3, 2, each read until it settled; rekordbox put to 2, 4, 3, 1 and a whole sync. Rekordbox ends 4, 3, 2, 1, and Tidal too once 1 reads. After a stop Tidal's order led, one of two such tracks moved there can go where Tidal has it and the other stay (`test_the_whole_sync_that_passes_such_a_stop_places_none_by_it`), half of the order made. No track is lost.

**Closes when:** that sync places each such row by the same answer, which already holds off where the stopped moves may be why a track stands there. With `only_says` taken out in a copy, 9 of 198 random scripts end otherwise, each as with every track read, and none worse. Two tests change their end: that one, and `test_a_stop_that_sent_moves_places_no_row_at_the_whole_sync_straight_after`. Ledger only: a `sync pair` finding about song order that needs a stopped sync first earns no issue (METHOD).
