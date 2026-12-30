---
title: With Tidal's clock an hour behind this machine's, a track put back on Tidal within that hour is taken off there again where a list had dated it or a sync had skipped Tidal
found: at the review of R-3355, #2090, 2026-12-30.
issue: no
---

**The mechanism.** A put back of a track a list had dated counts only past the last sync's own time (`plan_pair`, `now > since`), and one after a sync that skipped Tidal only past when that sync asked for the list (R-3281). Both times are by this machine's clock and the date by Tidal's. R-3355 counts its own on one clock (`pair_plan._put_back_since`), which these do not.

**Measured cost.** Driven on fakes through `sync pair` with Tidal's clock an hour behind: `t3` put back a second time after one more whole sync, or once after a sync with Tidal skipped, both sides end 1, 2, 4. The second ended so before R-3355; the first ended 1, 2, 4, 3 there only because the first put back had been lost. How far Tidal's clock stands from a Mac's was never measured.

**Closes when:** each is held to a date of Tidal's own, or the difference is measured and is small. Ledger only: no clock that far behind was ever seen.
