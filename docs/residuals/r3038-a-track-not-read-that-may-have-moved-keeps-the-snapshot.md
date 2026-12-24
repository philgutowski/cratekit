---
title: After a sync pair that skipped a side while a track Tidal did not name or list may have moved, an order a person made since is still judged against the snapshot
found: at review round two of R-3038, #1849, 2026-12-24.
issue: yes
---

**The mechanism.** A sync that skips a side keeps the order it left on each, and a track it could not read may stand on Tidal where a person put it, a move nobody took. Kept as it stands that move would never lead, so where an unread track changed sides with any other, or the tracks listed beside a withheld one were reordered, no order is kept and the pair is judged against its snapshot, as before R-3038 (`pair_write.order_left`). A pair with a track withheld for good can stay there.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 3 served with no title and moved first on Tidal, rekordbox put to 2, 1, 3, 4 and synced with rekordbox skipped, then to 4, 2, 1, 3 while 3 still does not read: the next sync puts rekordbox back to 2, 1, 3, 4 and leaves Tidal at 3, 2, 1, 4. No track is lost.

**Closes when:** the kept order says for each such track where it was last known to stand and whether it was moved since, so a move of it leads once it reads and an order made on the other side leads otherwise, driven through `sync pair`. An issue: the pair is said to be synced and the order a person made is undone.
