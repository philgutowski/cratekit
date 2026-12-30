---
title: In a pair whose Tidal order is never written, a row put in for one that was itself put in goes where Tidal lists the track once a sync that skipped a side saw it there with the first gone from the collection
found: at the build of R-3320, #2071, 2026-12-29.
issue: no
---

**The mechanism.** That sync links the track to the row there now, since its old link names a row that left, and keeps no order in such a pair. The pair's record then names the linked row beside the one the snapshot holds, and `pair_plan._put_in_before` reads neither, since a link that sync made cannot be told from one it found, as for the first put back (R-3321). `pairs.Pair.put_in` names the gone row still, so nothing more needs to be kept.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3; 9, of 3's recording, put in for 3 and synced; 8 put in for 9 at the front, 3 gone from the collection, and a sync that skipped rekordbox. The next sync put rekordbox to 1, 2, 8. No track is lost. With no side skipped 8 stays at the front. `test_nor_does_a_sync_that_renewed_that_link_read_it_as_the_track` pins it.

**Closes when:** the row `put_in` names is read as its track there too, with R-3321. Ledger only, by METHOD's rule of 2026-12-27 on song order findings, since a skipped sync has to come before it.
