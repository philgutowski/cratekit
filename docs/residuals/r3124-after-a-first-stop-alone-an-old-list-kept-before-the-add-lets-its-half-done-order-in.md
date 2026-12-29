---
title: After a sync pair stopped among its moves once, two syncs that skip Tidal over an old list before a track is added still let the half done order into rekordbox
found: at the build of R-3124, #1949, 2026-12-26.
issue: no
---

**The mechanism.** R-3124 is this after a second stop, closed. `pair_plan._stop_left` says where a stop's moves can have left Tidal only where another stop came before it, since that card put a first stop alone out of scope. After one stop, two syncs that skipped Tidal keep the old list's order, and the add after them says nothing of where the moves had got.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3124 and after. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1 and the sync stopped with Tidal at 2, 1, 3, 4 (also 3, 2, 1, 4); two syncs that skipped Tidal, served 1, 4, 2, 3 (also 3, 1, 4, 2); rekordbox put to that order with 5 new, last, and one sync that skipped rekordbox added it over the same list: the next syncs leave both sides 2, 1, 3, 4, 5. With one such sync before the add, or none, it stays right. No track is lost.

**Closes when:** `_stop_left` says it after a first stop too, its last condition dropped, driven through `sync pair` with an order a person made on Tidal once a list shows the add still leading. Ledger only, by METHOD's rule of 2026-12-27 on song order findings: it takes a stopped sync first and no track is lost.
