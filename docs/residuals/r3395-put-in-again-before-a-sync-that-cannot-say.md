---
title: A file put in for another of its recording and seen by a sync, then put in again after their track was taken off Tidal, is taken out where the next sync read a short Tidal list, or skipped a side with no answer on whether Tidal offers the track
found: while building R-3395, #2114, 2026-12-30.
issue: yes
---

**The mechanism.** The first sync names the file as the track's (`pairs.Pair.matched`), and a row the record names stays named. The second cannot say a person took the track off, so its merge reads no addition, and it keeps the file's new membership (`Pair.stood`) as one seen. `pair_plan._another_put_in` then reads the file as standing before the track went. R-3397 is the same for a file beside the first.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3395: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put in for 3; a sync that skipped rekordbox; `t3` taken off Tidal; 9 taken out and put in again; 5 added; a sync over a short list, whole or with Tidal skipped, or one that skipped Tidal and got no answer on the offer. The next whole sync takes 9 out, and neither playlist has the track; its file and its row in the collection stay. Where the second sync knows a person took the track off, 9 stays, and so it does put in beside 3.

**Closes when:** a sync that cannot say who took the track off does not keep as seen the membership of a file the record already shows was put in again. An issue, since the track is left on neither playlist.
