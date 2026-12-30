---
title: A second copy of a row a person adds in rekordbox after its track was taken off Tidal is taken out with the first, while the first still stands there
found: at the build of R-3354, #2089, 2026-12-30.
issue: yes
---

**The mechanism.** `pair_plan._another_put_in` and the reading beside it take a row for a person's addition only where none of its track's memberships is one the last whole sync held, so that a track held twice that lost a copy is not read as put back. A second copy added since stands beside the first, which is that sync's, so it says nothing.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3354, with no side skipped and nothing stopped: a pair synced as 1, 2, 3, 4; `t3` taken off Tidal by a person, row 3 still in rekordbox, then 3 added to the playlist once more. The next sync takes both copies out, and neither playlist has the track. The gate shows the removal, and the file is left alone. With the first copy taken out before the second is added, both sides keep it.

**Closes when:** a copy added since the last whole sync counts as the addition it is, though another still stands, and a track that lost one of two copies still counts as none. An issue: a track a person put in leaves both playlists.
