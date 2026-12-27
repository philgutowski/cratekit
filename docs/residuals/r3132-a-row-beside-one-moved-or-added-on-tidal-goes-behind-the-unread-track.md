---
title: Where Tidal's order leads and a sync that skipped rekordbox added a row last on Tidal, the row a person put in rekordbox just before a track Tidal lists with no title or artist goes behind it on both sides if another row between the two was moved, or added, on Tidal by a person
found: at the build of R-3132, #1955, 2026-12-26.
issue: yes
---

**The mechanism.** `pair_plan._put_before` walks rekordbox's rows and puts before the unread track the run of owed rows that ends at it. A row between them that is not owed ends the run, since the skipped sync's own order has already placed what stands before a track it read. One a person has since moved on Tidal, or added there, stands elsewhere there by that person's hand and placed nothing, so the row before it is left with nothing it was put before.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`, a pair synced as 4, 3, 2, 1 with 1 served with no title. 5 and 6 added in rekordbox between 2 and 1, rekordbox skipped, then 6 moved to the head on Tidal: both sides end 6, 4, 3, 2, 1, 5, where they end 6, 4, 3, 2, 5, 1 with every track read; the same after a stop before the first move. And 5 added so and rekordbox skipped, 6 added last on Tidal and between 5 and 1 in rekordbox, a sync that stops before its first move and a whole one: both end 4, 3, 2, 1, 5, 6, where they end 4, 3, 2, 5, 1, 6 with no stop. The same end where 6, added so on Tidal, does not read either, stop or none. No track is lost. All are pinned in `tests/test_sync_pair_unread_place.py` as known wrong.

**Closes when:** a row between the two that a person moved or added on Tidal no longer ends the run, keeping Tidal's place itself, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.
