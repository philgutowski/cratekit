---
title: After a skipped sync pair and one that stopped, a move past a track taken out of rekordbox and since put back on Tidal does not lead though the sync keeps that track
found: at review round one of R-3104, #1919, 2026-12-26.
issue: no
---

**The mechanism.** R-3104 leaves out a track the snapshot has in rekordbox that is not there now. One a person also took off Tidal and put back there later is kept by the sync, which adds it to rekordbox again, and the move past it is still left out. R-3073's path does the same.

**Measured cost.** Driven on fakes through `sync pair`: 4 moved before 3 on Tidal while not read, and a sync that skipped rekordbox; rekordbox reordered and Tidal skipped; a stop owing 1, 3, 2, 4, then 3 taken out of rekordbox, taken off Tidal and put back there, and rekordbox put to 4, 2, 1. Both sides end 4, 2, 1, 3, the last order made in rekordbox, and 1, 3, 2, 4 before R-3104. No order a person made last is lost.

**Closes when:** the rule reads which tracks the merge keeps rather than which rekordbox holds. Ledger only.
