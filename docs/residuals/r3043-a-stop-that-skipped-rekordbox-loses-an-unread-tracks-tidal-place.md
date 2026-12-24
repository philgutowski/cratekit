---
title: A sync pair that finishes a stop which skipped rekordbox, Tidal's order leading, leaves the row of a track Tidal lists with no title or artist where rekordbox had it, and once it reads both sides are put in rekordbox's order
found: at the build of R-3043, #1855, 2026-12-24.
issue: yes
---

**The mechanism.** R-3043 places nothing beside a stopped write not yet settled, whose order is finished as it was: where the interrupted moves left such a track is not always where the stopped order was taking it (R-1432, R-1446). A stop that wrote rekordbox had placed the row already. One that skipped rekordbox had not, and the sync that finishes it brings Tidal's order in without it (`plan_pair`).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, rekordbox skipped at its gate and the sync stopped at its add. The next left rekordbox at 4, 3, 5, 2, 1 and Tidal at 1, 4, 3, 5, 2, and with 1 read again the one after put Tidal to 4, 3, 5, 2, 1. No track is lost.

**Closes when:** a finish Tidal's order leads places such a row where the finished order has it on Tidal, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.
