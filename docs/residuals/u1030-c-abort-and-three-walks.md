---
title: A mytags-vocals abort cannot settle while rekordbox runs, and an apply reads every file's vocal tags three times
found: at the review of #1268, U1030, 2026-12-01.
issue: no
---

**The mechanism.** The plan before the gate is read through a write intent open, so a running rekordbox or an unreadable cloud sync state stops `--apply` where it did before U1030. The cost is that a recorded `abort` continued while rekordbox runs refuses `rekordbox-running` rather than ending `no_op`, and since the fix round read the backup acknowledgment before the plan, an `abort` continued after the acknowledgment lapsed refuses `backup-acknowledgment-missing` (exit 32) too; `analyze adopt` has the same shape. And an apply walks the tags three times: once at the gate stop, and twice on the continue (the plan before the gate, then the plan again on the write handle), where main walked once.

**Measured cost.** Driven on a one row fixture: three reads of `voxlevel` per apply. Time on the real library is unmeasured. The abort refusal writes nothing.

**Closes when:** the continue skips the first walk when its answer is `abort`, or the time on the real library is measured and found small. Ledger only.
