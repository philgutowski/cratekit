---
title: The menu bar app does not show a night retry pending
found: at the plan of #1565, U1140, 2026-12-17.
issue: no
---

**The mechanism.** `crate schedule show` gained a `schedule.retry` row and `retry` in its summary (U1140), and the app's schedule fixtures carry them, but the app's Sync and night pass section reads only the rows it already knew, so a retry pending at 04:17 shows nowhere in the menu.

**Measured cost.** Read, not driven: the app was not changed. The night's line, as `crate sync night --last` and doctor print it, ends with the retry's hour.

**Closes when:** the app shows the retry row, a Swift card. Ledger only.
