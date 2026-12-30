---
title: A row put in for another that a sync skipping a side saw beside its track is taken out though a person puts it in again after the track was taken off Tidal
found: at the build of R-3354, #2089, 2026-12-30.
issue: yes
---

**The mechanism.** The pair's record names each row a sync since the last whole one read as a track's (`pairs.Pair.matched`), and not when it was put in. So `pair_plan._another_put_in` reads one named there as standing before its track went, whichever membership it has now.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3354: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put in for 3; a sync that skipped either side; `t3` taken off Tidal; 9 taken out and put in again. The next whole sync takes 9 out, and neither playlist has the track. With another file of the recording, or with no such sync between, it stays. `test_one_put_in_again_after_such_a_sync_goes_as_it_did` pins it.

**Closes when:** the record keeps a row's membership too. An issue, though a skipped or stopped sync has to come before it, since the track is left on neither playlist; its file and its row in the collection stay. One card carries it with the row added beside the first before a sync that skipped Tidal or stopped.
