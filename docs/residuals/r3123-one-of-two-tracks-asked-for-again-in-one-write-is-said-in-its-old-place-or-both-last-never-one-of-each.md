---
title: Once a stopped sync pair was finished, a sync served an old list that adds two tracks Tidal held before, one of them since taken off, still leaves an order nobody made for the next sync to bring into rekordbox
found: at the review of R-3123, #1948, 2026-12-26.
issue: no
---

**The mechanism.** A track asked for again over an old list may stand where it stood, or, where a person took it off since, last. `pair_write._may_stand` says each order in doubt twice, with every track asked for again in its old place and with every one last, never one of each.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3123 and after. Finished as 4, 3, 2, 1; 5 and 6 added and moved, Tidal right at 6, 5, 4, 3, 2, 1; one of the two taken off on both sides, then put back in rekordbox, its order changed; a sync that skipped rekordbox served 2, 1, 3, 4, from before both, asked for both again: in 5 of 6 such histories the next syncs leave both sides in an order nobody made. No track is lost.

**Closes when:** each track asked for again is said in both places on its own, which doubles the orders kept with each such track, or the ones a person took off since are known. Ledger only: it takes a list older than two adds, with one of the two taken off by hand on both sides since.
