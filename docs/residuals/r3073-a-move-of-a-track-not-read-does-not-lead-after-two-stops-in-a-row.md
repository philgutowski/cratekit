---
title: After two stopped sync pairs in a row with no skipped sync before them, a move made on Tidal of a track Tidal named at neither does not lead once the track reads
found: at the build of R-3073, #1891, 2026-12-25.
issue: yes
---

**The mechanism.** R-3073 reads what a stop kept of a track it could not read only where it is the one stop since the snapshot (`_unseen_at_lone_stop`). As built, what a second stop kept could be the first one's own moves, and a track nobody touched then led over the last order made in rekordbox. R-3060 landed since and keeps no such move as a person's (`pair_write._unseen`), so the limit may now be more than is needed. It was kept at the merge, since what lifting it writes on both sides had no review.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3073: a pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal; rekordbox put to 1, 3, 2, 4 and that sync stopped at its first move, the next left the pair out; rekordbox put to 2, 1, 3, 4 and that sync stopped before a move; rekordbox put to 1, 4, 3, 2 and 4 read again: both sides end 1, 4, 3, 2, and the move made on Tidal is undone. No track is lost.

**With the limit lifted, on the code with R-3060 merged in.** 130 random histories of two or three stops with nobody touching Tidal: none ends differently. 240 with a move made there, some with more after: 27 more end in the stopped order with the moved track in it; in the few where Tidal was reordered again after a stop, whether it should was not judged. The history above still ends 1, 4, 3, 2, since the first stop's move put 3 before 4 again and the second kept 4 as not moved.

**Closes when:** a move made on Tidal of a track two stops in a row could not read leads once it reads, the history above among them, `_unseen_at_lone_stop` no longer asking for the one stop, driven through `sync pair`. Beside R-3074, #1892. An issue: an order a person made on Tidal is undone and the pair said synced.
