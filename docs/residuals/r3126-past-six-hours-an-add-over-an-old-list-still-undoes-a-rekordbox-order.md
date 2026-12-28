---
title: With no stopped sync, a pair not synced again within six hours of a sync that added a track to Tidal over an old list still has the order made in rekordbox undone
found: at the build of R-3126, #1950, 2026-12-26.
issue: no
---

**The mechanism.** What R-3126 left. The order Tidal stood in before such an add is nobody's for six hours after it (`pair_plan._stood_before`), or until a sync reads Tidal in it with the new track, which settles it for good. A first reading past those hours is a person's, as any order but the one last kept is. Tidal may have stood there all along, which reads the same.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3126 and after. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1 and a sync that skipped rekordbox sent it; rekordbox put to 2, 1, 3, 4, 5 with 5 new, and one sync that skipped rekordbox served 2, 1, 3, 4 until its add landed; seven hours on, the next sync leaves both sides 4, 3, 2, 1, 5 and says it synced. No track is lost. It needs the old list at every offset, and no sync in between.

**Closes when:** the write reads Tidal back once after such an add and keeps the order read, one more request than it makes today, which the card declined, or the hours are lifted, which would undo a person's own order put back a day later. Ledger only, by METHOD's rule of 2026-12-27 on song order findings: a sync that skipped a side has to come before it, and nothing is lost.
