---
title: A log or a run record that holds the account's old session identifier is counted by crate repair records and left as it is
found: building #2016, U1234, 2026-12-29.
issue: no
---

**The mechanism.** `crate repair records` rewrites a record only where its owner replaces it whole, under a lock or a job's own. A job's log and the night pass's log are appended to by a process that keeps the file open, a run record, a held plan and a session record carry digests and have no lock, a download's saved tail (`label-go-tails`, `sync-pass-tails`) has none either, and a file an atomic write left when it was killed is nobody's, so `record_cleanup.NO_WRITER` counts each line or record there, names the kind and leaves it.

**Measured cost.** Driven on fixtures: a log of three lines with two addresses is counted as two and unchanged. Whether a live log holds any is not read; the first count on the Mac says.

**Closes when:** the count on the Mac finds none there, or a pass rewrites a finished job's log and an ended run's record. Ledger only.
