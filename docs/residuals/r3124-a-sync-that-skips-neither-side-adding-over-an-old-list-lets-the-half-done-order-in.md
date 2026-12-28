---
title: After a sync pair stopped among its moves a second time, a sync that skips neither side and adds a track over an old list records that list as synced, and the half done order then goes into rekordbox
found: at the review of R-3124, #1949, 2026-12-26.
issue: no
---

**The mechanism.** R-3086 and R-3124 say which orders Tidal may stand in on what a sync that skipped a side keeps (`pairs.OrderLeft`). One that skipped neither records a snapshot instead, which ends the stop and lets go of all of it. An add moves nothing and is answered over the list the plan read, so where that was an old one the snapshot holds an order Tidal does not stand in, and the half done order, the new track last, reads as a person's at the next sync. R-3085 is a list in the order the stop was moving to, with nothing added.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3124 and after. A pair synced as 1, 2, 3, 4, a first stop, and a second that left Tidal 4, 2, 1, 3; rekordbox put to 3, 2, 1, 4 with 5 new, last, and a sync that skipped neither side served 3, 2, 1, 4 until its add landed, with no sync that skipped Tidal before it or two: the next syncs leave both sides 4, 2, 1, 3, 5. No track is lost.

**Closes when:** a sync that finishes a stopped order and only adds over a list that may be old records no snapshot from it, or keeps beside the snapshot the orders Tidal may stand in; driven through `sync pair`, with an order made on Tidal once a list shows the add still leading. Ledger only, by METHOD's rule of 2026-12-27 on song order findings: it takes a stopped sync first and no track is lost.
