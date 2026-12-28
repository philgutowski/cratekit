---
title: Where the row a track's link still names is taken out of the collection while a sync pair plan waits at its gate, and a track with no title or artist is moved on Tidal, the write is refused though a new plan would write the same
found: at the join of R-3113 with R-3111, #1931, 2026-12-28.
issue: no
---

**The mechanism.** The check before the write asks who would lead a new plan with the links and matches the waiting plan had (`pair_model.UnreadMove`). With the row the link names gone from the collection, a new plan reads the link no more and the row put in as its track in every order, which can have rekordbox lead where the check says Tidal would.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced; 1 served with no title, rekordbox put to 1, 3, 9, 2 and rekordbox skipped, then put to 9, 1, 3, 2. With the plan at its gate 4 was removed from the collection and Tidal put from 1, 3, 4, 2 to 3, 1, 4, 2: the write is refused as stale, nothing written, and the next run makes it. 6 of 393 states driven with a row or another sync changing at the gate, all of this kind.

**Closes when:** a row a plan's link names that is gone by the check has the plan made again rather than judged, driven through `sync pair`. Ledger only, by the board bar: it needs a track with no title or artist, and costs one more run.
