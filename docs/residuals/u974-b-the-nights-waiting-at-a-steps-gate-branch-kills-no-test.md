---
title: sync night's branch for a step's gate other than the landing's kills no test since U974
found: at the review of #1103, U974, 2026-12-03.
issue: no
---

**The mechanism.** `cli/sync_night.py` records `WAITING` when the pass ends refused at a gate code that is not the landing's. Its one killing test was the night pass stopping at `sync.land.without-vocals`, which U974 deleted with its gate.

**Measured cost.** Review round one changed `WAITING` to `STOPPED`. On the base `tests/test_sync_night.py` gives 1 failed; on the branch 76 pass. No producer of such a refusal inside a night pass was driven. One candidate is a gate a tail step asks, such as `analyze restamp`'s cloud sync gate. Unmeasured.

**Closes when:** a test drives a night pass to a step's own gate other than the landing's and asserts `WAITING`, or that branch is shown unreachable and removed. Ledger only.
