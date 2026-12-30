---
title: A file put in again after its track was taken off Tidal is still taken out by a sync that could not say who took it, where the pair has held another release of the recording
found: by the review of R-3406, #2120, 2026-12-30.
issue: yes
---

**The mechanism.** `pair_write._put_in_again_perhaps` leaves a file the pair's record, or the sync, reads as two tracks to end as before R-3406, since it may have been put in for the other. The record keeps the name of a release that has left both sides, so the file counts as of two tracks long after.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3406: 1, 2, 3, 4, 6, with `t3` and `t6` two releases of one recording; `t6` and 6 taken out, and two whole syncs; 9, of that recording, put in for 3 and 5 added, and a sync that skipped rekordbox; `t3` taken off Tidal, 9 taken out and put in again, 8 added; a whole sync over a short Tidal list. The next whole sync takes 9 out, and neither playlist has the track; its file and its row in the collection stay. The same with both releases taken off at once. Where the middle sync can say, or there is none, 9 stays and `t3` goes back on Tidal.

**Closes when:** a release on neither side, and that no sync since has read the file as, no longer makes it one of two tracks there. An issue, since the track is left on neither playlist, though it needs two releases and a short list or an untold offer.
