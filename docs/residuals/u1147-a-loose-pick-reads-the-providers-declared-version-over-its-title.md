---
title: A loose pick reads the provider's declared version over a title tail naming another cut
found: at the review of #1596, U1147, 2026-12-18.
issue: no
---

**The mechanism.** `loose.pick` refuses a candidate whose title tail names another cut than its version field, but `match_list.read_row` strips the bracket from the title before the candidate reaches it, a declared version winning. A hit titled `Low Tide (VIP)` declaring `Extended Mix` is offered as the Extended Mix.

**Measured cost.** Driven only with the fake catalogue's hit shape. The pick is shown on the gate before any write, so a person sees it; whether the real provider returns this shape is unmeasured.

**Closes when:** the candidate's title as the provider listed it is compared, or shown on the gate. Ledger only.
