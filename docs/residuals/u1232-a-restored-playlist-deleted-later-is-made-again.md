---
title: A playlist the rotation removed, put back by a restore and then deleted by the person, is made again by the next landing
found: at the review of #2014, U1232, 2026-12-29.
issue: no
---

**The mechanism.** The rotation's session record names each playlist it removed,
and `inbox_join.removals` reads it as Cratekit's own removal for good. A restore
of an older library puts the playlist back and leaves that record standing, so
when the person deletes it afterwards the deletion still reads as Cratekit's.
A merge's record has read so since U1217.

**Measured cost.** Driven with the restore imitated by SQL and its session
record, not through the verb: the next landing that brings the account playlist
a track makes one INBOX playlist the person had deleted. Nothing is lost.

**Closes when:** a removal older than a later recovery is read as Cratekit's
only while the row has not been marked removed since. Ledger only.

R-3302 is about the same reader, `inbox_join.removals`, and a different case: a record it cannot read.
