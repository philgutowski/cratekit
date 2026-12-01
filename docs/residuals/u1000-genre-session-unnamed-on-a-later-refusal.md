---
title: A swipe apply refusal after a genre write has landed names no tag set session, and the next pass settles that genre no effect
found: at the review of #1164, U1000, 2026-12-01.
issue: no
---

**The mechanism.** `swipe apply` writes each genre chosen through `tag set`'s
`apply_set`, one guarded session a genre, before any disliked row leaves
(`src/cratekit/swipe/apply.py`, `apply`). When a later genre's write, or the
removal after them, refuses, the refusal goes up as it came, or wrapped by U992's
`_placed_then` when favourites were placed: neither names the `tag-set` session
of a genre already written. The answers are not settled, so the next pass finds
those rows already carrying the genre and settles them `no effect, the file and
the row already carry it` rather than `applied`.

**Measured cost.** Driven by the review with the second genre's `apply_set`
monkeypatched to refuse: exit 11 naming only that refusal, row 1 durably given its
genre with its session unnamed, and its answer settled `no effect` on the next
run. The genre is written and restorable through `crate session list`; what is
lost is the name in the refusal and the answer's word. No real producer of the
second refusal was driven (rekordbox starting mid pass, a read back failing).

**Closes when:** a refusal after a genre write names each genre session written,
and a genre answer whose row already carries the genre a recorded `tag-set` session
of this pass wrote settles `applied`. Ledger only: a wording and a state word, no
loss.
