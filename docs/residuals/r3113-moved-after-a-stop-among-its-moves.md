---
title: A row put in for another of its recording left in the collection, moved in rekordbox after a sync pair stopped among the moves it sent to Tidal, goes back where it was
found: at the review of R-3113, #1931, 2026-12-26.
issue: yes
---

**The mechanism.** What a stopped write says rekordbox held is read by the links (`as_key` in `pair_plan.plan_pair`, `ordered.rekordbox`), and the link of such a track names the row it replaced, so the move is read as no change of rekordbox's order and the stopped order, which Tidal's led, is finished over it. R-3113 reads the row as its track only where no stopped write waits (`_put_in_for`).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced. Tidal put to 2, 1, 3, 4 and 5 put second in rekordbox, the sync stopped at its first move, which landed, then 9 moved to the front. Two syncs on both sides hold 2, 1, 5, 3, 4. For a row never replaced the move stands. `test_moved_after_a_sync_stopped_among_its_moves_it_goes_back_as_it_did` pins it. No track is lost.

**Closes when:** the order a stopped write says rekordbox held is read as R-3113 reads the snapshot's, driven through `sync pair` with a stop led by each side. An issue: an order a person made in rekordbox is undone and the pair said synced.
