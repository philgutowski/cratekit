---
title: A track taken off Tidal, its row put in again in rekordbox, put on Tidal by a sync that stopped there and taken off Tidal once more, comes back once
found: at the build of R-3354, #2089, 2026-12-30.
issue: no
---

**The mechanism.** The row put in since the last whole sync is read as an addition, and the sync that stopped moved no snapshot. What it asked Tidal for (`pair_plan._own_adds_off_there`, R-3067) is not read while a stopped sync is on record, so the later removal reads as the first one.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; `t3` taken off Tidal, row 3 taken out of rekordbox and put in again, a sync that stopped at its add of `t3` with the add landed, and `t3` taken off Tidal again. The next sync puts it back there. The same before R-3354 for row 3, and with R-3354 for another row of its recording, which before it was taken out and never reached Tidal. After a sync that finishes, the removal holds.

**Closes when:** a stopped sync's own add is read as held by Tidal from then on. Ledger only, by Phillip's rule of 2026-12-27, since a stopped sync has to come before it.
