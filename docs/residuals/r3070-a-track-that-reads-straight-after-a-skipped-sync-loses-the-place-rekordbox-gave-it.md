---
title: Where a track Tidal lists with no title or artist reads at the sync straight after one that skipped a side, the place rekordbox gave it is undone
found: at the build of R-3070, #1883, 2026-12-25.
issue: yes
---

**The mechanism.** The order a sync that skipped a side keeps names the side that led it (`pairs.OrderLeft.leader`), and with neither side changed since, that side leads again (`pair_merge.merge`). A place rekordbox gave a track that does not read moves neither side's order among the tracks that do, so the account is said to have led, and once the track reads the account's order is put in rekordbox. After a whole sync the snapshot's sides disagree on it and rekordbox leads (R-1404); the kept order is not asked the same. With a whole sync between, the place stands. The row need not have been replaced, so this is not R-3070. R-3099 is the same mechanism where Tidal had withdrawn the track; here a person gave the place.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title, rekordbox put to 1, 4, 2, 3 and synced; 5 added on Tidal and either side skipped; with 4 read again the next sync put both sides to 1, 2, 3, 4, 5. No track is lost.

**Closes when:** a track that read since, owed its place in the order kept, makes rekordbox lead where neither side changed, driven through `sync pair` with R-3099's scenario beside this one, which one change may mend. An issue: an order a person made in rekordbox is undone and the pair said synced.
