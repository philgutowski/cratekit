---
title: A night retry started before its window's last hour is not cut at the window's end
found: at the plan of #1565, U1140, 2026-12-17.
issue: no
---

**The mechanism.** A retry starts only at or before an hour before its budget window ends (`night_retry.MARGIN`), and a firing of the agent after that runs nothing. A pass that starts in time runs to its gate however long it takes, as every firing of the night does, and nothing stops it at noon.

**Measured cost.** Not driven. A pass longer than an hour started at the last slot spends past noon from the night that began the day before, within that night's call budget.

**Closes when:** the night's provider line stops a pass at its window's end, for every firing. Ledger only.
