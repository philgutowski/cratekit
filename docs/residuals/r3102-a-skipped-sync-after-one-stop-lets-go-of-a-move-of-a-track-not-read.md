---
title: Where one sync pair stops among its moves and the next skips a side, a move made on Tidal before both of a track Tidal did not name does not lead once the track reads
found: at the build of R-3102, #1918, 2026-12-27.
issue: no
---

**The mechanism.** A stop keeps which tracks it could not read had been moved. Where its own move then puts another track past one of them again, a sync that skips a side reads that track as put back, and keeps nothing of it (`pair_write._unseen`). R-3102 has a second stop keep it, the whole list standing as the first one's moves can have left it, and leaves a skipped side as it was, since its card held one stop out of scope.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal; rekordbox put to 1, 3, 2, 4 and that sync, one from before R-3054, stopped at its first move; the next sync skips either side, rekordbox put to 2, 1, 3, 4 before it or not; rekordbox put to 1, 4, 3, 2 and 4 read again: both sides end 1, 4, 3, 2 in all four, and the move made on Tidal is undone. With what R-3102 has a stop do done at a skipped side too, all four ended with that move leading. No track is lost.

**Closes when:** a sync that skips a side after one stop alone keeps such a move, as a second stop does, and one of a track nobody moved still leads nothing, driven through `sync pair`. R-3135 is another way such a move is let go of: others moved past it by the person. Ledger only, by METHOD's rule on song order findings: a stopped and a skipped sync and a track with no title come before it, and no track is lost.
