---
title: Where a sync pair stops among its moves and one after it skips a side, a track nobody moved can lead once it reads, unless a sync had skipped a side before the stop
found: at the review of R-3049, #1865, 2026-12-24.
issue: yes
---

**The mechanism.** A skipped sync after a stop compares a track it cannot read with the order from before the stop, and the stop's own moves of the other tracks past it read as a person's move of it. R-3049 judges such a track where the stopped write found it, but only where an earlier sync had skipped a side, since a lone stop was to behave as before (`pair_write._unseen`, `held.order_left is not None`). Where the stopped run was continued, the continue keeps an order later than the stop, so the orders its moves can have left are not asked there either.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 2 served with no title and never moved; rekordbox put to 3, 4, 2, 1, that sync stopped at its second move; rekordbox put to 1, 3, 2, 4 and Tidal skipped; rekordbox put to 4, 3, 2, 1 and 2 read again: the next sync left both sides 3, 4, 1, 2, and the last order made in rekordbox was undone. No track is lost.

R-3050 names the same function for another cause, three skipped syncs in a row with no stop among them. R-3060 is the nearest neighbour: there the skipped sync finishes the stopped order itself, here it leaves Tidal where the stop did or a continue finished it. One change may close both.

**Closes when:** a skipped sync after any stop, continued or not, judges a track it could not read where the stopped write found it, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.
