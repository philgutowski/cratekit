---
title: In a pair whose Tidal order is never written, a row put in for one left in the collection and moved in rekordbox goes back after a sync that skipped a side or could not read a track moved since
found: at the review of R-3113, #1931, 2026-12-26.
issue: yes
---

**The mechanism.** R-3113 reads such a row as its track in the last order only where that sync wrote both sides and left no track that did not read standing apart (`put_in` in `pair_plan.plan_pair`), since there the sides may stand apart by a Tidal order never taken, which reading it would undo. With either doubt its move is read as nobody's, as before R-3113.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair outside GIG READY synced as 1, 2, 3; 9, of 3's recording, put in for 3 with 3 left in the collection, and synced; 9 moved to the front and a sync with either side skipped. The next put rekordbox back to 1, 2, 9. `test_moved_there_beside_a_skipped_side_it_goes_back_as_it_did` pins it. No track is lost.

**Closes when:** such a pair keeps which side led the order it left, so the doubt is gone, and the condition is dropped. The same record closes the entry beside this one on a Tidal order never taken. An issue: an order a person made in rekordbox is undone and the pair said synced.
