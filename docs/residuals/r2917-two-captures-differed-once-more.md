---
title: Two behaviour captures of one commit differed once more after U1173, in a full Linux battery that kept no output
found: at the battery of #1745, R-2917, 2026-12-22.
issue: no
---

**The mechanism.** Not known. `tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal`
was the one test newly failing in `scripts/cloud_battery.py compare` at a commit that changes no
scenario and no capture code, on a base that holds U1173's fix. The battery runs with `--tb=no`,
so what differed was not kept. It passed twice alone, once under `-n 4` beside the mutation
driver's, the resort and the adopt move suites, and in two further full runs of the same commit.

**Measured cost.** Maintainer facing: one full suite run spent again, and a mutation batch refused
over a baseline read as red.

**Closes when:** a failing run names the file that differed, which the battery would keep if it
printed the short failure of each newly failing test, and that difference is read past or cured.
Ledger only. R-2816 is the earlier instance; R-1788 and R-1942 name the same test for its cost.
