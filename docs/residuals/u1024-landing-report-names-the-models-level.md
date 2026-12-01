---
title: An analyze run over a hand banded file reports the model's energy level, which it did not write
found: at review round two of #1243, U1024, 2026-12-01.
issue: no
---

**The mechanism.** `analysis.cli._finalize` leaves a marked file's `energylevel` and writes the rest, but the item's report still carries the measured `energy`. A run over a file banded by hand at 2 reports `analyzed`, `energy: 6`, while the file keeps 2.

**Measured cost.** Driven. The one consumer, `analyze restamp --scored-by`, compares the report's level with the file's tag, so no wrong write follows; the cost is a job report naming a level it did not write. Whether a person reads that field is unmeasured.

**Closes when:** the report says the level was left `set-by-hand`. Ledger only.
