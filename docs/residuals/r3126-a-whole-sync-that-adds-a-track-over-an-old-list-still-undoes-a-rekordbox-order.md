---
title: A sync pair that skips no side and adds a track to Tidal over an old list still has the next sync undo the order made in rekordbox
found: at the review of R-3126 beside what landed since, #1950, 2026-12-28.
issue: no
---

**The mechanism.** R-3126 keeps what stood before an add beside the order a sync keeps (`pairs.OrderLeft.before`), and a sync that skips no side keeps none: it moves the snapshot, so the old list with the new track last is recorded as both sides. The next right list reads as a person's order. With nothing added the same old list does the same, which R-3126's card put out of scope.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3126 and after. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1 and synced; rekordbox put to 2, 1, 3, 4, 5 with 5 new, and one sync served 2, 1, 3, 4 until its add landed: the next sync leaves both sides 4, 3, 2, 1, 5 and says it synced. No track is lost. It needs the old list at every offset, so that a second read agrees with it, in the very order rekordbox was put to: R-2975's cause, never seen live, and nothing in a container tells such a list from the current one.

**Closes when:** the snapshot of a sync that only added to Tidal says beside it what was recorded before, and a list in that order with the new track last is judged from it within the hours the provider may serve an old one, driven through `sync pair`. Ledger only: its input was never seen live, as R-2975 has it, and no track is lost.
