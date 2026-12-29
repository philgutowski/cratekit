---
title: A track put back on Tidal after a sync that skipped Tidal took out the row put in for another comes back as the row it was put in for
found: at the review of R-3281, #2057, 2026-12-29.
issue: no
---

**The mechanism.** The sync puts back the row the track's link names. Where another row of its recording had been put in for that one and
synced, the link still names the first while it stands in the collection, and nothing kept of the row the sync took out (`pairs.Pair.rows_out`) is
read for which row to put in.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in
the collection, and synced; `t4` taken off Tidal, a sync with Tidal skipped, `t4` put back on Tidal. The next sync puts in 4 and not 9. The
track stays on both sides. Before R-3281 it was so where the last whole sync had dated `t4`; with no date the track was lost.

**Closes when:** the row put in again is the one the sync took out, driven through `sync pair`. Ledger only: it takes a skipped
sync, no track is lost, and the row can be put in again by hand.
