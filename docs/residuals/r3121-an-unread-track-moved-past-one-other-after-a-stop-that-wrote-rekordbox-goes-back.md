---
title: Where a track Tidal lists with no title or artist changes sides with one other track alone on Tidal, after a sync pair that stopped once it had written rekordbox, its row stays where that write put it and both sides are put in rekordbox's order once it reads
found: at the build of R-3121, #1942, 2026-12-26.
issue: yes
---

**The mechanism.** The finish of such a stop follows a track surely moved on Tidal since, and of two that changed sides alone, one of them read, which a person moved is a guess, so it is left (`pair_plan._finish_moved`, the reading the card asked for). Whichever of the two was moved, their order on Tidal is the person's, and rekordbox's row stands against it.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, and the sync stopped at its add, rekordbox written as 1, 4, 3, 5, 2. Tidal then put to 4, 1, 3, 2, 5. The next left rekordbox at 1, 4, 3, 5, 2 and Tidal at 4, 1, 3, 5, 2, and with 1 read again the one after put Tidal back to 1, 4, 3, 5, 2. No track is lost.

After a stop that skipped rekordbox such a track is followed (R-3052).

**Closes when:** the finish of such a stop takes Tidal's order of two that changed sides since, whichever was moved, unless the stop's own moves may be why, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.
