---
title: The rehearsal coverage guard's own path table checks that each named function exists, not that the verb calls it
found: at the review of #1681, U1178, round two, 2026-12-22.
issue: no
---

**The mechanism.** `OWN_PATH` in `tests/test_rehearsal_coverage.py` names
the function that rehearses each of `intake land`, `swipe apply` and `intake
unland`, and `resolves` checks only that it is a callable. A verb on the rule
is held to a parsed call of `assert_may_apply`; an own path verb is not held
to a call of its function.

**Measured cost.** Driven by pointing `intake.unland` at an unrelated
callable: the guard stayed green. No producer today: each of the three
modules calls its function on its apply path.

**Closes when:** the guard parses each own path verb's module for a call of
the named function, as it does for `assert_may_apply`. Ledger only.
