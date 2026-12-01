---
title: U1038's empty title fallback in unlist._identity kills no test
found: at the review of #1285, U1038, 2026-12-01.
issue: no
---

**The mechanism.** `bare(one.title).strip() or one.title` keeps the recorded title when the head strip leaves nothing; dropping `or one.title` passes every test.

**Measured cost.** None a person pays: an empty title matches nothing, as the recorded head alone would not either. Maintainer facing.

**Closes when:** a test pins a title that is all head. Ledger only.
