---
title: A tag rows copy anywhere in a row's history keeps the backfill from offering it, whatever Cratekit wrote after
found: at review round two of #1518, U1117, 2026-12-12.
issue: no
---

**The mechanism.** `genre_backfill._judged` leaves a row `copied-from-a-hand-change` when any `tag rows` session record or log row names a copy for it, with no ordering by time, so a later `tag set` of the same row (a person's own choice through Cratekit) does not make it offered.

**Measured cost.** Driven by the reviewer (probe P8); under offering only, the row stays filed twice. How many rows have such a history is unmeasured.

**Closes when:** the copy and the evidence are compared by time and the later decides. Ledger only.
