---
title: A row put in for a track Tidal lists with no title, the old row left in the collection, loses the place rekordbox gave it where the track reads straight after a sync that skipped a side
found: at the review of R-3114, #1932, 2026-12-26.
issue: no
---

**The mechanism.** The order a skipped sync keeps says which rows Tidal is owed a place for by the row (`pairs.OrderLeft.owed`), and while the replaced row stays in the collection the link of the track names that one. So the new row is read as no track (`pair_plan.plan_pair`, `as_key`), `pair_plan._place_given` finds nothing owed, and Tidal's order leads. With the old row taken out of the collection the place stands. R-3113 is the same link read at another place. R-3115 is another way a place still owed is lost, with no row replaced.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title, rekordbox put to 1, 4, 2, 3 and synced; 9, of 4's recording, put in its place with 4 left in the collection; 5 added last on Tidal, one sync with a side skipped, then every track reads: rekordbox ends 1, 2, 3, 9, 5. With no side skipped it ends 1, 9, 2, 3, 5. No track is lost. Driven the same with the old row gone and the new one put in between two syncs that skip a side: the second forgets what the first said was owed, and both sides end 1, 2, 3, 9, 5, where whole syncs end 1, 9, 2, 3, 5.

**Closes when:** `_place_given` reads a row of that order as the track it is matched to now, as `_unread_followed` does (`matched`), and a second skipped sync says it again for the new row, driven through `sync pair`. Ledger only: it needs a skipped sync and a track Tidal lists with no title before it, and no track, row or file is lost.
