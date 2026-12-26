---
title: A sync that stops before one that skips a side loses the place rekordbox gave a track Tidal lists with no title, once it reads
found: at the review of R-3114, #1932, 2026-12-26.
issue: yes
---

**The mechanism.** A place is held where the order the skipped sync kept says it is owed (`pair_plan._place_given`), and a plan with a stopped write behind it does not say (`PairPlan.rekordbox_owed` is None). So after a stop and a skipped sync the record names no such row, and Tidal's order leads once the track reads.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title, rekordbox put to 1, 4, 2, 3 and synced; 5 added in rekordbox after 1, a sync stopped at its add, one with rekordbox skipped, then 4 reads: both sides end 1, 5, 2, 3, 4. With whole syncs they end 1, 5, 4, 2, 3. No track is lost.

**Closes when:** a plan that finishes or passes a stop says which rows are owed a place as the last whole sync left them (`Pair.owed`), driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.
