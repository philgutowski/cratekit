---
title: The mutation driver's null control kills the behaviour capture equality test now and then on the cloud container
found: at the mutation table of the U1113 branch, 2026-12-11.
issue: no
---

**The mechanism.** `tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal`
was killed by the null control of `scripts/mutate.py` twice on this branch, at
`4e5436ce3` (batch `u1113`) and at `c0f67c575` (batch `u1113-b`), each batch
INVALID, and was clean when each was run again on the same commit. The driver
does not keep the failing run's output, so what differed is not known. The
test passed every other way it was run: alone three times, in two full
`cloud_battery.py compare` runs, and in one full run under the driver's own
sandbox environment; and two captures of the branch, one taken under load,
compared equal over all 223 scenarios.

**Measured cost.** Maintainer facing: each INVALID batch costs a full suite
run, about 25 minutes on the container. No verdict was changed, since an
INVALID batch is discarded whole.

**Closes when:** the driver keeps the output of a null control that kills a
test, so the next occurrence names the difference, or a run on the base shows
the same kill and it is filed as the base's. Ledger only.
