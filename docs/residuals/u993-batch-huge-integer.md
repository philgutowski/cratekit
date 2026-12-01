---
title: A batch carrying a five thousand digit integer answers 500, not 400, from the answers parser
found: at the review of #1157, U993, 2026-12-01.
issue: no
---

**The mechanism.** `answers.parse_batch` (U985) lets Python's integer limit raise inside its own error handling: a 5000 digit integer in a batch raises `AttributeError("'ValueError' object has no attribute 'msg'")`, and the service answers 500 `swipe-service-failed` with a line on standard error. Deep nesting is now answered 400.

**Measured cost.** Driven through `App.handle` with a valid token. U995's outbox builds flat answers with string fields and does not produce it; nothing is recorded either way.

**Closes when:** `parse_batch` refuses any input `json.loads` cannot read as `swipe-batch-invalid`. Ledger only.
