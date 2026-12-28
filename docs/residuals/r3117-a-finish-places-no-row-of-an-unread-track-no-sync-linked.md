---
title: Where a sync pair that skipped rekordbox stopped with Tidal's order leading, a track added on both sides that Tidal lists with no title or artist keeps rekordbox's place at the finish, and Tidal's order is undone once it reads
found: at the merge of R-3117 with R-3082, #1937, 2026-12-26, driven again on 2026-12-28.
issue: no
---

**The mechanism.** R-3051 places a row no past sync linked where Tidal's order leads, and R-3052 has the finish of a stopped order place each row where that order has it (`pair_plan._finish_followed`). The finish asks only for rows a past sync linked, so a row matched since stays behind the row before it in rekordbox. R-3107 is the same loss for a linked row beside one that follows, and R-3121 meets the same finish by another way, a linked track moved on Tidal after the stop.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` before R-3117: a pair synced as 1, 2, 3, 4; 5 added on both sides and served with no title, 6 added in rekordbox, rekordbox at 1, 2, 3, 5, 6, 4 and Tidal at 5, 4, 3, 2, 1; a sync that skipped rekordbox stopped after its add. The next sync left rekordbox at 6, 4, 3, 5, 2, 1, and with 5 read the one after put Tidal there too. With no stop, or with 5 read all along, both sides end 5, 6, 4, 3, 2, 1. No track is lost.

**Closes when:** the finish of a stopped order Tidal's order led places a row no past sync linked, of a certain match, where that order has its track, driven through `sync pair`. Ledger only, by the bar for song order after a stopped sync: no track is lost.
