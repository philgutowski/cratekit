---
title: Guards of U1077 that killed nothing on the reviews' subsets or the table
found: at the reviews and the mutation table of #1393, U1077, 2026-12-08.
issue: no
---

**The mechanism.** These guards survived a mutation on a review's subset of touched test files, or are not exercised by any test, and were not measured by the table at its 25 row cap: the per source `_tier_lock` in `acquire/vendored.py` (single threaded tests cannot see it), `landing.conversion_lock` (a second holder in the same process is not refused by a per process lock), `_copy_withheld` in doctor's `library.sample_rates`, the `OSError` branch of `acquire/cli.read_quality`, `_tiers.pop` before a probe, the bridge gate's `shown_converted`, and the native applied run's conversion warnings (the first act converts, so the applied act has none to say). The table's C3 (`LENGTH_TOLERANCE_S` widened to a tenth of a second) read zero; a test added after the pass, a conversion fifty milliseconds short, kills it when applied by hand, not re-measured by the driver.

**Measured cost.** None driven: each guard sits beside a measured one or under a path the product reaches single threaded. A regression in one of them would pass the suite.

**Closes when:** each has a test that fails without it: two processes holding the conversion lock, two threads probing at two qualities, the bridge gate's screen read for its conversion warning, an unreadable record file. Ledger only.
