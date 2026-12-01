---
title: analyze adopt --library prints a gate and an answer of about two megabytes over five thousand rows, and its left counts as a Python dict
found: at review round one of #1220, U1018, 2026-12-01.
issue: no
---

**The mechanism.** `analysis/head_adopt_cli.py` puts every item of the plan in
the gate's shown plan and in the answer's `data.items`, as every plan verb does
through `tagging/plan_verbs.py`, `payload`. Over a pass that is tens of rows;
over the whole library it is every active row. The human gate renders the
`changes` mapping's `left` value with Python's own repr, `{'not-analysed': 3}`.

**Measured cost.** Driven at review round one on one container over 5,014 rows
(1,504 stamped, 503 not analysed, real FLAC copies): the gate envelope was
2,341,397 bytes of JSON, the human gate 1,965,271 bytes in 5,071 lines, the
answer 2.34 MB again. Gate 1.29 to 1.67 s over 3 runs, apply 3.72 s for 1,508
writes, restore 1.1 s, peak RSS 247 MB, so linear and no time cost. A
rehearsed sitting prints the plan three times, near 14 MB at a live library's
size. Nothing is lost or written wrong; a person reading the gate scrolls.

**Closes when:** the library gate shows the counts and the writing items, the
rows left summarised by reason with their identifiers on request, and the human
gate renders `left` as words. Ledger only.
