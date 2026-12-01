---
title: A swipe apply stopped between making Liked or Disliked and recording its id leaves a playlist that reads as a person's
found: at the build of #1168, U1003, 2026-12-01.
issue: no
---

**The mechanism.** `marks._add` makes the playlist inside the additions
commit, and its id reaches the answers store only once that commit has landed
(the witness calls `made` even when the commit then raises). A process killed
between the two leaves a live playlist named Liked or Disliked that the store
does not record: the next pass makes another, and the first, being nobody's
record, counts as a playlist of yours, so it keeps its rows from removal.

**Measured cost.** The review of round one forced the store's write to fail
after the commit (by patching it, so the producer is not driven): the pass
ends in an internal error, the Liked it made is never recorded, and a later
dislike of that row is kept with `kept_by` naming Liked, against the brief's
rule that neither playlist protects a track; the next pass makes another.
A process dying in the same window does the same. The cost leans safe, a row
kept rather than removed, and a duplicate playlist a person can delete.

**Closes when:** the playlist's id is recorded before its commit (an id chosen
first) or a pass adopts an unrecorded Cratekit playlist from its session
record. Ledger only.
