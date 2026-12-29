---
title: While a stopped sync pair waits over a list without a track added since, moving that track on Tidal to an order its moves passed through is undone or leaves the pair out
found: at the review of R-3143, #1969, 2026-12-27.
issue: no
---

**The mechanism.** R-3144 with a list that lacks the added track. The sync that read such a list used to record it, so any order made on Tidal after it led. Now it waits and the stop still stands, and an order the stop's own moves passed through is read as those moves half done (`pair_plan._pending`, `pair_plan._moved_since_stop`), which nothing in it tells from a person's.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1, then as 1, 2, 3, 4; rekordbox put to 5, 4, 3, 2, 1 with 5 new; the sync stopped; one sync served 4, 3, 2, 1; 5 then moved on Tidal to 4, 3, 2, 1, 5. Stopped at its first move, both sides end 5, 4, 3, 2, 1. Stopped at its last, the pair is left out and says so, rekordbox right. Before R-3143 both ended in the person's order. With no sync between the stop and the move, both ended as now before R-3143 too. Tidal put back to 1, 2, 3, 4, 5, the order those moves began from, leaves the pair out the same way. Any other place for 5 leads, where Tidal gives it a title. With none, 14 of the 16 shapes driven at the review undo the move, where before R-3143 the old list, recorded, let all 16 stand; with no old list served all 16 are undone, before and after.

The same for a track a second stop added, whose place the first stop's moves do not name. Synced and stopped as above at the last move, then rekordbox put to 5, 4, 3, 2, 1, 6 with 6 new and stopped at that add; one sync served 4, 3, 2, 1; 6 then moved on Tidal to the front or to second: both sides end 5, 4, 3, 2, 1, 6, 4 of 4. Before R-3143 the person's order led, after a sync that took 5 out of rekordbox and sent 6 to Tidal again. With a sync that read Tidal as it stood in place of the old list, it leads before and after; with no sync between, it is undone before and after.

**Closes when:** with R-3144 and R-3087. Ledger only: it takes a stop, an old list or the track taken off, and an order that is one of the stop's own.
