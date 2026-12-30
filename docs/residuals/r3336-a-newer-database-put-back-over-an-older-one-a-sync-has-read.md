---
title: A newer database put back after a sync has read an older one keeps a twin's name where its row was changed since its rename
found: at the last reading of the review of R-3336, #2084, 2026-12-30.
issue: no
---

**The mechanism.** The first plan after an older database is put back records the name it brought back in place of the later one the pair held (`Pair.name_state`). When the later database then comes back, its twin is read as Cratekit's only by a row kept at its rename, so one changed since, or whose rename landed in a command that failed before it was kept, is a doubt and its name stands. Before R-3336 the first of these followed, since the pair had been left with the later name.

**Measured cost.** Driven on fakes: an older copy, a rename, the row's number moved on by hand in the table, a newer copy, the older one put back and `sync pair` run to its gate, the newer one put back and the Tidal playlist renamed. The twin keeps its name, said once with the way out. With no plan between the two it follows. No track is touched, and what rekordbox itself stamps on the row was not measured.

**Closes when:** a sync that finds a twin under its recorded name keeps the row's state then, as for a twin moved between the backup and its rename. Ledger only: two restores in the wrong order and a changed row, for one name that is said.
