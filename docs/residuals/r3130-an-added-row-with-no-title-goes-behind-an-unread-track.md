---
title: Where a sync that skipped rekordbox adds a row whose own track Tidal then lists with no title or artist, the row goes behind the other such track it was put just before in rekordbox
found: at the review of R-3130, #1953, 2026-12-27.
issue: no
---

**The mechanism.** The skipped sync says the row is owed rekordbox's place (`pairs.OrderLeft.owed`), and the next asks `pair_plan._put_before` for it. That function moves only rows whose track reads, so one that does not is left where the add put it on Tidal, behind the other unread track, and rekordbox takes that order.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, its track served with no title too, rekordbox skipped, then a whole sync: both sides end 4, 3, 2, 1, 6, where they end 4, 3, 2, 6, 1 with every track read, or with 6 alone unread. No track is lost. How often Tidal withholds the title of a track it was just asked to add is not measured.

Neither R-3132, a stop before its first move, nor R-3133, an unread track that reads again: here no sync stopped and neither track reads.

**Closes when:** a row owed its place goes before the unread track it was put before whether its own track reads or not, driven through `sync pair`. Ledger only, by the board bar: it needs a skipped sync and a track with no title before it, and no track, row or file is lost.
