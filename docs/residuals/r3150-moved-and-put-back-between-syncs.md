---
title: A withdrawn track a person moves on Tidal after a stop and puts back last, with no sync between, keeps its old place in rekordbox
found: at the review of R-3150, #1976, 2026-12-27.
issue: no
---

**The mechanism.** The check docs/residuals/r3150-a-list-read-without-it-leaves-it-last.md names tells a person's place by the lists syncs read since. A move made and undone between two of them is on no list, so the row stays where rekordbox has it, as it does with no stop (R-3099).

**Measured cost.** 3 back last over a skipped sync, 5 put first and that sync stopped at its move, 3 put first on Tidal and then last again, 3 read: both sides end 5, 1, 2, 3, 4, where before R-3150 they ended 5, 1, 2, 4, 3. A place in the order, no track or row.

**Closes when:** never by the list alone, which shows no such move. Ledger only, by METHOD's rule on sync order findings.
