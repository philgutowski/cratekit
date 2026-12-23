---
title: A track a stopped sync pair write added, taken off by a person before the next sync, is put back
found: round one's review of R-2996, #1812, 2026-12-23.
issue: no
---

**The mechanism.** A stopped write moves no snapshot, and `PairStore.leave` is read only to
doubt a list, never to merge from. A track that write landed and a person then takes off one
side reads as an addition on the other.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-2996: 3 and 4 added,
the second request failed, 3 taken off in rekordbox, and the next sync put it back. Taking it
off again after a whole sync holds.

**Closes when:** the merge reads what a stopped write is known to have landed. Ledger only:
it needs a stop and a person's own change to the same track before the next sync, and nothing
is lost.
