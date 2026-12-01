---
title: swipe plan answers each row's standing dislike only, so an older waiting dislike of the same row stays waiting
found: at the round one review of #1154, U990, 2026-12-01.
issue: no
---

**The mechanism.** `plan.waiting_dislikes` reads `answers.latest`, one standing swipe per row. Two phones disliking one row leave two waiting answers in the store and one item in the plan.

**Measured cost.** Driven through the verb with two phones: one item. Nothing is lost, since the standing answer decides the row; the older answer stays `waiting` until something settles it.

**Closes when:** the applier (U991) settles the superseded answers of each row it settles, or the plan names them as `no effect`. Ledger only.
