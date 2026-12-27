---
title: A track Tidal did not name, moved there and then only partly put back after a stopped sync pair, still leads over an order made last in rekordbox once it reads
found: at the review of R-3102, #1918, 2026-12-27.
issue: no
---

**The mechanism.** A move of a track Tidal did not name is let go of only where the track is back for certain where it was before (`pair_plan._unseen_at_stop`). One moved again, neither where the person first put it nor quite where it began, is not told from one left where it was put, so it still leads.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 2 served with no title and put behind 3 on Tidal; rekordbox put to 3, 2, 1, 4 and that sync, one from before R-3054, stopped after two moves; Tidal put to 2, 3, 1, 4; rekordbox put to 4, 3, 2, 1 and 2 read again: both sides end 3, 2, 1, 4, on `main` before R-3102 too. Since R-3102 a second stop between, rekordbox put to 4, 1, 3, 2 and stopped at its first move, ends 4, 1, 3, 2 the same way, where it ended in the order made last. The order is one move to put right, and no track is lost.

**Closes when:** a track moved on Tidal and moved again before it reads leads only by where it stands then, after one stop and after several, driven through `sync pair`. Not an issue: it takes two moves of one track Tidal does not name with a stop between, and a third order in rekordbox.
