---
title: A row put in for one that was itself put in for another, that first one gone from the collection since the last sync, goes where Tidal lists the track
found: at the build of R-3196, #1995, 2026-12-28.
issue: yes
---

**The mechanism.** The snapshot says which row each track was matched to where its link names another still in the collection (`pairs.Pair.put_in`), and the plan reads that row as the track only while the link stands. Where the first row has left the collection too, the link is dead and the row put in last is linked anew, so the one the snapshot holds is read as no track and rekordbox's order as unchanged. R-3196 is of a first row left there, so this one was left as it was.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced; 4 removed from the collection and 8, of it too, put in for 9 at the front. The next sync, with no side skipped, put rekordbox to 1, 2, 3, 8. The same with either side skipped first. No track is lost. `test_with_the_first_gone_from_the_collection_since_it_is_as_it_was` pins it.

**Closes when:** the gone row is read as the track the snapshot matched it to with the first row gone as well, driven through `sync pair`, and what R-3112 says of a file merely imported again after a skipped sync is kept or decided. An issue: an ordinary sync undoes an order a person made in rekordbox and says the pair synced.
