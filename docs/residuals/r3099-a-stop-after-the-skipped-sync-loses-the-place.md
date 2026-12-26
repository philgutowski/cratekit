---
title: A sync that stops after one that skipped a side loses the place of a track Tidal withdrew that is back last, once it reads
found: at the review of R-3099, #1917, 2026-12-26.
issue: yes
---

**The mechanism.** The rows a sync that skipped a side left in place (`pairs.OrderLeft.returned`) are read only where no stopped write waits. A sync that then stops while the track still has no title owes Tidal an order that has the track last, and the sync that finishes it takes that order to rekordbox.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t3` withdrawn and synced, back last with no title, one sync with rekordbox skipped, 5 put first in rekordbox, a sync stopped at its add, then 3 reads: both sides end 5, 1, 2, 4, 3. No track is lost.

**Closes when:** a sync that finishes such a stop leaves the row where rekordbox has it, driven through `sync pair`. An issue: an order in rekordbox is undone and the pair said synced.
