---
title: A track taken off Tidal and added back there since the last sync pair reads as a Tidal reorder, and leads over an order made in rekordbox
found: at review round one of R-3044, #1856, 2026-12-24.
issue: no
---

**The mechanism.** Tidal puts an added track last, so one taken off and added back has changed place among the others. The order rule reads places alone, so Tidal counts as reordered, and where rekordbox was reordered as well Tidal leads. After a whole sync, or one with a side skipped, that is as it was; R-3044 judges a stop alone by the same rule, where the snapshot, which that track was not in, judged before. Beside a stopped write still standing the track is left out (`plan_pair`), told by the date Tidal gives it and by standing last, but only where the snapshot held it: one brought in since has no date there to be read against.

**Measured cost.** Driven on fakes through `sync pair`. 4 added second on Tidal, the sync stopped at its add of 5, then 4 taken off Tidal and added back last, and rekordbox put to 3, 2, 1, 4, 5: the next sync left both sides 1, 2, 3, 4, 5, and before R-3044 3, 2, 1, 4, 5. It needs the same track off and on again and a rekordbox reorder between two syncs. No track is lost, and rekordbox put in the order again leads.

**Closes when:** a track added back on Tidal since the last sync, told by the date Tidal gives it and by standing last, is left out of what says Tidal was reordered, driven through `sync pair` after a whole sync, one that skipped a side and one that stopped which first brought it in. Ledger only: the rule is the one the guide states, a person who put a track elsewhere on Tidal moved it.
