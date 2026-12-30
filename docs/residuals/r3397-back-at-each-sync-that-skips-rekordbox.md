---
title: A track a sync that skipped rekordbox put back beside a second copy of its file comes back at every such sync, until one of both sides has run
found: by the review of R-3397, #2113, 2026-12-30.
issue: no
---

**The mechanism.** A copy put in after its track was taken off Tidal is an addition, and a sync that skips rekordbox puts the track back for it. Nothing in the record says so: that sync read the track as gone, and the word that the copy went in after it (`pairs.Pair.stood_off`) is taken back only by a sync that finds the track listed. Taken off again before one does, it reads as it did the first time.

**Measured cost.** Driven on fakes through `sync pair`: 9 beside 3 at the last whole sync, `t3` taken off, 9 added once more, a sync that skipped Tidal and one that skipped rekordbox, which puts `t3` back; then `t3` taken off and a sync that skips rekordbox, three times. `t3` came back at each, and once more at the whole sync after the last removal; taken off after that it stayed off. A second copy of 3 itself ended so before R-3397 too, and 9's two copies were both taken out instead. A file put in again beside the first brings it back once only.

**Closes when:** a sync that puts a track on Tidal for a copy says so of the copy it did it for. Ledger only: it takes syncs that skip rekordbox in a row, and no track or file is lost.
