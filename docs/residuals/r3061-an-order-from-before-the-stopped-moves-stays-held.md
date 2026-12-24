---
title: After a sync finished a stopped sync pair's moves with a side skipped, putting Tidal back to an order from before the moves the stop sent leaves the pair out however long you wait
found: at the build of R-3061, #1875, 2026-12-24.
issue: no
---

**The mechanism.** `pair_plan._pending` runs before the order is judged and knows the stopped write alone, not that a sync since finished it. A list on that write's way short of the moves it sent may be from before a move that landed, so the pair is held, for as long as it reads so. Past six hours from the finishing sync an older list is no longer the likely reason (R-3061), but the hold does not ask. Letting it through takes a pair refused today, which the card forbade.

**Measured cost.** Driven on fakes through `sync pair`. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1, the sync stopped at its first move and a sync that skipped rekordbox finished it; seven hours on Tidal put to 1, 2, 3, 4, or, the stop having come at its third move, to 2, 1, 3, 4: every sync leaves the pair out, writes nothing, and says the ways out, moving the playlist off that order in Tidal or releasing the pair. No track is lost and nothing false is said.

**Closes when:** the hold is let go past the same six hours where the stop's moves are known finished, two readings from after them agreeing, driven through `sync pair`. Ledger only: the pair says it was not synced and how to go on.
