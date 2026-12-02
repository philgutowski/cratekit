---
title: One run of the swipe app's browser suite failed one scenario the review did not capture
found: at the review of #1305, U1043, 2026-12-02.
issue: no
---

**The mechanism.** The review ran `node tests/browser/swipe_app.cjs --all` four times on the branch: 77 passed and 1 failed once, then 78 passed three times. The failing scenario's name was not captured, so it is not tied to U1043, whose change is a stylesheet and a scenario that only reads computed styles. The build's own run was 78 passed, 0 failed.

**Measured cost.** One failure in four runs on a loaded container; the suite is run by hand, never in CI.

**Closes when:** a run that fails names its scenario and the timing it lost is fixed, or forty runs pass in a row. Ledger only.
