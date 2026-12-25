---
title: After two stopped sync pairs in a row with no skipped sync before them, a move made on Tidal of a track Tidal named at neither does not lead once the track reads
found: at the build of R-3073, #1891, 2026-12-25.
issue: yes
---

**The mechanism.** R-3073 reads what a stop kept of a track it could not read only where it is the one stop since the snapshot (`_unseen_at_lone_stop`). A second stop judges such a track against the order from before the first (`pair_write._unseen`, the orders the first one's moves can have left asked only after a sync that skipped a side), so what it kept can be the first one's own moves. Read all the same, a track nobody touched led over the last order made in rekordbox. R-3074 names the same condition for a skipped sync after a stop.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3073: a pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal; rekordbox put to 1, 3, 2, 4 and that sync stopped at its first move, the next left the pair out; rekordbox put to 2, 1, 3, 4 and that sync stopped before a move; rekordbox put to 1, 4, 3, 2 and 4 read again: both sides end 1, 4, 3, 2, and the move made on Tidal is undone. No track is lost.

**Closes when:** a stop after a stop judges a track it could not read where the first found it, and `_unseen_at_lone_stop` no longer asks for the one stop, driven through `sync pair`. It builds on R-3074, #1892. An issue: an order a person made on Tidal is undone and the pair said synced.
