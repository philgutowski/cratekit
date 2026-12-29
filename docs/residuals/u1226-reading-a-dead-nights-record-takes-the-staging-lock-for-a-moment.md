---
title: Reading the record of a night that died takes the staging lock for a moment, and a pass starting then is refused
found: at the review of #2008, U1226, 2026-12-29.
issue: no
---

**The mechanism.** Whether a night still runs is asked of the kernel, since the words in the lock file outlive a process that died, and `flock` has no way to ask without taking. So `held_by` in `core/staging_lock.py` takes the lock and lets it go, only over a dead night's own name in the file. A pass that asks for the lock in that moment is refused as if another pass were staging, naming the dead run.

**Measured cost.** Driven in a tight loop, one process looking and one taking 3,000 times, 190 were refused. In use the look is `crate doctor`, `--last`, `schedule show` or the `crate status` the app reads every minute, each holding it for one open and close, and only after a night was killed and before the next one began. The rate there was not measured.

**Closes when:** the look asks without excluding, a shared lock the takers wait out for a moment, or the taker tries once more. Ledger only.
