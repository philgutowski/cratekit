---
title: Two old lists that agree at every offset, in the order a stopped sync pair was moving Tidal to, are still taken for its landing
found: at the build of R-3085, #1906, 2026-12-25.
issue: no
---

**The mechanism.** R-3085 has such a list wait for a second reading at least five minutes on, or for a read from further on. A provider serving the same old list at every offset, both times, passes both, as two old readings pass every other wait the sync has (R-2964's limits).

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1, then as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1, the sync stopped at its first move, which landed; two syncs served 4, 3, 2, 1 whole: both sides end 2, 1, 3, 4, as one such sync did before R-3085. No track is lost. Half way at 2, 1, 3, 4, with that list served once and then 1, 4, 2, 3, an order Tidal had held earlier, served whole to three syncs, the third writes 1, 4, 2, 3 into rekordbox and both sides end 2, 1, 3, 4, where before R-3085 one such list did. One old from its start alone is told however often it is served.

**Closes when:** a list says when it is from. Ledger only: it takes a stop, an order put back to one Tidal had held within the hours, and the same old list served at every offset twice or more, five minutes apart.
