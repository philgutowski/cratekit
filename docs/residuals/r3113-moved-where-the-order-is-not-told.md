---
title: A row put in for another of its recording left in the collection, moved in rekordbox after a sync that wrote rekordbox and recorded no snapshot, or left an unread track apart, goes back where it was
found: at the review of R-3113, #1931, 2026-12-26.
issue: no
---

**The mechanism.** R-3113 reads such a row as its track in the last snapshot only where the pair says whose order the snapshot holds (`pairs.Pair.order_told`), since elsewhere the sides may stand apart by an order made on Tidal and never taken, or rekordbox may stand as a sync wrote it. That is not said after a sync that wrote rekordbox and stopped, was served a short list, or skipped Tidal in a pair whose Tidal order is never written, after one that left a track it could not read apart on the two sides, nor in a record from before R-3113. The row's move is then read as nobody's, as it was before, and the sync that puts it back says it again, so the next move is kept.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair outside GIG READY synced as 1, 2, 3; 9, of 3's recording, put in for 3 with 3 left in the collection, and synced. Tidal put to 2, 1, 3 and Tidal skipped at its gate, then 9 put second: the next sync put rekordbox to 2, 1, 9. `test_moved_there_after_a_sync_that_wrote_rekordbox_alone_it_goes_back_as_it_did` and `test_a_record_that_does_not_say_whose_order_it_is_moves_nothing_until_the_next` pin it. No track is lost.

**Closes when:** a sync that writes rekordbox and records no snapshot keeps the order it left there, in every pair, and a snapshot says which tracks stand apart by whose order. Ledger only: it is one move, made straight after such a sync, and a second holds.
