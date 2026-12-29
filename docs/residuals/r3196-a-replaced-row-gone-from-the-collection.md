---
title: A row put in for one that was itself put in for another goes where Tidal lists the track once either of the two it replaced has left the collection
found: at the build of R-3196, #1995, 2026-12-28.
issue: yes
---

**The mechanism.** The pair's record names the rows each track was read as (`pairs.Pair.matched`), and `pair_plan._put_in_before` reads the one gone from the playlist as the track only while the track's link stands and that row still carries the track's ISRC. The record does not say whether a match was certain when it was made. Where the row replaced last has left the collection too, nothing is left to check it by. Where the first has, the link is dead and the row put in last is linked anew. In both, the row the snapshot holds is read as no track and rekordbox's order as unchanged. R-3316 names the same record for which tracks a side held, where no sync began it.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced; then 8, of it too, put in for 9 at the front, with either 4 or 9 removed from the collection. The next sync, with no side skipped, put rekordbox to 1, 2, 3, 8. The same with either side skipped first. No track is lost. `test_with_the_first_gone_from_the_collection_since_it_is_as_it_was` and `test_nor_is_one_that_has_left_the_collection` pin it.

**Closes when:** the pair's record says which of its matches were certain when made, the gone row is read as its track by that with either of the two gone from the collection, driven through `sync pair`, and what R-3112 says of a file merely imported again after a skipped sync is kept or decided. An issue: an ordinary sync undoes an order a person made in rekordbox and says the pair synced.
