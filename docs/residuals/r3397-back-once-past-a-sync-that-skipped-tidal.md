---
title: A track taken off Tidal comes back once where a second copy of its file, or a file put in again, went in with no sync to say it went in before the track went, though a sync that skipped Tidal came after
found: at the build and the review of R-3397, #2113, 2026-12-30.
issue: no
---

**The mechanism.** The limit of R-3396, reached one sync later. Tidal gives no moment of a removal, so the first sync to read a file's new membership finds the track gone whether it went before that or after, and says so of it (`pairs.Pair.stood_off`), which R-3397 and R-3393 read as put in since. That word is taken back by the next sync to find the track listed, so a track put on Tidal again and taken off once more with no sync between leaves it standing too.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 3's recording, added beside 3 and synced; 9 added once more, or taken out and put in again; `t3` taken off Tidal; a sync that skipped Tidal. The next whole sync puts `t3` back there beside 9, where before R-3397 it took 9 out. The same where 9 went in after `t3` came off, `t3` was put back and it was taken off again, no sync between. With no sync that skipped Tidal, or one that skipped rekordbox, a second copy ended so before too, and so did one file added beside the first (R-3387). The gate shows the addition, and taken off once more after a whole sync it stays off. `test_so_it_is_put_in_before_its_track_went_unless_a_sync_came_between` pins the first.

**Closes when:** Tidal says when a track was taken off, or a sync runs between. The entry this card files beside it, on a track back at every sync that skips rekordbox, is that same word standing too long. Ledger only: a skipped or stopped sync has to come first, and it undoes a removal once with no track or file lost.
