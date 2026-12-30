---
title: A track taken off Tidal comes back once where a file put in for another of its recording, and seen by a sync that skipped a side or stopped, was taken out and put in again just before
found: at the review of R-3386, #2107, 2026-12-30.
issue: no
---

**The mechanism.** Tidal gives no moment of a removal, so with no sync between them, a file put in again before its track was taken off reads the same as one put in again after, which R-3386 keeps (`pair_plan._another_put_in`). It is the limit R-3354 has for a file put in once.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put in for 3; a sync that skipped either side, or stopped; 9 taken out and put in again; `t3` taken off Tidal. The next whole sync puts `t3` back there beside 9, where before R-3386 it took 9 out. The gate shows the addition, and taken off once more it stays off. With a sync that skipped a side between the last two, it stays off at once. `test_so_it_is_where_its_track_went_after_unless_a_sync_came_between` pins both.

**Closes when:** Tidal says when a track was taken off, or a sync runs between. Ledger only: a skipped or stopped sync has to come first, and it undoes a removal once with no track or file lost.
