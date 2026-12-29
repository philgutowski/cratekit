---
title: Where a track that reads was moved on Tidal too, after a sync pair that stopped once it had written rekordbox, a move of a track Tidal lists with no title or artist is not followed and is undone once it reads
found: at the review of R-3121, #1942, 2026-12-26.
issue: no
---

**The mechanism.** A track that reads having moved since, nothing of the stop is finished and Tidal's order leads. The rule for a stop passed over so (`pair_plan._since_followed`, R-3082) follows a row only where the stop says the order it owed rekordbox's rows, and one that wrote rekordbox owed none. R-3121 follows a sure move at a finish alone.

R-3118, R-3119 and R-3120 name the same function and are other losses, in other states.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, and the sync stopped at its add, rekordbox written as 1, 4, 3, 5, 2. Tidal then put to 3, 4, 2, 1, 5. The next left rekordbox at 1, 3, 4, 2, 5 and Tidal as it was put, and with 1 read again the one after put Tidal to 1, 3, 4, 2, 5. No track is lost.

`test_after_a_stop_that_wrote_rekordbox_it_keeps_its_place_there` holds the row where a move is not sure.

**Closes when:** the sync that passes over a stop that wrote rekordbox follows a track surely moved on Tidal since, driven through `sync pair`. No issue: a song order after a stopped sync, which the board bar keeps in the ledger.
