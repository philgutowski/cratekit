---
title: A pair that waits for a track its own sync put on Tidal waits longer than six hours where the Mac's clock ran ahead when that sync kept the moment
found: at the review of R-3093, #1907, 2026-12-25.
issue: no
---

**The mechanism.** `pair_held.lately` reads a moment in the future as under six hours old, so the wait R-3093 added ends six hours
past the kept moment and not past the sync, and the warning says six hours after that sync.

**Measured cost.** Driven by the review on fakes, the kept moment set 24 hours ahead by hand: the pair was left out until 30 hours on,
where before R-3093 it synced at once. Nothing is written or lost. That a Mac's clock runs hours ahead was not seen, and every
other six hour rule of `sync pair` reads its moment the same way.

**Closes when:** a kept moment later than now is read as now. Ledger only: its input is not known to occur.
