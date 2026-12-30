---
title: Where two files of one recording stand in a paired playlist and their track is taken off Tidal, a second copy of the file its link does not name is taken out with it past a sync that skipped Tidal
found: at the review of R-3384, #2106, 2026-12-30.
issue: yes
---

**The mechanism.** Read from the code. The track is read as the file its link names, so a copy of the other one makes no call in that plan, and the sync that skips Tidal keeps the copy's membership as seen (`PairStore.saw_copies`) though its track was off already. `pair_plan._copies_added` then finds no copy unseen.

**Measured cost.** Driven on fakes through `sync pair`, and the same on `main` before R-3383, after it, and with R-3386: a pair synced as 1, 2, 3, 4; 9, of 3's recording, added beside 3 and synced twice, the link naming 3; `t3` taken off Tidal; 9 added once more; a sync that skipped Tidal, which takes 3 out. The next whole sync takes both copies of 9 out, and neither playlist has the track; the files and their rows in the collection stay. With no such sync, or one that skipped rekordbox, both copies stay and `t3` goes back. So it does with 3 added once more, since R-3383. R-3384's review read the same after an add that stopped, which was not driven here.

**Closes when:** a sync that keeps a membership says whether its track was on Tidal then, so a copy put in after is told from one before. An issue, though a sync that skipped Tidal has to come between, since the track is left on neither playlist. One card carries it with the file put in again beside the first and seen by two such syncs, which the same mark would cure.
