---
title: A run stopped at another pair's order is not continued once a pair waiting for its own earlier add is served its right list
found: at round two's review of R-3035, #1846, 2026-12-24.
issue: no
---

**The mechanism.** A pair left waiting by R-3035 is not marked done in its run, since a continue of
the write that asked for the track reads what it asked for from there. Where another pair's order
stops that run and the waiting pair's list changes before the continue, the continue finds the plan
stale (`decision-stale`), names the waiting pair, and does not finish the other pair's order.

**Measured cost.** One more command, driven through `sync pair`: a new `crate sync pair` settles both
pairs. Served the old list still, the continue finishes. Nothing is written over or lost.

**Closes when:** a pair left waiting by a run that asked for nothing itself is not planned again by
that run's continue. Ledger only: the refusal is true and names the way on.
