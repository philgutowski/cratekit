---
title: Where a person takes the row a sync that skipped rekordbox added last on Tidal off that playlist and adds it back, last again, or the service withdraws it and lists it again, the next sync Tidal's order leads puts it before the track it was put before in rekordbox
found: at the review of R-3133, #1956, 2026-12-27.
issue: no
---

**The mechanism.** The listing is the same before and after, so the row reads as standing where the add left it (`pair_plan._added_last`). Only the date Tidal gives the add could tell the two apart, and Tidal's clock may run ahead of this one's, so a date after the sync kept its order may be that sync's own add. R-3081 ends so for a track that does not read; R-3133 for one that reads again.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, rekordbox skipped; 1 reads again, 6 taken off Tidal and added back; a whole sync ends both sides 4, 3, 2, 6, 1, the place rekordbox has it in. Before R-3133 they ended 4, 3, 2, 1, 6. No track is lost, and no order either side showed is undone but the one the add made.

**Closes when:** an add a person made is told from a sync's own by something other than two clocks. Ledger only: both ends are an order a person made.
