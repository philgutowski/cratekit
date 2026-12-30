---
title: A track taken off Tidal comes back once where a second copy of its file, or a file put in again, went in just before with no sync between, though a sync that skipped Tidal came after
found: at the build of R-3397, #2113, 2026-12-30.
issue: no
---

**The mechanism.** The limit of R-3396, reached one sync later. Tidal gives no moment of a removal, so the first sync to read a file's new membership finds the track gone whether it went before that or after, and says so of it (`pairs.Pair.stood_off`), which R-3397 and R-3393 read as put in since.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 3's recording, added beside 3 and synced; 9 added once more, or taken out and put in again; `t3` taken off Tidal; a sync that skipped Tidal. The next whole sync puts `t3` back there beside 9, where before R-3397 it took 9 out. With no sync that skipped Tidal, or one that skipped rekordbox, a second copy ended so before too. The gate shows the addition, and taken off once more it stays off. `test_so_it_is_put_in_before_its_track_went_unless_a_sync_came_between` pins it.

**Closes when:** Tidal says when a track was taken off, or a sync runs between. Ledger only: a skipped or stopped sync has to come first, and it undoes a removal once with no track or file lost.
