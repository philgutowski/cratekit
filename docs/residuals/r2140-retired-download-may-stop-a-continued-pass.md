---
title: A download retired by a rebind may stop a continued sync land pass over the same list
found: at the review of #1130, R-2140, 2026-11-30.
issue: no
---

**The mechanism.** `sync_land._download_job` passes over a cancelled job but
returns a failed one. A retired failed download keeps retryable item causes
under a job cause that is not retryable, so `read_download` does not read it as
settled and a continued pass may stop on it. The way out is a fresh
`crate acquire download LIST`, which queues a newer job.

**Measured cost.** Read at review round two, not driven: no pass was run over
a retired download, so reachability and the exact stop are unmeasured.

**Closes when:** a continued pass reads a download retired by a rebind as
closed and queues the list again, or says so, with a test.
