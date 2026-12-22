---
title: sync mark --job on a hand job with a damaged report is told to finish a job that already succeeded
found: at the review of #1661, U1168, 2026-12-22.
issue: no
---

**The mechanism.** `mark_cli.plan_job` refuses a playlist whose job reports cannot be read (`reports-unreadable`) through `_refuse_unfinished`, whose generic step is "finish the playlist first, the remedy its reason names, then mark it again". The reason text names no remedy, and the job has succeeded. `intake missing --job` gives the real one: queue the playlist again by hand and name the new job. The same step was given on main before U1168.

**Measured cost.** Driven at round two: a hand job's report file deleted under its artifacts folder, then `crate sync mark --job`: exit 30, the generic step. A misleading instruction, nothing written.

**Closes when:** the unreadable case carries its own step, re queue by hand and name that job, with a test. Ledger only.
