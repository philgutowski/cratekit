---
title: After a stopped sync pair waited over an old list without a track added since, moving a track Tidal lists with no title there can bring the stop's half done order into rekordbox
found: at the early merge check of R-3143, #1969, 2026-12-29.
issue: no
---

**The mechanism.** The wait keeps the order the stop's moves end in as read and settled, as R-3085's does, while Tidal stands part way through them. A sync that then finds a track with no title moved asks whether the tracks that read stand off that order (`pair_plan._readable_moved`), and takes the half done order they stand in for one a person made. R-3138 is another loss of such a move. R-1449 and R-1451 name the same function and are other faults, of a pair held too long and of who leads.

**Measured cost.** Driven on fakes through `sync pair`, on `main` with #1942 and with R-3143 beside it: a pair synced as 2, 4, 3, 1, then as 4, 2, 1, 3; rekordbox put to 2, 4, 5, 3, 1 with 5 new; the sync stopped at its second move, Tidal at 5, 3, 4, 2, 1; one sync served 2, 4, 3, 1, which waits; 1 listed with no title and put first on Tidal. Both sides end 5, 3, 4, 2, 1, the half done order. Without R-3143 both end 1, 5, 3, 4, 2, the person's, since the old list was recorded as synced. **`main` without R-3143 keeps the person's move in all 15 such shapes driven, a stop at each of three moves and 1, 2 or 4 put first or last. With R-3143, 9 of the 15 end with the other tracks in the half done order and one in the stop's order, and 5 as the person put it.** With no old list served all 15 end in the order the stop was sending, with it and without. Where Tidal had stood in the whole order, R-3085's wait does the same without R-3143. No track is lost.

**The way to try.** `_readable_moved` answering no where the settled order is the stop's end and the tracks that read stand on the moves' way to it. No shape then ended half done, but most lose the person's move to the stop's order. It changes R-3085's rule, so it was not taken here.

**Closes when:** a reading kept while a stop's landing waits is told apart from one Tidal was read to stand in, and a track with no title moved after it keeps its place, driven through `sync pair`. Ledger only, by the board bar: it takes a stopped sync, an old list and a track with no title, and no track is lost.
