---
title: A provider search that fails inside intake missing's set match refuses in export set's words
found: at the review of #1653, U1166, 2026-12-21.
issue: no
---

**The mechanism.** `set_match._searched` refuses with "so the set could not be matched; nothing was written" and origin `export.set`; reached through `set_left_out.on_set` it says that inside an `intake missing --list` run.

**Measured cost.** Wording only: nothing is written before it, which the refusal says truly. Driven by the review.

**Closes when:** the match takes the caller's origin and wording. Ledger only.
