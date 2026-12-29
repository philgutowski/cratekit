---
title: Where Tidal withdrew three tracks, one of them first missed by a sync that skipped a side, a row R-3099 kept in rekordbox's place goes where Tidal lists it once all are back
found: at the merge review of R-3151, #1977, 2026-12-29.
issue: no
---

**The mechanism.** No row is held where Tidal lists a track the last whole sync had and the skipped sync did not see (`pair_plan._held_since`). One that whole sync itself kept off as withdrawn does not count, but it does once a row held is one a skipped sync was first to miss, since two of them back the other way about would otherwise change places. A third row, which has nothing to do with that one, is then let go too.

**Measured cost.** Driven on fakes through `sync pair`. MADE BY R-3151, not the same on `main`: a pair synced as 1, 2, 3, 4, `t3` and `t4` withdrawn and synced, `t3` back with no title, one sync with Tidal skipped, `t2` withdrawn, another such sync, then `t2` and `t4` back last and every track read: both sides end 1, 3, 2, 4, where before R-3151 they ended 1, 2, 3, 4, as they do with no side skipped. Of 58 random histories with three tracks withdrawn 25 end differently: 15 right since R-3151 alone, 8 further from right, 3 of them right before it, and 2 neither. No track is lost.

R-3261 is the other way about in the same function: a row held where it should be let go.

**Closes when:** only the rows such a track could change places with are let go, driven through `sync pair`. Ledger only, by Phillip's rule of 2026-12-27: it takes skipped syncs, and no track, row or file can be lost.
