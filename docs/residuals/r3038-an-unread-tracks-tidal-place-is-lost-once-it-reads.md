---
title: A sync pair that takes Tidal's order while one track there has no title or artist leaves that track where rekordbox had it, and once it reads both sides are put in rekordbox's order
found: at the fuzz of R-3038, #1849, 2026-12-24.
issue: yes
---

**The mechanism.** A track Tidal lists with no title or artist takes no part in the order brought into rekordbox, so its row stays after the row before it there. The sync records both sides whole all the same, since such a track does not hold the snapshot back (R-1264). Once it reads, the two orders differ and neither changed since the snapshot, so rekordbox leads, and the place the track had on Tidal is undone (`pair_merge.merge`, `pair_write._record`).

**Measured cost.** Driven on fakes through `sync pair` with no side skipped, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 and Tidal to 1, 4, 3, 2: the sync left rekordbox at 4, 3, 2, 1 and Tidal at 1, 4, 3, 2. With 1 read again the next put Tidal to 4, 3, 2, 1. No track is lost.

**Closes when:** an unread track with a row in the pair is placed in rekordbox where Tidal lists it when Tidal's order leads, or its place is kept as owed until it reads, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.
