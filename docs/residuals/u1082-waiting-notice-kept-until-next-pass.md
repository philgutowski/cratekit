---
title: The menu bar app keeps "the sync is waiting for your approval" up after a gate at another step is answered
found: at the review of #1408, U1082, 2026-12-08.
issue: no
---

**The mechanism.** `SyncWatch` clears the pass's notice when its landing gate leaves the glance, since the ending names that run. A pass stopped at another step's gate, `SyncEnding.waiting`, names no run, so its notice stays until the next pass starts.

**Measured cost.** Driven at the watch by the round one reviewer; no `sync_land_*` fixture produces a stop at another step's gate, so the live producer is unmeasured. A stale notification in Notification Center.

**Closes when:** the ending reads the waiting step's gate run from the summary and the watch clears on it. Ledger only.
