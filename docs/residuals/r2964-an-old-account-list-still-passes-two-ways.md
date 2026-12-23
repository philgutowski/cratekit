---
title: An old account list is still planned from where the read from its second track is as old and more than its first track differs, or more than six hours after the pair's last sync
found: while building R-2964, #1781, 2026-12-23.
issue: no
---

**The mechanism.** R-2964 holds a pair for six hours after its sync where the
listing is what that sync left but for its first track. Two shapes it named still
pass. Where more than the first track differs, `listing.start_is_stale` asks one
read from offset 1 or later, and one as old as the read from the start agrees with
it. And past `LATELY` nothing is asked or held; the longest old read measured was
two hours. No version tag is compared, since A297 (#1748) has not read one.

**Measured cost.** Neither was driven in this unit. The next sync would undo the
last one on the rekordbox side, as R-2964's own sequence did, with the change on
the gate. Neither was seen live.

**What the hold costs instead.** Driven: a person's own swap of the first track
on the account within six hours of a sync waits until they are over, and so does
a first track the service relinked. The message says so.

**Closes when:** A297's readings show whether an old read carries another version
tag than the playlist's current one. If it does, comparing the tags tells both,
and lets a person's own swap of the first track sync at once. Ledger only until
then: nothing in the container can settle it.
