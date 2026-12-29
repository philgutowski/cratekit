---
title: crate restore prune's screen lists a session that names no snapshot as holding none, and does not mark the snapshot the prune after a write keeps for it
found: at the review of #2021, U1236, 2026-12-29.
issue: no
---

**The mechanism.** The prune after a write keeps, for an open session naming no snapshot in the store, the newest good one from before it began (`restore_retention.ways_back`). The gated prune still offers that snapshot, as U1109 decided, and its screen lists the session under `holding_none`. Doctor's `restore.snapshots` line says how many of the backlog are kept that way and for which session; the screen of `cli/restore_prune.py` does not.

**Measured cost.** Driven on fixtures: answering `prune` deletes the snapshot the prune after a write had kept, listed by name with nothing beside it. A person reads and answers it, and doctor names it first.

**Closes when:** the screen marks those snapshots with the session they precede, or the gated prune keeps them too, which is Phillip's call (R-2630). Ledger only.
