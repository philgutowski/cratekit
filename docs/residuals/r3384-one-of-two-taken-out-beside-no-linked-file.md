---
title: With the file a pair's link names out of the playlist and two others of the recording in it, the track taken off Tidal comes back where one of the two is taken out before the next sync, or the record names no rows, or the linked file has another release too
found: at the review of R-3384, #2106, 2026-12-30.
issue: no
---

**The mechanism.** The last whole sync's snapshot has each of the two as a row of no track, since the link names the file that is out. `pair_plan._beside_no_linked` reads both as left where both still stand from that sync, the pair's record names them (`Pair.matched`), and the linked file has that one release. Otherwise the file still there is matched to the track, which reads as an addition.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3384: 9 and 8, of 3's recording, beside 3, synced; 3 taken out and synced; `t3` taken off Tidal and 9 out of rekordbox. The next sync puts `t3` back on Tidal for 8. Taken off once more, it stays off. With the rows taken from the record, as an older version leaves it, it comes back each time, until one of the two files is taken out.

**Closes when:** a file the last whole sync read as a track's is known as its row whichever file the link names. Ledger only: the gate shows the addition and no track or file is lost.
