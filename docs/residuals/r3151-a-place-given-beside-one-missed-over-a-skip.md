---
title: The place a person gave in rekordbox to a track Tidal lists with no title is lost where a sync that skipped a side first missed another track Tidal withdrew, back last since
found: at the merge review of R-3151, #1977, 2026-12-29.
issue: no
---

**The mechanism.** Such a place is held after a skipped sync only where nobody moved anything on Tidal since the last whole sync (R-3114, `pair_plan._moved_since_whole`). A withdrawn track back last stands elsewhere than that sync left it, and there it reads as a person's move, though the skipped sync said the service withdrew it (R-3151).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t4` served with no title, 4 put second in rekordbox and synced, `t3` withdrawn, one sync with a side skipped, `t3` back last, every track read: both sides end 1, 2, 4, 3. With no side skipped they end 1, 4, 2, 3. In 14 of 300 random histories of that family the place is lost, 8 of them the same without R-3151. No track is lost.

**Closes when:** a track a skipped sync says the service withdrew counts as no move there, driven through `sync pair`. Ledger only, by Phillip's rule of 2026-12-27: it takes a skipped sync and a track with no title, and no track, row or file can be lost.
