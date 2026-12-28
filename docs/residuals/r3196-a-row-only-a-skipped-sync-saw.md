---
title: A row put in for one that only a sync that skipped a side saw put in for another goes where Tidal lists the track
found: at the build of R-3196, #1995, 2026-12-28.
issue: no
---

**The mechanism.** Which row a track was matched to is kept with the snapshot (`pairs.Pair.put_in`). A sync that skips a side moves no snapshot, so the order it keeps (`pairs.OrderLeft`) holds a row nothing says the track of, and once that row is gone it is read there as no track.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and a sync with either side skipped; 8, of it too, put in for 9 at the front. The next sync put rekordbox to 1, 2, 3, 8. No track is lost. `test_put_in_for_one_only_a_sync_that_skipped_a_side_saw_it_is_as_it_was` pins it.

**Closes when:** the order a skipped sync keeps says which row each track was matched to as the snapshot does. Ledger only, by METHOD's rule of 2026-12-27 on song order findings, since a skipped sync has to come before it.
