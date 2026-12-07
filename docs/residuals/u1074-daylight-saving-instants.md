---
title: The next run's instant and the budget window's start are an hour off across a daylight saving change
found: at the review of #1384, U1074, 2026-12-07.
issue: no
---

**The mechanism.** `schedule.next_run` replaces the hour and minute on the
current local instant, and `night_budget.window` subtracts a day from the
next noon, each keeping the offset of the moment it started from. Across a
daylight saving change the offset differs, so `schedule show`'s `next_run`
and the night record's `budget_window.from` name an instant an hour from the
one launchd fires at or the window began at. Driven by the round one review
with `TZ=America/Los_Angeles` at 2027-03-13 and 2027-03-14.

**Measured cost.** JSON only: the words (`today at 03:17`), the night named
by the record and the budget itself are right, and the app reads `next_run`
only for whether a run is coming.

**Closes when:** both build the local wall time naive and resolve it with
`.astimezone()` for the target date, under a test at each change. Ledger only.
