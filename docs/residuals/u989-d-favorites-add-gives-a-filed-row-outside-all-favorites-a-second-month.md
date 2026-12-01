---
title: crate favorites add gives a row filed in a month but absent from All Favorites the day's month as well
found: at the review of #1153, U989, 2026-12-01.
issue: no
---

**The mechanism.** `favorites/add.py` counts a row already placed only when
All Favorites and a dated playlist beside it both hold it, the backfill's
rule. A row a person took out of All Favorites and left in `2026-10` is
planned as a heart dated by the day given, so it joins All Favorites and
`2026-11` too. A landing's `plan_owned` does the same, so it is parity with a
landed heart, but `placement.filed` states the opposite intent.

**Measured cost.** Driven by the review on a fixture: the row ends in both
months. A second month, never a removal; the producer, a person's hand edit,
was built by hand.

**Closes when:** a row a dated playlist already files joins All Favorites
alone, in the landing, the backfill and this verb together. Ledger only.
