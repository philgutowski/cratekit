---
title: The registry's plain read rule for a verb that keeps no run record admits verbs that write installation state
found: at review round one of #1265, R-2353, 2026-12-01.
issue: no
---

**The mechanism.** `Entry.__post_init__` refuses `records_run=False` only on a
verb with gates, a decision, a queued job, a destructive flag or a declared
write surface. Forty eight of 149 entries pass, among them `run.decide`,
`login`, `setup` and `swipe.record`, which write installation state the
write surfaces do not name.

**Measured cost.** None today: only `status` opts out, pinned by
`test_status_is_the_only_verb_that_keeps_no_run_record`, so a second verb
opting out fails that test.

**Closes when:** the registry can say a verb writes installation state, and the
rule reads it. Ledger only.
