---
title: Where a sync pair stopped after one that skipped a side, a move made on Tidal before both of a track it did not name does not lead once the track reads
found: at the fuzz of R-3042, #1854, 2026-12-24.
issue: yes
---

**The mechanism.** R-3042 keeps, beside the order a skipped sync left, that a track Tidal did not name had been moved there. A later stop's own order is finished before that is read (`plan_pair`, where `stopped` is made from the stopped write alone), so who leads is told from what that stop left, which never knew of the move.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal, that sync's rekordbox side skipped; rekordbox put to 1, 3, 2, 4, that sync stopped before a move; rekordbox put to 1, 4, 3, 2 and 4 read again: the next sync left both sides 1, 4, 3, 2, and the move made on Tidal was undone. No track is lost.

**Closes when:** a stopped order a later sync finishes also reads what the skipped sync before it kept of a track not read, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.
