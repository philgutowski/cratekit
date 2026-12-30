---
title: A file put in again beside the first of its recording after their track was taken off Tidal is taken out where a sync that skipped a side saw it before the track went, and another after
found: at the review of R-3386, #2107, 2026-12-30.
issue: yes
---

**The mechanism.** The first of those syncs names the file as the track's (`pairs.Pair.matched`). The second names nothing for a track a person took off, but keeps the file's new membership (`Pair.stood`), so `pair_plan._another_put_in` finds one of those kept still standing, and reads the file as seen before the track went.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3386: a pair synced as 1, 2, 3, 4; 9, of 3's recording, added beside 3; a sync that skipped rekordbox; `t3` taken off Tidal; 9 taken out and put in again; a sync that skipped Tidal, which takes 3 out. The next whole sync takes 9 out, and neither playlist has the track; its file and its row in the collection stay. With either sync alone 9 stays. `test_one_put_in_again_beside_the_first_and_seen_again_after_goes_as_it_did` pins it.

**Closes when:** the second sync says which of the file's memberships stood while its track was on Tidal. Not keeping them was built three ways and taken out: where Tidal lists another release of the recording it brought back a track taken off. An issue, though two such syncs have to come between, since the track is left on neither playlist. One card carries it with the second copy of a file the track's link does not name.
