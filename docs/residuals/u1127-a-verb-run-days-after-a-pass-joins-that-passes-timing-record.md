---
title: A verb run days after a pass joins that pass's timing record
found: at the build of #1544, U1127, 2026-12-17.
issue: no
---

**The mechanism.** The pass's timing record holds the latest pass and stays open until another pass replaces it. A named verb run on its own appends to it whenever it runs: `crate organize` or `crate sync removed` a week after the last pass is a row on that pass's record, with its own start and end, and so is a verb run before the sitting's pass but after the one before it. Nothing ties a verb to a pass but the order they ran in.

**Measured cost.** None driven on a real sitting. A reader of `crate sync land --timings` sees each row's own instants, so a stray row is visible by its date, and the record is bounded at 400 rows with what is past it counted. The crate-sync skill reads the record right after its last verb.

**Closes when:** the record closes itself to verbs after a stated quiet time, or a sitting shows the stray rows never mislead. Ledger only.
