---
title: After a sync pair stopped among its moves a second time, two syncs that skip Tidal over an old list, or an add that failed there, before a track is added still let the half done order into rekordbox
found: at the review of R-3086, #1904, 2026-12-25.
issue: yes
---

**The mechanism.** Where a track added over an old list may really have landed is told, after a stop, from where that stop's moves can have left Tidal (`PairPlan.stop_ways`), and those are said only while no sync since kept an order. Two syncs that skipped Tidal keep the old list's order as where it stands, and an add that failed is a stop of its own that began from that list, so by the add nothing says where the moves had got.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3086 and after. A pair synced as 1, 2, 3, 4, a first stop, and a second stop that left Tidal 4, 2, 1, 3; two syncs that skipped Tidal, served 3, 2, 1, 4 (also 1, 2, 3, 4), then 5 added last over the same list: the next syncs leave both sides 4, 2, 1, 3, 5. So does an add of 5 that landed and failed, then 6 new. With one such sync before the add it stays right. No track is lost.

**Closes when:** a sync that keeps an order from a list alone after a stop also says where that stop's moves can have left Tidal; driven through `sync pair`, with an order made on Tidal after a right list still a person's. An issue: an order nobody made goes into rekordbox and the pair is said synced.
