---
title: Once a stopped sync pair was finished, a sync that only moves tracks on Tidal, planned from an old list, leaves an order nobody made there, which the next sync brings into rekordbox
found: at the build of R-3123, #1948, 2026-12-26.
issue: no
---

**The mechanism.** R-3123 is this with a track added beside the moves, closed. The moves are sent by their place in the list the plan read, so over an old list they move other tracks than were meant, and the order Tidal then stands in is none known. With a track added, the write says that order is in doubt until a list holding that track shows another (`OrderLeft.may_stand`). With none added no list is known to be from after the moves by what is on it, so nothing is said. A list asked for six hours after the last move sent (R-3084) that shows none of the orders in doubt also ends one since R-3123 (`pair_write._may_stand`), and might end this one.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3123 and after. A pair synced as 1, 2, 3, 4; finished as 4, 3, 2, 1 after a stop; rekordbox put to 2, 3, 1, 4 and a sync that skipped rekordbox served 3, 2, 1, 4 throughout, so Tidal really stood 3, 4, 2, 1: the next syncs leave both sides so. Three others tried ended right: one where the moves left Tidal in an order it had stood in before, and two after a second stop, where they left it in the order that stop owed. No track is lost. It needs the old list at every reading of that sync, the one after its moves among them.

**Closes when:** the order such moves can have made of the one last kept for Tidal is not read as a person's, with something that ends that doubt, a time or a later reading; driven through `sync pair`. Ledger only, by METHOD's rule of 2026-12-27 on song order findings: a stopped and a skipped sync come before it.
