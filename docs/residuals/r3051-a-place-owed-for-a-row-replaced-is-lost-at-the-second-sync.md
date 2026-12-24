---
title: Where a track Tidal lists with no title or artist has its row replaced by another of the same recording, the place rekordbox gave it can be undone a sync later
found: at the build and review of R-3051, #1867, 2026-12-24.
issue: yes
---

**The mechanism.** A place rekordbox gave such a track is owed to Tidal until it reads, and is told from the snapshot, which names the row that held it (`_unread_followed`). R-3051 leaves a row matched since where it is while one the snapshot held is gone. Two ways past that are as they were: a sync that skips a side records the new row's link over the old one's and moves no snapshot, so at the next the row is one a past sync linked and nothing is owed for it; and a row put in while the old one stays in the collection, whose link still names the track. R-3053 is the opposite fault, a place Tidal gave kept from its row after a skipped side.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title, rekordbox put to 1, 4, 2, 3 and synced. Row 4 removed from the collection and imported again as 9 in the same place, with either side skipped at the next sync, the one after left rekordbox at 1, 2, 3, 9, and with 4 read again both sides stayed so. With 9 put in place of 4 and 4 left in the collection, the first sync kept the place and the second left 1, 2, 3, 9. No track is lost.

**Closes when:** the place stands in both, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.
