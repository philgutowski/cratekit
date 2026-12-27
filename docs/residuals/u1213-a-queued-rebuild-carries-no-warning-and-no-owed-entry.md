---
title: A queued rebuild gives no warning that nothing is written and is not on the owed list
found: at the round one review of #1972, U1213, 2026-12-27.
issue: no
---

**The mechanism.** `crate rebuild` queues a job and returns, as the approved verbs do, but its job carries no gate run, which is how U1213 tells an approval that only queued from work that waits by design. So its envelope gives no `approved-not-run` warning and the owed list does not name the job.

**Measured cost.** Read, not driven. It is a recovery verb, run by hand with somebody watching.

**Closes when:** the rebuild's queueing envelope says that nothing is written yet, with its command, and the owed list names its job. Ledger only.
