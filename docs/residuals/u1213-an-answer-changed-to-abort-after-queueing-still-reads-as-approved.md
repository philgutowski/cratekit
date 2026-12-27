---
title: A gate answered abort after its job was queued leaves the job on the owed list as approved
found: at the round one review of #1972, U1213, 2026-12-27.
issue: no
---

**The mechanism.** The owed list reads the queue and not the run's answers, so a run decided again as abort after its job was queued is still listed as approved and never run. Its command then meets the abort at the gate and writes nothing.

**Measured cost.** One line that asks for a command which declines. The entry's detail names `crate job cancel`, which clears it.

**Closes when:** the list reads the answer the run holds now, or answering abort cancels the job that run queued. Ledger only.
