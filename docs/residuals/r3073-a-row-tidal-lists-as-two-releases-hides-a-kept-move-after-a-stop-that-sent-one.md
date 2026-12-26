---
title: Where Tidal lists one row as two releases, a move of a track Tidal did not name does not lead over a stopped sync pair that had sent a move
found: at review round two of R-3073, #1891, 2026-12-25.
issue: no
---

**The mechanism.** `pair_plan._unseen_at_stop` asks whether Tidal stands in an order the stopped write's moves can have left (`StoppedWrite.ways`). Those orders name the row once for each release and the order now names it once, so they never read as the same, and one track alone standing so is asked instead, which fails for one back where it was.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3073. A pair synced as 1, 2, 3, 4 with a second release of 3 last on Tidal; 4 served with no title and put before 3 there; rekordbox put to 1, 3, 2, 4 and that sync stopped at its first move; rekordbox put to 1, 4, 3, 2 and 4 read again: rekordbox ends 1, 4, 3, 2 and the move made on Tidal is undone, where with no move sent both end 1, 3, 2, 4. Naming each row once in those orders ends both so. No track is lost.

**Closes when:** each order in `StoppedWrite.ways` is read with a row named once, driven after a stop alone and after a skipped sync and a stop. Ledger only: it needs two releases of one row, a track not named and a stop among the moves at once.
