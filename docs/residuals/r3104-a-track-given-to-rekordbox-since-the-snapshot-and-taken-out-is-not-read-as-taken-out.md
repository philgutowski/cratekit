---
title: After a skipped sync pair and one that stopped, a move past a track rekordbox was given since the last whole sync, and a person then took out, still leads
found: at review round one of R-3104, #1919, 2026-12-26.
issue: no
---

**The mechanism.** R-3104 reads a track as taken out of rekordbox where the snapshot holds it there. One a sync since put there, a side skipped, is not in the snapshot, so a move past it alone leads over the order made last in rekordbox.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3104. Synced as 1, 2, 3, 4; 4 not read, 7 added on Tidal and brought into rekordbox by a sync that skipped Tidal; 4 put behind 7 on Tidal, and rekordbox skipped; a stop owing 1, 3, 2, 4, 7; 7 taken out of rekordbox and the rest put to 4, 3, 2, 1: both sides end 1, 3, 2, 7, 4. The sync brings 7 back for the same reason, so the move is still one between two tracks both sides end up holding.

**Closes when:** a track known to have been put in rekordbox since the snapshot and gone from it is read as taken out by the merge and by this rule alike. Ledger only.
