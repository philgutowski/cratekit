---
title: With no stopped sync, putting Tidal back to the order before an add over a right list, the new track last, within six hours and ahead of the next sync is undone
found: at the build of R-3126, #1950, 2026-12-26.
issue: no
---

**The mechanism.** The price of R-3126, as R-3125 is R-3086's. Until a list that holds the new track is read and kept, Tidal in the order kept before the add, that track last, reads just as it does where the add was made over an old list and Tidal stood there all along. A sync with both sides skipped keeps nothing it read.

**Measured cost.** Driven on fakes through `sync pair`. Rekordbox put to 4, 3, 2, 1 and sent; Tidal and rekordbox both put to 2, 1, 3, 4 with 5 new in rekordbox; a sync that skipped rekordbox added 5; Tidal then put to 4, 3, 2, 1, 5 with no sync between: the next sync leaves both sides 2, 1, 3, 4, 5, where before R-3126 the order on Tidal led. With any sync between that skipped one side or none, or six hours on, it leads. Of 340 random histories 2 ended so and 45 undone before ended right.

The wait for a second reading keeps nothing either, so an order put on Tidal between the two, the very one the old list had, reads as Tidal unmoved, and one made in rekordbox before it leads. One of 110 random histories, driven beside `main` with R-3093, ended so.

**Closes when:** as R-3125, the write reads Tidal back once after such an add. Ledger only: it takes an order made on both sides and then put back on one, between two syncs.
