---
title: A resumed job's total failure refusal reads only its own run, while its recorded verdict reads every run
found: at the review of R-2163, #1140, 2026-12-01.
issue: yes
---

**The mechanism.** Since R-2163 `jobs_drive.drive` records a resumed job's
verdict over the failed rows an earlier run left as well as its own. The
total failure refusal beside it (`evidence_or_raise`) still reads this run's
attempts, successes and retryability alone, and the cause's `failed` count is
this run's while `retryable_failed` and `permanent_failed` are every run's.

**Measured cost.** Driven at the review through `acquire download` on the
resume path with the fake adapter: an earlier track's 429 that never cleared,
a 403 block, then two tracks broken. The refusal printed `no-evidence`, not
retryable, "the failed items cannot succeed on resume", exit 1, while the job
record said `unavailable-transient`, retryable, `crate job resume`, and that
resume works. The refusal and exit are base's for the same input, where the
record was wrong too. A message can read "failed 0; the failures keep the job
from succeeding". A run that landed a track before the park is told "all 2
items failed, so there is no evidence of success" on base and branch alike.

**Closes when:** the refusal and the cause's counts read the same runs as the
recorded verdict, with an engine test of a resume over earlier failures. It
earns an issue by the board bar (b): the product says a resume cannot succeed
when the job's own record says it can.
