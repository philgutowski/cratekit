---
title: A track whose own add to a sync pair landed and raised, taken off in rekordbox, still comes back where the next sync is served the list from before that add
found: at the build of R-3026, #1842, 2026-12-24.
issue: yes
---

**The mechanism.** R-3026 reads such a track as the stopped write's own while the pair has no
later snapshot. Where the next sync is served the list from before the add, under its old count,
both sides read alike without the track, so there is nothing to write and the pair is recorded as
synced. That snapshot ends what the stopped write said, and the sync after it, served right, reads
the track on Tidal in no base and so as a person's addition. R-3021's doubt does not hold the pair,
since it is asked only of a track an add was refused for, and here no add is asked.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3026. Order 1, 3, 2 made
in rekordbox with 3 newly added, the add landed and raised, 3 taken off in rekordbox, then one sync
served the old list: it said the pair synced, and the next put 3 back in rekordbox. Taken off once
more it stays off. It needs the failure, the removal and then an old list under an old count.

**Closes when:** a pair with such a track, under six hours after its write, is not recorded as
synced from a list that lacks it, or what the write said outlives a snapshot taken without it,
driven through `sync pair`. An issue: a removal a person made is undone and the pair said synced.
