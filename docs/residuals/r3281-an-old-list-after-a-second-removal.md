---
title: A track taken off Tidal twice, a sync that skipped Tidal having taken its row out each time, comes back where Tidal then serves the list from between
found: at the second review of R-3281, #2057, 2026-12-29.
issue: no
---

**The mechanism.** A row a sync took out of rekordbox is kept with when that sync first asked for Tidal's list, and once a sync put it in
again and another took it out the first moment stands (`pairs.PairStore.took_out`), since the later list may itself be an old one and a
track a person put back would then be lost. So a list from between the two, with the date the track had there, reads as a put back.

**Measured cost.** Driven on fakes through `sync pair` with the old list put there by hand: `t3` off Tidal, a sync with Tidal skipped, `t3` back, a second
such sync, `t3` off again, a third, then Tidal's list from after the second. The next sync puts row 3 in rekordbox again, and the track on Tidal once
its list is read whole. Before R-3281 it was so where the last whole sync had dated `t3`; with no date held the track stayed off. Taken off once more, it stays off.

**Closes when:** the list a sync that skipped Tidal read is known for a current one. Ledger only: it takes three skipped syncs and an old list, and nothing
is lost.
