---
title: A track taken off on Tidal, put back first there with the first track taken off, is still taken out of rekordbox over the list from between those edits
found: at the build of R-3093, #1907, 2026-12-25.
issue: no
---

**The mechanism.** What is left of R-3093. For six hours after a skipped sync's add the pair now waits, unless the list is under a hundred
tracks and shows one Tidal dates later. Past those hours, or beside such a track, a list without the add is taken as from after it,
which it is so far as Tidal serves no list older than six hours and its clock is under ten minutes ahead. It may still be from between two edits of a person's own, and it differs from the playlist in the first place alone,
which nothing can read (R-2964). While the gate waits it is the same: the check before the write is served the plan's own list.

**Measured cost.** Driven on fakes through `sync pair`, seven hours after the add, the same before R-3093: 6 taken off on Tidal, put back first there
and 1 taken off, then the list from before the last two edits served. 6 leaves the rekordbox playlist, listed at the gate as a
removal, and stays on Tidal; six hours on the next sync brings it back.

**Closes when:** R-2964's first place can be read. Ledger only: it takes three edits by hand on Tidal and an old list
between them, and the row comes back by itself.
