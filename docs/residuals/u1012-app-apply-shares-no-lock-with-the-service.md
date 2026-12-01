---
title: The menu bar app's apply when rekordbox quits shares no lock with the swipe service's own run
found: at the build of #1207, U1012, 2026-12-01.
issue: no
---

**The mechanism.** `crate swipe serve --apply-waiting` runs `auto_apply.run_once` in its own
process, and the service's runner and a phone's Approve hold `Runner.guard`, a lock held
only within the service's process. A phone batch that arrives in the seconds after rekordbox
quits can start the service's run while the app's runs. Both mint, plan and rehearse. The
database's cross process write lock lets one write at a time, and the second run's replan
at the gate refuses a plan that moved, so nothing is written twice. That second run is
kept as a wait while its answers are already applied.

**Measured cost.** Not driven. Reading the engine, a kept wait only tells the phone its
answers wait, and that is not said while none do (`swipe.status.reason` is `none` with
nothing waiting). No row or file is lost. The conservative call was to reuse U994's rule
unchanged rather than add a lock across processes.

**Closes when:** the runner's guard becomes a file lock that both processes take, or the app
asks the running service to kick its own runner. Ledger only.
