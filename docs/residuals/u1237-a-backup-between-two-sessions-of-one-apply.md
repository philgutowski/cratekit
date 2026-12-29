---
title: A backup can start between two write sessions of one apply made at the Mac
found: at the review of #2022, U1237, 2026-12-29.
issue: no
---

**The mechanism.** `crate swipe apply` answered in a terminal, or in the menu bar app's gate window, opens several guarded sessions, one after another, and the lock that keeps a backup off is held by each session and not by the whole run. A database portion waiting for the lock asks once a second and can take it in the gap. The next session then refuses `database-backup-running`. An answer that comes through the phone's service is held from the answer to the end (`cli/swipe_serve.dispatch`).

**Measured cost.** Driven by the review with the timing forced; the natural odds are not measured. Let in after the first session, the run ended partly applied and the next apply finishes the rest. Let in after the third, it ended applied and the genre Favorites were not refreshed, which `crate favorites refresh` does.

**Why not here.** The one place every such run passes, `run decide --continue`, also carries a restore, which nothing may refuse, so the lock is held by the verbs that need it and not there.

**Closes when:** a run that writes in several sessions holds the lock from its first to its last. Ledger only.
