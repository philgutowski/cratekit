---
title: A withdrawn track a sync read the list without, back last before or after a stop, still ends last in rekordbox too
found: at R-3150's build and its review, #1976, 2026-12-27.
issue: no
---

**The mechanism.** `pair_plan._held_beside` keeps no row beside a stopped sync where a list read since the last whole one was without a track that is back now. It cannot tell a track Tidal withdrew again from one a person took off and put back last, so Tidal's order leads, as before R-3150. The same goes for one first back after a sync that skipped a side while it was still withdrawn, and for one missing from a short list a stopped sync kept.

**Measured cost.** Synced as 1, 2, 3, 4; 3 withdrawn and back last with no title over a skipped sync, 5 put first and that sync stopped, 3 withdrawn again over another skipped sync, then back last and read: both sides end 5, 1, 2, 4, 3 and not 5, 1, 2, 3, 4. A place in the order, no track or row.

**Closes when:** the record says which side of the two took it off. Ledger only, by METHOD's rule on sync order findings.
