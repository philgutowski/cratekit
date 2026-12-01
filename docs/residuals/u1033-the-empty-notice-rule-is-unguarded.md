---
title: Sift's rule that hides the empty notice kills no scenario
found: at the review of #1278, U1033, 2026-12-01.
issue: no
---

**The mechanism.** `.notice` is hidden by `:has()` while both the line and the approval are hidden, which is only before the first status read; every scenario measures after it.

**Measured cost.** The review measured the stage 13.5px shorter without the rule, before the first read only.

**Closes when:** a scenario measures the deck before the status answers. Ledger only.
