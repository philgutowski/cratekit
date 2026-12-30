---
title: A track taken off Tidal comes back once where a short list left it out while it was still there, a file having been put in for it before, and no sync since listed it
found: while building R-3395, #2114, 2026-12-30.
issue: no
---

**The mechanism.** A sync whose list is short of Tidal's count cannot tell a track that list left out from one a person took off, so it names no file standing beside it as seen (`pair_write._perhaps_put_in_since`). Taken off after that with no sync between that listed it, the track reads as gone before the file was put in. It is the limit R-3354 and R-3396 have, and what R-3388 says of a sync over a short list that had nothing to write.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put in for 3; 5 added; a sync, whole or with either side skipped, whose short list lacks `t3`; `t3` taken off Tidal. The next whole sync puts `t3` back there beside 9, where before R-3395 it took 9 out. The gate shows the addition, and taken off once more it stays off. With a sync between that lists `t3` it stays off at once. `test_one_seen_while_the_short_list_left_its_track_out_brings_it_back_once` pins both.

**Closes when:** Tidal says when a track was taken off, or which tracks a short list left out. Ledger only: a short list has to come first, and it undoes a removal once with no track or file lost.
