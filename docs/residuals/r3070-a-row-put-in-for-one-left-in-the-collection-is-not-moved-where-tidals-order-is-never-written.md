---
title: In a pair whose Tidal order sync pair never writes, a row put in for another of its recording left in the collection goes back where it was when it is moved in rekordbox
found: at the build of R-3070, #1883, 2026-12-25.
issue: yes
---

**The mechanism.** The link of a track names the row that was replaced while that one stays in the collection, so the snapshot's own row is read as no track, and a move of it in rekordbox as no change of rekordbox's order (`pair_plan.plan_pair`, `order_keys`). R-3070 reads such a row as the track it is matched to now where the pair's Tidal order is written, which is all its card asks, and leaves the other pairs as they were.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`, every track reading: a pair outside GIG READY synced as 1, 2, 3; 9, of 3's recording, put in for 3 with 3 left in the collection, and synced; 9 moved to the front in rekordbox. The next sync put rekordbox back to 1, 2, 9. With 3 itself moved there, 3, 1, 2 stands. No track is lost.

**Closes when:** the same reading is taken for every pair past its first sync, driven through `sync pair` outside GIG READY. An issue: an order a person made in rekordbox is undone and the pair said synced.
