---
title: A row put in for one that only a sync that skipped a side saw put in for another goes where Tidal lists the track
found: at the build of R-3196, #1995, 2026-12-28.
issue: no
---

**The mechanism.** The rows each track was read as are kept with the pair (`pairs.Pair.matched`), and `pair_plan._put_in_before` reads only those the last whole sync's snapshot holds. A sync that skips a side moves no snapshot, so the row it saw put in stands only in the order it keeps (`pairs.OrderLeft`), and once that row is gone it is read there as no track. Nor is the row the snapshot holds read as the track there, where the record names a third row beside it and the one put in last, since that one may have stood for the track in the order kept, nor where that sync saw the row the track's link names put in, since the link may be that sync's own.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and a sync with either side skipped; 8, of it too, put in for 9 at the front. The next sync put rekordbox to 1, 2, 3, 8. No track is lost. `test_put_in_for_one_only_a_sync_that_skipped_a_side_saw_it_is_as_it_was` pins it. In a pair whose Tidal order is never written, which keeps no such order, 9 put in for 3 and synced as 1, 2, 9, 3 put back in for it at the front and a sync that skipped rekordbox ends 1, 2, 3 as well: `test_nor_where_such_a_sync_saw_the_first_put_back`.

**Closes when:** a row of the order a skipped sync kept is read by the record as one of the snapshot is, and a link says whether a whole sync had it. Ledger only, by METHOD's rule of 2026-12-27 on song order findings, since a skipped sync has to come before it.
