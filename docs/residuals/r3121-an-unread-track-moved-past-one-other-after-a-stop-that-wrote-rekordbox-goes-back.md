---
title: Where a track Tidal lists with no title or artist changes sides with one other track alone on Tidal, after a sync pair that stopped once it had written rekordbox, its row stays where that write put it and both sides are put in rekordbox's order once it reads
found: at the build of R-3121, #1942, 2026-12-26.
issue: no
---

**The mechanism.** The finish of such a stop follows a track surely moved on Tidal since, and of two that changed sides alone, one of them read, which a person moved is a guess, so it is left (`pair_plan._finish_moved`, the function its sibling residual on a skipped side names for another loss, the reading the card asked for). Whichever of the two was moved, their order on Tidal is the person's, and rekordbox's row stands against it.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, and the sync stopped at its add, rekordbox written as 1, 4, 3, 5, 2. Tidal then put to 4, 1, 3, 2, 5. The next left rekordbox at 1, 4, 3, 5, 2 and Tidal at 4, 1, 3, 5, 2, and with 1 read again the one after put Tidal back to 1, 4, 3, 5, 2. No track is lost.

The track that stop itself added counts for nothing, since the write began without it: with 3 the one served with no title and Tidal put to 1, 4, 2, 5, 3, past 2 and 5, both sides end 1, 4, 3, 5, 2, as on `main`.

The same reading holds after a sync since that followed the track and skipped Tidal, where the row then keeps the first move's place and not the one from before the stop. From that stop, Tidal put to 4, 3, 1, 2, 5, a sync that skipped Tidal, then Tidal put to 4, 1, 3, 2, 5: both sides end 4, 3, 1, 5, 2, on `main` 1, 4, 3, 5, 2. With 3 taken off Tidal as well and 1 put first, they end 4, 1, 5, 2 where `main` ends 1, 4, 5, 2, the place 1 was put back in.

After a stop that skipped rekordbox such a track is followed (R-3052).

**Closes when:** the finish of such a stop takes Tidal's order of two that changed sides since, whichever was moved, unless the stop's own moves may be why, driven through `sync pair`. No issue: a song order after a stopped sync, which the board bar keeps in the ledger.
