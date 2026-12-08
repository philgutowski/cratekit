---
title: The menu bar app's sync notice can be posted and pulled at once when the status read after a pass joins one begun before it ended
found: at the review of #1408, U1082, 2026-12-08.
issue: no
---

**The mechanism.** `SyncModel.start` reads status once a pass ends, and `StatusRefresher.refresh` joins a call already running. When a timed or menu open read began before the pass ended, the reading handed to `SyncWatch` predates the pass's landing gate, so a pass that ended at its landing posts its notice and, the gate absent from that reading, clears it in the same step list; the landing is then notified a minute later as `Landing approval is waiting`. On the first post from a `StuckNotices`, the post waits on the authorization callback, so a clear in the same list can run first and leave it up.

**Measured cost.** Driven at the watch with the two readings in that order by the round one reviewer; the join itself in the live app was not driven. A person sees the landing under the approval's title rather than the sync's, a minute late.

**Closes when:** the read after a pass is a fresh call rather than a join, or the watch holds the pass's landing until a reading taken after the pass ended. Ledger only.
