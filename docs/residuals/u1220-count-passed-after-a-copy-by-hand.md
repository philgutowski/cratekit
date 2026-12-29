---
title: A database copy put back by hand is read as the one last synced once it has counted past it
found: at the build of #2002, U1220, 2026-12-29.
issue: yes
---

**The mechanism.** A pair keeps the highest update count of the database it was remembered from, and a sync that finds the database counting fewer lets go of what the pair remembers of rekordbox. A copy put back by hand is therefore told only until rekordbox, or a verb that writes, has counted past that number. A small gap, one evening of rekordbox after a copy a day old, can close it before the next sync. A pair last synced before U1220 keeps no count, so a copy is never told for it. `crate restore run` is not affected, since it lets go by itself.

**Measured cost.** `test_a_record_with_no_count_reads_as_it_always_did` drives the record with no count, which reads as it did before U1220. The passed count was not driven. The cost is the one #2002 names: each track added since the copy reads as taken out of rekordbox and is planned off the Tidal playlist, shown at `sync.pair.account` and written if approved. The guide says to use `crate restore run`, and to read that gate's removals after a copy by hand.

**Closes when:** a sync can tell the two databases apart with no count to go by, such as by a membership the pair remembers that the database holds in no row at all, live or marked removed, once an attended check has read whether rekordbox marks a membership it takes off or deletes its row.
