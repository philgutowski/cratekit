---
title: The unattended apply is one run at a time within one service process, not across processes
found: at the review of #1158, U994, 2026-12-01.
issue: no
---

**The mechanism.** `swipe/auto_apply.py`'s `Runner` holds its one run at a
time with an in process lock. A second `crate swipe serve` on another port, or
a person running `crate swipe apply` at a terminal while the app's run is
under way, is not held back by it, and the app does not read the sibling run
warning that approving both would race two writes.

**Measured cost.** Not driven with two processes. The write handle replans and
refuses a moved digest (`decision-stale`), and the destructive session's own
lock stands between two writers, so the second is refused rather than racing;
the cost expected is a wait said as plan refused.

**Closes when:** a library scoped file lock is held around `run_once`, or a
test with two processes shows the second refused with nothing written. Ledger
only.
