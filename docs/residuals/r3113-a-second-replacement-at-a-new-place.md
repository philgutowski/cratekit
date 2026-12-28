---
title: A row put in for one that was itself put in for another left in the collection, at a new place in rekordbox, goes where Tidal lists the track
found: at the review of R-3113, #1931, 2026-12-26.
issue: yes
---

**The mechanism.** The track's link names the first row for as long as the collection holds it, and the snapshot holds the second, which is gone from the playlist. The third is in no past order, and the second is read there as no track, so rekordbox's order is said unchanged (`_put_in_for` in `pair_plan`, which reads only rows in the playlist now). A first replacement put in at a new place is read as a move, since the link names the row it replaced. R-3112 is the same end after a skipped sync, with a row removed from the collection.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced; 8, of it too, put in for 9 at the front. The next sync put rekordbox to 1, 2, 3, 8. Put in for 4 at the front instead, 9 stays there. No track is lost.

**Closes when:** the row a track was last matched to is kept beside its link, so the gone row is known as that track's, driven through `sync pair`. An issue: an order a person made in rekordbox is undone and the pair said synced.
