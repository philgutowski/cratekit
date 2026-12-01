---
title: A swiped up favourite joins the month of its swipe in UTC, not in the phone's own zone
found: at the build of #1156, U992, 2026-12-01.
issue: no
---

**The mechanism.** `swipe/favourites.py: swiped_at` reads the answer's `phone_time`, which `swipe/answers.py: phone_instant` stores as a UTC instant, and the placement files the row under that instant's month (`favorites/placeholders.py: month_label`). The phone's own offset is not kept, so a swipe late on the last evening of a month west of UTC, or early on the first morning east of it, lands in the neighbouring month. `crate favorites add --date` reads a day as UTC noon, the same rule.

**Measured cost.** Not driven on a real phone. One row in the neighbouring month playlist, near a month's edge only.

**Closes when:** the batch keeps the phone's offset and the month is read in it, or Phillip says UTC is the rule. Ledger only.
