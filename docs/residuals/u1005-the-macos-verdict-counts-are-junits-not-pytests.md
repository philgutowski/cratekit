---
title: The nightly macOS verdict's counts and ids are junit's, not pytest's
found: at the review of #1200, U1005, 2026-12-01.
issue: no
---

**The mechanism.** `scripts/macos_battery_summary.py` counts the junit report: an error folds into failed, an xfail into skipped, an xpass into passed, a test failing then erroring in teardown is listed twice, and an id is `classname::name`, which pytest does not accept as a path.

**Measured cost.** On a 14 item scratch suite pytest printed `6 failed, 4 passed, 1 skipped, 1 xfailed, 1 xpassed, 4 errors` and the script `4 passed, 10 failed, 2 skipped`. No decision reads the counts yet; the docstring says what they are.

**Closes when:** the script reads pytest's own terminal summary or maps a junit id back to its node id. Ledger only.
