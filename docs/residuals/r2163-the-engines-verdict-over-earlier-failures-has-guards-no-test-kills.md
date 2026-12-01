---
title: The job engine's verdict over an earlier run's failures has four guards no test kills
found: at the review of R-2163, #1140, 2026-12-01.
issue: no
---

**The mechanism.** R-2163's fix folds the failed rows an earlier run left
into `jobs_drive.drive`'s verdict. Its one test is a hearts sweep on the
single item path; `tests/test_jobs.py` holds nothing on earlier rows, a killed
driver, a resume of declines only, or a batch.

**Measured cost.** None today: the review drove a batched export, a generic
batch, a killed driver and a download, and none resumed to success. Reverted
alone over 79 job engine test files, four guards killed nothing: the verdict
built without the earlier causes, `inner` without the earlier fallback, the
filter of an earlier row with no cause, and `and result.failed` on the raise
(equivalent). Under the first, driven, an earlier failure for good reads as
retryable and a resume re-arms a track the adapter refused for good.

**Closes when:** engine tests pin what the verdict says over earlier rows,
retryable or not, batched and killed. Ledger only.
