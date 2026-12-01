---
title: The menu bar app's apply when rekordbox quits shares no lock with the swipe service's own run
found: at the build of #1207, U1012, 2026-12-01.
issue: no
---

**The mechanism.** `crate swipe serve --apply-waiting` runs `auto_apply.run_once` in its own
process, and the service's runner and a phone's Approve hold `Runner.guard`, a lock held
only within the service's process. A phone batch that arrives in the seconds after rekordbox
quits can start the service's run while the app's runs. Both mint, plan and rehearse. The
review drove the interleave: one run brought to its gate, the other applied, then the
first answered over the digest it had offered. It exited 0 with the database bytes
unchanged, each answer applied once and the status reading `none`, kept as an applied run
that wrote nothing.

**Measured cost.** None measured in the interleave driven: no row or file lost, nothing
written twice, nothing false said. Other interleaves, such as both writing at once, rest on
the database's write lock and were not driven. The conservative call was to reuse U994's rule
unchanged rather than add a lock across processes.

**Closes when:** the runner's guard becomes a file lock that both processes take, or the app
asks the running service to kick its own runner. Ledger only.
