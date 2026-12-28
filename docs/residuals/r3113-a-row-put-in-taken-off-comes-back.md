---
title: A row put in for another of its recording left in the collection, taken out of rekordbox or its track off Tidal, comes back at the next sync
found: at the build of R-3113, #1931, 2026-12-26.
issue: yes
---

**The mechanism.** The link of the track names the row that was replaced for as long as the collection holds it, so the snapshot's own row is read as no track in what rekordbox held (`Base.rekordbox`, keyed by `as_key` in `pair_plan.plan_pair`). The track then reads as one rekordbox never had. Taken out there, it is new on Tidal and brought back; taken off Tidal, it is new in rekordbox and put back. R-3113 reads the row as its track for who changed the order alone, never for which tracks a side held, which its card put out of scope.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced. 9 taken out of the rekordbox playlist: the next sync put 4, the row that had been replaced, in its place. 4 taken off Tidal instead: the next put it back there. For a row never replaced both sides end 1, 2, 3. No track is lost. `test_a_row_taken_out_of_rekordbox_brings_the_one_left_back_as_it_did` and `test_a_row_of_a_track_taken_off_tidal_puts_it_back_where_rekordbox_moved_it` pin today's ends.

**Closes when:** a removal of such a row on either side is taken as one for a row never replaced, driven through `sync pair`, and one whose match is not certain is still never read as a removal. An issue: a track a person took off comes back, and the pair is said synced.
