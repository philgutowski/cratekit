---
title: A sync pair with nothing to write fails where the pairs record cannot be written and an older pair's rows are still to be begun
found: at the review of R-3382, #2104, 2026-12-30.
issue: no
---

**The mechanism.** A whole sync with nothing to write begins the rows of each track an older pair's record names none of (`pair_write.keep_rows_read`). That is a write of the pairs record where the same sync made none before, and it raises where the write does.

**Measured cost.** Driven with the write made to raise "no space left": the sync ends 1 with the bare error, where it ended `no_op` before. Neither playlist is touched and nothing is lost. Only while a pair still has rows to begin, so once at most for a record that can be written. What would make the write fail was not driven.

**Closes when:** such a failure is said as a warning and the sync still ends `no_op`. Ledger only: a full disk fails the run's own record as well.
