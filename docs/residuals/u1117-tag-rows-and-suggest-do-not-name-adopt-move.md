---
title: tag rows and tag suggest record a genre move but their answer does not name crate adopt move
found: in the build of #1518, U1117, 2026-12-12.
issue: no
---

**The mechanism.** `tag set`'s answer names `crate adopt move` where a row leaves a genre folder (U339); `tag rows` and `tag suggest` now record the same entries (U1117) and say nothing of the move, so a person reads the next step only in the guide.

**Measured cost.** A wording gap; the entries wait for the next `adopt move`, which a sync pass's filing runs anyway.

**Closes when:** both answers count the rows recorded and name the move. Ledger only.
