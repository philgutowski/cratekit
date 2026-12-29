---
title: After a sync pair stopped among its moves a second time, an old list in the order that stop was going to is taken for its moves having landed where no sync knows Tidal had stood in that order, and the half done order still goes into rekordbox
found: at the merge of R-3124, #1949, with R-3085, #1906, 2026-12-28.
issue: no
---

**The mechanism.** R-3085 takes a list that shows the end of a stop's moves for their landing unless Tidal is known to have stood in that order before, and `pair_plan._stop_left` then says that order alone. Nothing knows it where a person put Tidal there and back between two syncs, or where both stops were recorded by a version from before R-3085, whose record does not say.

**Measured cost.** Driven on fakes through `sync pair`, each the same before R-3124. A pair synced as 1, 2, 3, 4, a first stop that left Tidal 2, 1, 3, 4; Tidal put to 1, 4, 2, 3 and back with no sync between; a second stop on the way to 1, 4, 2, 3 that left 4, 2, 1, 3; syncs that skipped Tidal served 1, 4, 2, 3, then 5 added last over it: both sides end 4, 2, 1, 3, 5. With the older version's records: stopped on the way to 4, 3, 2, 1, then on the way back to 1, 2, 3, 4 with Tidal at 2, 3, 1, 4; one to three syncs that skipped Tidal served 1, 2, 3, 4, and 5 added over it: both sides end 2, 3, 1, 4, 5. No track is lost.

**Closes when:** a list in that order within six hours of the last move no longer ends where the moves can have left Tidal, driven through `sync pair` with an order a person made on Tidal after it still leading. Ledger only, by METHOD's rule of 2026-12-27 on song order findings: it takes a stopped sync first and no track is lost.
