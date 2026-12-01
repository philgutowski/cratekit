---
title: A replaced energy answer stays waiting, so swipe verdicts counts every energy tap as unresolved
found: at the review of #1242, U1023, 2026-12-01.
issue: no
---

**The mechanism.** Low then High on one row records two energy answers, both `waiting`. A replaced vocals answer is settled `no effect` by `swipe apply`; nothing settles an energy answer until U1024, so `crate swipe verdicts` lists both and its `unresolved` counts both.

**Measured cost.** Driven by the review: `unresolved` 2 for one row. `swipe plan`, `swipe apply` and the unattended run are each a no op and leave them waiting, as the brief asks. A count, not a wrong write.

**Closes when:** U1024 settles a replaced energy answer `no effect` as `swipe/vocals.py` does for vocals. Ledger only.
