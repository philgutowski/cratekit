---
title: A track Tidal withdrew that is back at the end of the playlist, with no title or artist, moves its row to the end in rekordbox though nobody moved it
found: at the review of R-3051, #1867, 2026-12-24.
issue: yes
---

**The mechanism.** A row kept while its track is withdrawn (U1112) stands last in the record's order, where no list held it. A track back at the end stands where the record has it, so once it reads rekordbox's order leads. While it does not read, R-3043 leaves what was withdrawn out of the last sync's order, finds no place owed and puts the row where Tidal lists it. R-3051 holds a new release of it to the record's place and leaves the same release as it was: held the same way, a new track put first on Tidal beside it ended second.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t3` withdrawn and synced, then listed last with no title. The sync left rekordbox at 1, 2, 4, 3; with every track read it stays 1, 2, 3, 4. No track is lost.

**Closes when:** a track back at the end moves no row while nothing else on Tidal has moved, and one put on Tidal beside it keeps its place, driven through `sync pair`. An issue: an order in rekordbox is undone and the pair said synced.
