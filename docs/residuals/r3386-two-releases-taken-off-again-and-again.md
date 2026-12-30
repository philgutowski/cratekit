---
title: Where a paired playlist holds or has held two releases of one recording, a track taken off Tidal comes back at every sync while another file of the recording stands
found: at the review of R-3386, #2107, 2026-12-30.
issue: yes
---

**The mechanism.** Read from the record and the code, and not proven by changing the rule. Both releases name each file of the recording as theirs in the pair's record (`pairs.Pair.matched`), and `pair_plan._stood_for` asks for one row named for one track. So no file is known as the one that stood for the release taken off, and the second file reads as an addition each time.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3386, with no side skipped and nothing stopped: a pair synced as 1, 2, 3, 4, 6, where `t3` and `t6` are two releases of one recording; `t3` taken off Tidal, 9, of that recording, added beside 3, and synced twice, which rightly keeps 9 and `t3`. `t3` is then taken off Tidal three times with two whole syncs after each, and is back each time. Taking 9 alone out brings 3 back in its place; only taking off both sides at once holds. The other release need not be listed still, nor a file be added: 7, of `t6`'s release, put in for 6, has the next sync take `t6` off, and `t3` taken off after comes back each time beside 7, which the record still names under both. With one release the first removal holds. #2106's branch, for R-3384, was driven at `c60153b58` and does the same. How often a playlist holds two releases of one recording is not measured.

**Closes when:** a track taken off Tidal stays off though another file of its recording stands, once a sync has seen that file beside it, whether another release is listed, was listed, or neither. An issue: ordinary syncs undo what a person removed, each time.
