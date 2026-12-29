---
title: A track a person took off Tidal and put back beside a held row, or the held one itself, gives way to rekordbox's order after a sync that skipped a side
found: at the review of R-3150, #1976, 2026-12-27.
issue: no
---

**The mechanism.** `pair_plan._held_since` reads the order the last skipped sync kept and not the ones before it, so a track off Tidal at one of them and back since reads as unmoved. Beside a stopped sync R-3150 asks every list read since; with no stop nothing does.

**Measured cost.** Synced as 1, 2, 3, 4; 2 and 3 withdrawn and back last over a skipped sync; 4 taken off Tidal, a sync with rekordbox skipped, 4 put back second, then 2 and 3 read: both sides end 1, 2, 3, 4 and not 1, 4, 2, 3. The same with the withdrawn track itself taken off and put back last. A place in the order, no track or row.

**Closes when:** `_held_since` asks the same lists `_held_beside` does. Ledger only, by METHOD's rule on sync order findings.
