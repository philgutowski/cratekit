---
title: After a restore, a twin moved in the playlist tree between the backup and its rename keeps the name the backup gave it
found: at the build of R-3336, #2084, 2026-12-30.
issue: no
---

**The mechanism.** A rename keeps the twin's row as it stood just before it and just after (`Pair.given`): the name, the number and the time stamped on the row. A row changed after the backup and before the rename, as when the twin is dragged to another place in its folder, has other stamps than the one the backup brings back, so `pair_rename._brought_back` cannot tell that row from one a person named, and the name stands as before R-3336.

**Measured cost.** The rule driven on fakes, a row whose stamps differ standing with its name. What rekordbox itself stamps on a row dragged in the tree, or on those it passes, was not measured. The twin keeps a name of its Tidal playlist's from before, said once by `sync-pair-name-kept`, until it is given the Tidal name by hand. No track is touched.

**Closes when:** a sync that finds a twin still under its recorded name keeps the row's state then too. Ledger only: the cost is one name, and the message, that it is not the one the account last gave, is true.
