---
title: Where two syncs in a row each add a track to Tidal over an old list after a stopped sync pair was finished, Tidal's own order still undoes one made in rekordbox
found: at the build of R-3086, #1904, 2026-12-25.
issue: yes
---

**The mechanism.** A sync that finishes a stopped order and only adds a track says beside the list it was answered with the order last kept for Tidal, the track last in it (`pair_write._added_over`). That list's order is the one it keeps, since it may be the true one. So at a second such sync the order last kept is the first one's old list, and the order Tidal really holds, both tracks last in it, is said nowhere: two readings make it a person's.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3086 and after. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1, the sync stopped at its first move and a sync that skipped rekordbox finished it; rekordbox put to 2, 1, 3, 4, 5 with 5 new, one sync that skipped rekordbox served 2, 1, 3, 4 until its add landed; then 6 added last, a second served 2, 1, 3, 4, 5: the next two syncs leave both sides 4, 3, 2, 1, 5, 6. No track is lost. It needs an old list at every offset at both syncs.

**Closes when:** the orders Tidal may stand in are kept apart from those it is known to have stood in, and each add with no move sent adds its tracks to all of them; driven through `sync pair`, with an order Tidal stood in before a right add still a person's once put back. An issue: an order made in rekordbox is undone and the pair said synced.
