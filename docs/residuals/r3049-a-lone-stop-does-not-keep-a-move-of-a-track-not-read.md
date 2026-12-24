---
title: Where a sync pair stops with no skipped sync before it, a move made on Tidal of a track it did not name does not lead once the track reads
found: at the build of R-3049, #1865, 2026-12-24.
issue: yes
---

**The mechanism.** R-3049 has a stopped order that a later sync finishes also read the move a skipped sync before it kept. With no such sync nothing is kept, and the stop's own record does not say that a track it could not read stood elsewhere than at the snapshot. A sync with nothing to write asks no gate, so it skips nothing and keeps nothing either, whatever was answered: this is R-3049's own measured sequence, where the only change was the move of the track not read.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal; rekordbox put to 1, 3, 2, 4, that sync stopped before a move; rekordbox put to 1, 4, 3, 2 and 4 read again: the next sync left both sides 1, 4, 3, 2, and the move made on Tidal was undone. No track is lost.

**Closes when:** a stop keeps, as a sync that skipped a side does, which tracks it could not read had been moved, and the sync that finishes its order reads it, driven through `sync pair`. It builds on R-3044, #1856, which keeps the order each stop leaves. An issue: an order a person made on Tidal is undone and the pair said synced.
