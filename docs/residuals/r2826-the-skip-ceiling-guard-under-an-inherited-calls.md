---
title: The night skip's ceiling guard is tested only through the night's hour, never through a raised --calls an inherited environment could carry
found: at the review of #1646, R-2826, 2026-12-19.
issue: no
---

**The mechanism.** `_night_short` compares the ceiling `plan_mirror` reads
(`provider_gate.ceiling`, a raised `--calls` first) with the last whole plan.
Comparing the mirror's own configured number instead kills no test, since
`sync night` refuses `--calls` and `--calls-per-hour`, so a raised ceiling
under a night is not reachable through the verb. A `CRATEKIT_PROVIDER_CALLS`
inherited from a parent process is a candidate producer that was not driven.

**Measured cost.** None measured; round two's mutant comparing the own
number failed 0 tests and is equivalent on every input driven.

**Closes when:** a test drives a night firing under an inherited raised
ceiling, or the environment is shown never to carry one into `sync night`.
Ledger only.
