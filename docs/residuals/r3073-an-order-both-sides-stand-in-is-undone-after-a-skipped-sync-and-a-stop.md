---
title: After a sync pair that skipped a side and one that stopped, an order a person made on Tidal and then in rekordbox too is undone on both once a track Tidal did not name reads
found: at review round one of R-3073, #1891, 2026-12-25.
issue: yes
---

**The mechanism.** R-3049 has a stopped order led for by a move an earlier skipped sync kept (`pair_plan._unseen_at_stop`), and asks neither whether rekordbox has been put in Tidal's order since nor whether it still holds the track, or any it passed. The stopped order is then written over both sides. R-3073 asks both after a stop with no skipped sync before it, and leaves this as it was, since its card does.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3073. A pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal; rekordbox put to 2, 1, 3, 4 and Tidal skipped; rekordbox put to 1, 3, 2, 4 and that sync stopped before a move; rekordbox put to 1, 2, 4, 3, as Tidal stands, and 4 read again: the next sync left both sides 1, 3, 2, 4. With 4 taken out of rekordbox and the rest put to 3, 2, 1 instead, it left both 1, 3, 2. The same with a track added by the stopped sync. No track is lost.

**Closes when:** the two questions `_unseen_at_lone_stop` asks are asked after a skipped sync too, driven through `sync pair`. An issue: the order a person made is undone on both sides and the pair said synced.
