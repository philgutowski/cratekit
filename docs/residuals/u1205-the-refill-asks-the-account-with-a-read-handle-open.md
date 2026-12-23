---
title: inbox refill reads a job's missing name from the account while its database handle is open to read
found: at round one of the review of #1751, U1205, 2026-12-23.
issue: no
---

**The mechanism.** The refill reads its jobs inside the plan, on the handle opened to read, where the landing and the split read theirs before any handle opens.

**Measured cost.** Driven at the review with a spy on both calls: a read handle, never one opened to write, since the apply takes the names the plan read. A slow account holds that handle longer.

**Closes when:** the refill reads its names before it opens the database. Ledger only.
