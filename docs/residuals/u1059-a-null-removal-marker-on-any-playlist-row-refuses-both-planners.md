---
title: A NULL removal marker on any playlist row now refuses both removal planners
found: at the review of #1344, U1059, 2026-12-03.
issue: no
---

**The mechanism.** `sync.removed.keep_nodes` reads every row of the playlist table through `rb_writer.node_removed`, which refuses a row whose `rb_local_deleted` is NULL (`soft-delete-marker-unreadable`). So one such row anywhere in the tree refuses `crate swipe plan`, `crate swipe apply` and `crate sync removed`, where `sync removed` on main read NULL as live through its SQL `COALESCE`.

**Measured cost.** Driven by the round one review on a disposable copy with one playlist row's marker set to NULL: both planners refused with nothing written. A blocked verb, the conservative side. Reachability unmeasured: `swipe deal`'s tree read already reads every node the same way and works on the live library, so no producer is known.

**Closes when:** a library with such a row is seen, and the marker is read as removed or as live by a decision recorded in rb_writer. Ledger only.
