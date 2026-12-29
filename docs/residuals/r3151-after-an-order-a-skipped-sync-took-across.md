---
title: A track Tidal withdrew goes last in rekordbox once it is back last, where a sync that skipped a side had already taken a new order across
found: at the review of R-3151, #1977, 2026-12-27.
issue: no
---

**The mechanism.** No row is named once either side stands in another order than the last whole sync left (`pair_plan._off_now`, `pair_write._left_in_place`), since the order kept does not say whether a person or a write of ours put a row where it is. Both sides may have that order by then, and nothing have moved since.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, Tidal put in the order 2, 1, 3, 4, one sync with Tidal skipped, `t3` withdrawn, one sync with rekordbox skipped, then `t3` back last: both sides end 2, 1, 4, 3. With no side skipped they end 2, 1, 3, 4. Someone who always skips a side has it after any reorder. No track is lost.

**Closes when:** an order both sides stand in after a skipped sync is read as agreed, as a snapshot's is, driven through `sync pair`. Ledger only, by Phillip's rule of 2026-12-27: it takes a skipped sync, and no track, row or file can be lost.
