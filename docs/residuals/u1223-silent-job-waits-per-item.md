---
title: A queued job over a dead connection waits out the whole of a read's tries for every track
found: at the review of #2005, U1223, 2026-12-29.
issue: no
---

**The mechanism.** A read that meets silence is asked again up to six times, then fails its own item, and the job goes on to the next. Nothing counts silences in a row across items, as the gate's breaker does for rate limits.

**Measured cost.** 20 hearts with every call silent: 120 calls, about 130 minutes at the settings as shipped before the job says so. Before U1223 it never ended. The lock is let go between calls, so other commands go on. `crate job cancel` does not stop one already running (R-1119).

**Closes when:** silences in a row over more than one item park the job, one item that always hangs still failing alone. Ledger only.
