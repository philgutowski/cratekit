---
title: A sync pair, new or continued, planned from the list as it was before an add that landed and raised records the pair without that track and loses the order owed
found: a fuzz of the stopped write at the build of R-3011, #1828, 2026-12-23.
issue: yes
---

**The mechanism.** Where a write's only add request raises, nothing is kept but the order
owed, begun from the list as it was before the write. If the account then serves that
same list with a count that agrees, `pair_held.Left` cannot doubt it, since an add that did
not land leaves exactly it. The new sync asks for the add again, the provider names nothing
because it holds the track, and the read back, as old and as long as its count, reads the
track as refused. The order then has nothing to move, so the pair is recorded as synced
without the track, and that snapshot passes the order R-3011 kept.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3011. Three tracks
in the order 1, 3, 2 in rekordbox, 3 newly added; the add landed and raised, then one sync
was served the old list and said the pair synced with nothing to write. The next sync, served
right, put rekordbox back to 1, 2, 3. No track is lost. It needs the failure and then an old
list under an old count, for one sync.

**Closes when:** a track asked for again after its add raised, which the provider's answer does
not name, is left not known rather than refused while the stopped write is under six hours
old, driven through `sync pair`. An issue: the pair is said to be synced and the order a
person made is undone.
