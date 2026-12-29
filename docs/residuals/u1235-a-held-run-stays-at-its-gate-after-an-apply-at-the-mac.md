---
title: A run held over the removal limit stays listed at its gate after a person applies the same swipes through another run at the Mac, until the next batch
found: at the review of #2017, U1235, 2026-12-29.
issue: no
---

**The mechanism.** A phone's Approve answers the held run no once it has applied
everything (`auto_apply.close_held`). The app's Review started again after the
twelve hours it reuses a waiting run for, and `crate swipe apply` at a terminal,
apply through a run of their own and leave the held one open.

**Measured cost.** Driven for the Review: the removals are applied once, and
`crate status` and the app still offer the first run. Answering it writes
nothing, and the next batch withdraws its gate.

**Closes when:** any `swipe apply` that applies closes the held run. Ledger only.
