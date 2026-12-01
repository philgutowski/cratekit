---
title: The pass the menu bar app left waiting is remembered only while the app runs, and a quit loses the pass's envelope
found: at the build of #1086, U967, 2026-12-01.
issue: no
---

**The mechanism.** `sync land` writes no night record, so the pass a Sync left at the acknowledgment or at an earlier step's gate is held by `SyncController` in memory, from the ending's `summary.pass_run`. An app restarted in between starts a fresh pass. And a pass runs in its own process group, so quitting the app leaves it running, but its pipes close: the round one reviewer drove crate with both closed and it ran its work to the end and exited 120, its envelope lost.

**Measured cost.** After a restart, a pass begun is not continued from the app; the fresh pass may report nothing to land while its tracks wait in staging, as `u967` round one's first BLOCKING finding drove. The glance still shows the running job and any gate. The run record of the pass keeps its envelope's facts.

**Closes when:** `sync land` records the pass it left waiting where the glance reads it, or the app reads the latest `sync.land` run record on start. Ledger only, an engine change for a later card.
