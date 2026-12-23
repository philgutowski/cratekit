---
title: A row put among the tracks of a pair whose account led order is still pending goes last when its only add landed and raised
found: round one's review of R-3011, #1828, 2026-12-23.
issue: no
---

**The mechanism.** A stopped write whose moves were sent is never hidden by a later record
that sent none (R-1394, `pair_stopped.stopped_writes`), since only it says how far the moves
got. So the order a later run owes beside a failed add is recorded and not read, and where
the account led the pending order, the new row's place in rekordbox is not known as anyone's.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3011: 5 put second
over such a pending order, its add landed and raised, and the next sync put 5 last on both
sides. No track is lost.

**Closes when:** a pending write's moves and a later run's order are read together. Ledger
only: it needs a stop among an order's moves, then a second stop at an add that landed.
