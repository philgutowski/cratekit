---
title: A job's total failure refusal says retry later while the job's record says crate job resume
found: at the build of R-2190, #1170, 2026-12-01.
issue: no
---

**The mechanism.** `jobs.evidence_or_raise` gives a retryable total failure the
`retry-later` remedy, while `jobs_drive._failure_verdict` records the same
job's verdict with `resume-job`. `jobs_drive.drive` raises the first after
recording the second, fresh job or resumed. #1170's scenario asked that the
refusal name `crate job resume` as the record does; that clause is not met,
since `tests/test_jobs.py::test_an_all_failed_job_that_includes_a_retryable_cause_stays_retryable`
has pinned `retry-later` since U10 and changing it for a resume alone would
make a fresh refusal and a resumed one disagree.

**Measured cost.** Driven at the review of R-2190 through `acquire download`:
a total failure of two 429s prints "no-evidence ... fix: the provider is
unavailable; retry later", exit 1, while the record, and asking the same verb
again, says "fix: crate job resume <id>", exit 41. When the last item failed
for a broken adapter the text still blames the provider. Not false, since a
later resume works, but two answers for one job disagree on what to type.

**Closes when:** a total failure from the job engine names the resume its
record names, fresh and resumed alike, with the U10 pin re-pinned. Ledger
only: "retry later" is a weaker instruction, not a false one, so it misses the
board bar; the review leaned the other way.
