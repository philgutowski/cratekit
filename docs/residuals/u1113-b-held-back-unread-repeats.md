---
title: A held playlist whose intake reports cannot be read puts a failing held-back-unread row on every pass's listing
found: at the review of the U1113 branch, round one, 2026-12-11.
issue: no
---

**The mechanism.** `mark_cli.held_back` reads the reports of every taken,
unmarked playlist of an earlier landed pass. A job whose reports cannot be
read (an old job with no items, a report that no longer parses) is named on a
failing `held-back-unread` row of the listing rather than read as owing
nothing, and since nothing marks that playlist, the row repeats on every pass.

**Measured cost.** Read, not driven against Phillip's store: whether any such
job exists there is unmeasured. The row does not stop the pass; the cost is a
repeated failing line in each pass's report.

**Closes when:** a sitting that sees the row lets the playlist go (`crate sync
unmark`, or `crate job cancel` on the job), or a unit gives such a job a way
to be marked or set aside. Ledger only.
