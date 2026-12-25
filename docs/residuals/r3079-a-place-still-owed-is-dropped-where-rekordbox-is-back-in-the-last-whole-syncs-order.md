---
title: After sync pairs that skipped a side, with rekordbox put back in the order of the last whole sync, a track Tidal lists with no title or artist loses the place both sides held it in, though the order kept says rekordbox's place for it is still owed
found: at the build of R-3079, #1896, 2026-12-25.
issue: yes
---

**The mechanism.** `_unread_followed` judges by the order kept since only where rekordbox's differs there from the last whole sync's. Where rekordbox was put back in that order, it compares the sides as the snapshot has them, which agree, so the track follows Tidal. What the kept order says is owed is read only to say a place is not. Tidal may by then stand where the sync's own write of the others left the track.

**Measured cost.** Driven on fakes through `sync pair` with no stop, so the same on `main`: a pair synced whole as 1, 4, 2, 3 with 4 served with no title; rekordbox put to 1, 3, 2, 4, Tidal to 1, 3, 4, 2, and a sync skipped Tidal; rekordbox put back to 1, 4, 2, 3 and a sync skipped rekordbox, which left Tidal at 1, 2, 3, 4 and said 4 is owed; rekordbox put to 4, 1, 3, 2, Tidal to 3, 2, 1, 4, and a sync skipped Tidal. Both sides ended 3, 2, 1, 4, with 4 last, where nobody had put it. Seen in one of 241 random scripts. No track is lost.

R-3070 names the same function and is another fault, a row replaced by one of the same recording.

**Closes when:** a row the kept order says is owed is held there too, driven through `sync pair`. An issue: a place a person gave a track is undone and the pair said synced.
