---
title: Three rebind work guards kill no test, the read after retiring, the retire's order and the causeless arm
found: at the review of #1130, R-2140, 2026-11-30.
issue: no
---

**The mechanism.** In `cli/verbs/account.py`, dropping the second
`_refuse_open_work` after `_retire`, moving the retire after the unbind, and
requiring a cause in `resumable` (a closed job with no cause) each leave the
suite green. The first is a race guard for a job resumed while the answer runs;
the second matters only when the unbind refuses; the third covers a FAILED job
with no cause, which `jobs.retry` re-arms and `jobs.cancel` never makes.

**Measured cost.** The three mutations were run at review round two against
the rebind's test files, 103 passed each; the table under `docs/mutation/`
measures the first with a composite. No producer of a causeless closed job, or
of a resume racing the answer, was driven.

**Closes when:** each has a test that fails without it.
