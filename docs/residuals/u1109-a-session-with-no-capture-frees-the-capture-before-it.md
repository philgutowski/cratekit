---
title: An open session whose write took no capture holds none, so the earlier capture that could undo it may be pruned
found: at the review of #1476, U1109, 2026-12-10.
issue: no
---

**The mechanism.** `restore_retention.open_session_holds` reads an open session with no `snapshot_path` as holding nothing, the card's second requirement. `restore.plan` refuses such a session as recorded with no capture, so its own undo reads nothing; the only way to put the database back before it would be restoring an earlier, finished session's capture with `--discarding`, and that capture is now offered by `crate restore prune` once the retention rule offers it.

**Measured cost.** Not driven. The eight sessions of sitting 125 are imports from September and October whose import is proven and whose placement waits for the cutover; the captures before them are already past thirty days, and the newest five are always kept.

**Closes when:** Phillip says an import proven session waiting for placement should hold the capture before it, if he ever does. Ledger only.
