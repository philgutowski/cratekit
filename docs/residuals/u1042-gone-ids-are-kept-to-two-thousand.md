---
title: The phone's list of gone answer ids is kept to the last two thousand
found: at the review of #1304, U1042, 2026-12-02.
issue: no
---

**The mechanism.** `outbox.js` keeps the ids of answers taken off the phone (read back, undone, removed, replaced) in both stores, so a store that lagged behind cannot bring one back at the next start. The list keeps the last `GONE_MAX`, 2000. If one store's writes keep failing while its reads still work, for more than two thousand removals in a row, an undone id falls off the list and that store's stale copy could bring the answer back.

**Measured cost.** Not driven. It needs a store that reads but never writes for a whole flight's worth of answers, while the other store holds; the deck counts the failing store's lag nowhere, since one store saving is enough.

**Closes when:** the gone list is pruned by what both stores have committed rather than by count, or a store that keeps failing its writes is said on the phone. Ledger only.
