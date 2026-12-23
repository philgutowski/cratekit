---
title: A sync pair emptied by a stopped removal whose last request landed is left out for six hours when one other track is alone there
found: round two's review of R-2996, #1812, 2026-12-23.
issue: no
---

**The mechanism.** Where a removal of every track stopped part way, the pair keeps the ones
not known to be off (`PairStore.leave`). If that is one track and it did come off, any other
single track on the playlist reads as that list but for its first track
(`pair_held.opening_alone`), so a new sync leaves the pair out while the write is under six
hours old.

**Measured cost.** Driven on fakes through `sync pair`, a request size of one: two tracks
taken off, the second removal landed and raised, then a person added one track on the
account. Each new sync left that pair out with `sync-pair-left-out` and exit 0, and finished
it once six hours had passed. Before R-2996 it finished at once. Nothing is lost.

**Closes when:** what is known to be off is kept on the pair apart from what is only asked
for. Ledger only: at the shipped size it takes 51 or 101 tracks all removed, a last request
that landed and raised, and a second change after.
