---
title: Where only a track Tidal lists with no title or artist is moved on Tidal after a sync pair that stopped once it had written rekordbox, its row stays where that write put it, and once it reads both sides are put in rekordbox's order
found: at the review of R-3082, #1901, 2026-12-25.
issue: yes
---

**The mechanism.** The sync after finishes the stopped order, since no track that reads moved (R-1446), and keeps the moved track where the person put it on Tidal. A stop that wrote rekordbox says no order it owed rekordbox's rows (`pair_stopped.ROW_ORDER`), so the finish places none (`pair_plan._finish_followed`), and the snapshot moves with the sides apart on it and nothing saying why. R-3052 left such a stop as it was.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3082: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, and the sync stopped at its add, rekordbox written as 1, 4, 3, 5, 2. Tidal then put to 4, 3, 1, 2, 5. The next left rekordbox at 1, 4, 3, 5, 2 and Tidal at 4, 3, 1, 5, 2, and with 1 read again the one after put Tidal back to 1, 4, 3, 5, 2. No track is lost. R-3082 reaches it from one more state: a second stop that wrote rekordbox now puts the row where Tidal lists it, which is right, and a move of that track after it is then undone where before the sides had been left apart on it. Seen so in 3 of 149 random scripts.

R-3107 names the same function and is another fault, of two such tracks at the finish of a stop that skipped rekordbox.

**Closes when:** a finish of a stop that wrote rekordbox follows a track surely moved on Tidal since, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.
