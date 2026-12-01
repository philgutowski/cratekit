---
title: Three inputs to crate swipe record leave as an internal error rather than a named refusal
found: at the review of #1149, U985, 2026-12-01.
issue: no
---

**The mechanism.** A `phone_time` at the edge of the calendar with an offset (`0001-01-01T00:00:00+05:00`) overflows converting to UTC; a lone surrogate in a title fails encoding at the insert; a store file overwritten or truncated raises the driver's database error with no path. Each exits INTERNAL, "this is a defect; report it", with nothing recorded. The last is the review queue's path on the base too, but `swipe-store-unusable` is declared for it.

**Measured cost.** Driven through the verb by the reviewer. Nothing is half recorded in any of the three; the cost is a wrong sentence and a wrong exit code.

**Closes when:** each is refused `swipe-batch-invalid` or `swipe-store-unusable` naming what was wrong. Ledger only.
