---
title: A row put in for another of its recording left in the collection goes back where it was when it is moved in rekordbox
found: at the build of R-3070, #1883, 2026-12-25.
issue: yes
---

**The mechanism.** The link of a track names the row that was replaced while that one stays in the collection, so the snapshot's own row is read as no track (`pair_plan.plan_pair`, `as_key`), and a move of it in rekordbox as no change of rekordbox's order. R-3070 keeps the place of a track that does not read, by what the last whole sync says was owed it; one that reads is as it was.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`, every track reading: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced; 9 moved to the front in rekordbox. The next sync put rekordbox back to 1, 2, 3, 9. With 4 itself moved there, both sides take 4, 1, 2, 3. The same in a pair outside GIG READY. No track is lost.

**Closes when:** a row in the playlist now and at the snapshot is read there as the track it is matched to now, for the order alone, never where the linked row stood beside it or has several releases. Built and driven at R-3070 and taken out as wider than its card. An issue: an order a person made in rekordbox is undone and the pair said synced.
