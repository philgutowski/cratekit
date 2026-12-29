---
title: Where a sync after a stopped sync pair added a track to Tidal and moved it over an old list, and the next sync is served that same list with the write in it, the order Tidal really holds still goes into rekordbox
found: at the review of R-3123, #1948, 2026-12-26.
issue: no
---

**The mechanism.** Which order such a write left Tidal in stays in doubt until a list holding the added track shows none of the orders in doubt. A list that is old but shows the write's own add and moves on it does just that, and reads as one from after it.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3123 and after. Finished as 4, 3, 2, 1; rekordbox put to 5, 2, 1, 3, 4 with 5 new and a sync that skipped rekordbox served 2, 1, 3, 4, so Tidal really stood 5, 4, 3, 2, 1; the next sync served 5, 2, 1, 3, 4 and the one after the true list: both sides end 5, 4, 3, 2, 1. No track is lost.

**Closes when:** the provider says which reading is from after a write, which nothing it serves does today. Ledger only: no list tells this from a right one, and it takes two old lists in a row that already show the write.
