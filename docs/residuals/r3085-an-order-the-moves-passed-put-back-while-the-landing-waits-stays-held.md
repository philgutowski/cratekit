---
title: While a stopped sync pair's landing waits for its second reading, putting Tidal back to an order its moves passed through leaves the pair out however long you wait
found: at the review of R-3085, #1906, 2026-12-25.
issue: no
---

**The mechanism.** Before R-3085 the first sync that read such a landing recorded it, and any order made on Tidal after that led. Now that sync waits where the list may be an old one, so the stopped write still stands at the next, and a list on its way short of the moves it sent is held as it is where no sync ran between (`pair_plan._pending`). The order read first may have been old and this one true, which nothing in either says. It is R-3087's hold, reached one sync later.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1, then as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1, the sync stopped at its last move, which landed; one sync, which waits; Tidal put to 1, 2, 3, 4, to 2, 1, 3, 4 or to 3, 2, 1, 4, at once or twenty hours on: every sync after leaves the pair out, writes nothing, and says the ways out, moving the playlist off that order in Tidal or releasing the pair. Any other order leads at the third sync that reads it, and taking Tidal through one that way and back is a way out too. Made with no sync since the stop, all were held or undone before R-3085 too.

**Closes when:** with R-3087, the hold is let go past six hours from the last move sent where two readings from after them agree on an order those known to have landed rule out. Ledger only: the pair says it was not synced and how to go on.
