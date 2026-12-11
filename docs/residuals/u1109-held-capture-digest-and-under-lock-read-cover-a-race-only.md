---
title: The prune verb's second read of the holds under the lock is reached only by a race the tests drive through a patched lock
found: at the review of #1476, U1109, 2026-12-10.
issue: no
---

**The mechanism.** `cli/restore_prune.py` reads the open sessions' holds before its question and again under the session lock, and `restore_retention.prune` reads them a third time for the deletion. Review round one measured the verb's second read killing no test, since a rerun with `--run` passes the first read again before it reaches the lock; a test now drives it by writing an unreadable record inside a patched lock, and the held captures in the plan's digest are driven by a hold taken on a kept capture after the answer.

**Measured cost.** None to a person: without the second read the deletion still refuses, under the engine's own check, with `internal-error` in place of `restore-prune-session-open`.

**Closes when:** nothing; recorded so the mutation table's rows for these guards read as a race's, not a user path's. Ledger only.
