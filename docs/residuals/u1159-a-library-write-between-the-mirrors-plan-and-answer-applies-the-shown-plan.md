---
title: The brief of U1159 asked that a library write between the mirror's plan and its answer refuse decision-stale, and the frozen plan applies what the gate showed instead
found: at the build of #1630, U1159, 2026-12-19.
issue: no
---

**The mechanism.** Since R-1031 the run that answers `organize.account.apply` rebuilds the mirror from the plan frozen on its run, so a library write between the acts (the rotation answered first, a resort, the visit's clear) applies the plan the gate showed, with no `decision-stale`; `tests/test_organize.py::test_a_library_write_between_the_mirrors_two_acts_applies_the_approved_plan` pins it. U1159's brief named the older behaviour in a test scenario. The build kept R-1031: the answer applies what was shown, and the next pass's mirror plans what moved, so the rotation and the mirror answered in either order leave the account equal to the tree after the next mirror, not at once.

**Measured cost.** None in data: nothing is applied that a gate did not show. The account lags the tree by one pass after a write between the acts, as `docs/solutions/integration-issues/an-account-step-that-reads-the-tree-lags-the-database-areas-writes-of-the-same-organize.md` says; the crate-sync skill plans the waiting run again in place when the visit wrote, before answering.

**Closes when:** ledger only, unless Phillip wants a moved tree to refuse the frozen answer.
