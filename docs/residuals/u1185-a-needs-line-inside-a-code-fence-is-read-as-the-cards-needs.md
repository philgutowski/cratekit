---
title: A Needs line inside a code fence in an attended card's body is read as the card's needs
found: at the review of #1673, U1185, 2026-12-22.
issue: no
---

**The mechanism.** `parse_needs` in `scripts/board.py` takes the first line of
the body that starts `**Needs:**`, wherever it sits, so a body that quotes the
line inside a fenced code block, and carries no line of its own, is grouped by
the quoted words. `parse_deps` reads `**Depends on:**` the same way.

**Measured cost.** Driven on `parse_needs` alone: a fenced `**Needs:** account`
reads as `{"account"}`. Reachability not produced: none of the 19 open
attended bodies on the board at build time quotes the line or carries a second
one, each line sits directly under `**Depends on:**`, and a quoted line
(`> **Needs:**`) or a bullet does not match. A card so grouped would sit in
the wrong group of `board.py local`, its body still read whole at the sitting.

**Closes when:** the line is read only where the brief puts it, the line after
`**Depends on:**`, or fenced blocks are skipped before the search. Ledger only.
