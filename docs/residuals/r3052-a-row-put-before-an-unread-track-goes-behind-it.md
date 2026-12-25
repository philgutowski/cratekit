---
title: Where Tidal's order leads and a sync that skipped rekordbox added a row last on Tidal, the row a person put in rekordbox just before a track Tidal lists with no title or artist goes behind it on both sides
found: at the review of R-3052, #1868, 2026-12-24.
issue: yes
---

**The mechanism.** Tidal adds a track last, behind a track it lists last with no title, and a sync that reads no other order owed sends none, so nothing on Tidal says the row was put before it. R-3043 then places the unread track's row where Tidal lists it, ahead of the new one (`pair_plan`, where the merge is handed `listed_order`). R-3052 keeps such a row before it where a stopped order is finished, and nowhere else.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title and Tidal put to 4, 3, 2, 1, synced; 6 added in rekordbox between 2 and 1, rekordbox skipped, then a whole sync: both sides end 4, 3, 2, 1, 6. With every track read they end 4, 3, 2, 6, 1. No track is lost.

**Closes when:** a row put just before such a track in rekordbox since Tidal's order was taken stays before it, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.
