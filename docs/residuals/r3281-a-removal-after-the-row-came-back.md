---
title: A track put back on Tidal whose row a sync that skipped a side found or put in rekordbox again, taken out of rekordbox since, comes back where the last whole sync dated it
found: building R-3281, #2057, 2026-12-29.
issue: no
---

**The mechanism.** The next plan reads the track as put back on Tidal by its date, later than the snapshot's, and weighs that against
when the row left rekordbox. It reads that moment off the memberships the snapshot held alone (`plan_pair`), so off the first
removal, the sync's own, and never off the later one a person made of the row that came in since.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3281: a pair synced as 1, 2, 3, 4 with its dates, `t3` taken
off Tidal, a sync with Tidal skipped, `t3` put back, a second such sync that brought its row back, then the row taken out by a person: the
next sync puts it in rekordbox again. The same where the person put the row back and the second sync skipped rekordbox. Taken
out once more after that, it stays off both sides. Where the snapshot held no date it goes at once.

**Closes when:** the removal is read off every membership of that row the playlist has had since the snapshot. Ledger only, as R-3066 is: nothing is
lost, and a second removal holds.
