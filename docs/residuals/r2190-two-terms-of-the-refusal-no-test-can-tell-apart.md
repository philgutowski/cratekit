---
title: Two terms of a resume's total failure refusal can never change its outcome
found: at the review of R-2190, #1170, 2026-12-01.
---

**The mechanism.** In `jobs_drive.drive` the refusal's `attempted` adds
`landed_earlier`, which matters only when it is above zero, and then
`succeeded` is too and `evidence_or_raise` returns before reading `attempted`.
The guard `verdict is not None` can never be false there, since the FAILED
transition always records a cause. Both are equivalent mutants, kept for the
count's honesty and the type checker.

**Measured cost.** None: listed so a later mutation table does not read them
as gaps in the tests.

**Closes when:** either is removed, or is read as equivalent. Ledger only.
