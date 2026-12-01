---
title: R-2163's item scoped rejection test passes on the base and reaches no line the change made
found: at the review of R-2163, #1140, 2026-12-01.
issue: no
---

**The mechanism.** `test_a_rejection_on_one_item_fails_only_that_item` raises
its refusal from the stubbed heart worker, outside `parking()`, and leaves the
session usable, which `account.provider_failure` never does. The mid run test
R-2163's fix round added drives the real road.

**Measured cost.** None to a person. It passes on the base and was killed by
none of the review's 12 mutation rows.

**Closes when:** the test raises through `parking()` or is folded into the mid
run test. Ledger only.
