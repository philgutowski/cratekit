---
title: A track whose own add to a sync pair landed and raised, taken off in rekordbox before the next sync, comes back on both sides
found: at the build of R-3020, #1836, 2026-12-23.
issue: yes
---

**The mechanism.** A stopped write whose only add request raises says nothing of that track
landed, since it does not know (R-3011). Taken off in rekordbox before the next sync, the
track is on Tidal, in no base of the account's, and reads as added there by a person, so
the merge puts it back in rekordbox.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3011 and R-3020.
Order 1, 3, 2 made in rekordbox with 3 newly added, the add landed and raised, then 3 taken
off in rekordbox: the next sync left both sides 1, 3, 2. The same for a track added at a
second stop over an earlier one. Taken off once more after that sync, it stays off. An add
that did not land stays off at once. Taken off on Tidal instead it comes back too, which
nothing tells from an add that did not land.

**Closes when:** a track the stopped write asked for, held in rekordbox when it stopped, gone
from there now and on the account under a date no later than that write, is read as that
write's own and so as taken off. One with no date, or a later one, stays kept, since a person
may have added it. An issue: a removal a person made is undone and the pair said synced.
