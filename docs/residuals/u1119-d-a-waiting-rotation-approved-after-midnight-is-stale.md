---
title: A rotation a pass left waiting and approved after local midnight is refused decision-stale
found: at the review of #1521, U1119, 2026-12-12.
issue: no
---

**The mechanism.** The pass dispatches `inbox rotate --if-writes` with no
`--as-of`, so the run ages batches against the day it runs; an answer resumed
the next day plans against another day, every age one more, and the digest
moves.

**Measured cost.** Driven by the review with the date patched a day on: exit
11, `decision-stale`, nothing written. The next pass plans it again in place.

**Closes when:** the pass names the day in the run's command line and plans it
again in place under that day, or the refusal is accepted as the cost.
