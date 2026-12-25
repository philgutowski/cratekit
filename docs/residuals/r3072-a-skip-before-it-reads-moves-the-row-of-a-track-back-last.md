---
title: A track Tidal withdrew that is back at the end of the playlist with no title or artist moves its row to the end in rekordbox where a sync skips a side and the track reads at the next
found: at the review of R-3072, #1884, 2026-12-25.
issue: yes
---

**The mechanism.** A sync that skips a side keeps the order each stood in and which side led (R-3038). While the track does not read neither side's order reads as changed, so Tidal leads by default, and that is kept as if Tidal's order were owed to rekordbox. Once the track reads, Tidal stands as that sync kept it, so its order leads again and the row goes to the end. With no side skipped rekordbox's order leads there, since the two sides then stand apart at the snapshot.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t3` withdrawn and synced, then back last with no title and either side skipped. That sync left rekordbox at 1, 2, 3, 4, and with the track read the next left both at 1, 2, 4, 3. No track is lost.

**Closes when:** a sync that holds such a row and skips a side keeps rekordbox's place as the one owed, driven through `sync pair` with the track read at the next. An issue: an order in rekordbox is undone and the pair said synced.
