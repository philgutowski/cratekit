---
title: A track taken off Tidal comes back once where a file was put in for another of its recording before that, and the only syncs since read a short Tidal list, or got no answer on whether Tidal offers the track
found: at the build and the review of R-3395, #2114, 2026-12-30.
issue: no
---

**The mechanism.** A sync whose list is short of Tidal's count, or that got no answer on the offer, cannot say when or whether a person took a track off, so it names no file standing beside it as seen (`pair_write._perhaps_put_in_since`). A file put in just before the track came off then reads as one put in after. It does too where the short list only left the track out while it was there, or Tidal lists it again after, and it is taken off with no sync between that listed it. It is the limit R-3354 and R-3396 have, and what R-3388 says of a sync over a short list that had nothing to write.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put in for 3; `t3` taken off Tidal; 5 added; a sync over a short list, whole or with either side skipped, or one that skipped a side with no answer. The next whole sync puts `t3` back there beside 9, where before R-3395 it took 9 out. With no sync between, or one that skipped a side and could say, `t3` came back so before too. The gate shows the addition, and taken off once more it stays off. With a sync between that lists `t3` it stays off at once. `test_one_put_in_just_before_its_track_went_brings_it_back_once` pins them. In the review's 2,150 random histories on each tree it was the one way the change ended worse, 11 times.

**Closes when:** Tidal says when a track was taken off, or which tracks a short list left out. Ledger only: such a sync has to come first, and it undoes a removal once with no track or file lost.
