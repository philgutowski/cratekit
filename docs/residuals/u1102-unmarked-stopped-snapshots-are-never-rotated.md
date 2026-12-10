---
title: A database copy stopped before its marker leaves an unmarked dated folder no rotation ever deletes
found: at the review of #1463, U1102, 2026-12-10.
issue: no
---

**The mechanism.** The rotation deletes only snapshots whose one marker names
this library, so the dated folder a stopped copy leaves before its marker is
kept for ever, by the automatic rotation and by `crate backup prune` alike, and
nothing deletes on a stop by design. A restore's default walk reads the newest
`NEWEST_WALK` (8) snapshots for a marked one.

**Measured cost.** Not driven against a real remote: whether a killed `rclone
copy` leaves a folder at all depends on the backend. Remote space per stop, and
eight stopped copies in a row with no completed one between would make a
default restore refuse and ask for a named snapshot.

**Closes when:** the prune verb also offers unmarked folders older than thirty
days at its gate, or a stopped copy's folder is recorded by the run that made it
so the next completed backup can remove it. Ledger only.
