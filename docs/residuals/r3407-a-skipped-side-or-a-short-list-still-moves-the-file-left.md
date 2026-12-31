---
title: A file left in rekordbox without its track is still moved where a sync that skipped a side, or found Tidal's list short, comes after the one that put its track back for another file
found: by the build and the review of R-3407, #2122, 2026-12-31.
issue: no
---

**The mechanism.** `pair_plan._stands_at` reads the last whole sync alone, and is not asked where the merge judges the order by another base (`judged`, after a skipped side or a stopped write) or the list is short. The match then orders the file left as its track, as before R-3407.

**Measured cost.** Driven on fakes through `sync pair`, under GIG READY: 1, 2, 4 with 9 left of `t3`, 5 and then 8, of the same recording, added and synced, which puts `t3` back, and one more whole sync. A sync that finds Tidal's list short then ends rekordbox at 1, 2, 4, 5, 8, 9. So does 6 added, a sync that skips rekordbox and a whole one, with 6 last. It then holds, and no file or track is lost. Without R-3407 the same move came earlier, at the first whole sync.

**Closes when:** the place is read on those bases as well. Ledger only: a side has to be skipped or a list short first, and only the order is changed.
