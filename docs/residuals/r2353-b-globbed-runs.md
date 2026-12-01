---
title: status's own glob loader is reached only from tests, and still lets a record that is not a CratekitError escape
found: at review round one of #1265, R-2353, 2026-12-01.
issue: no
---

**The mechanism.** `crate status` always hands `_run_report` the records
`status_glance.read_runs` loaded, so `status._globbed_runs`, the fallback
when none are handed in, is reached only by `_run_findings` in
`tests/test_doctor.py` (two tests named for the verb). It catches only a
`CratekitError`, while `read_runs` keeps any exception, so the two loaders
disagree: `_run_findings()` over a record of `{"version": 1}` raises
`KeyError`. The new FAIL line's exception name and text are also asserted by
no test.

**Measured cost.** None to a person: no verb reaches the fallback. Driven in
review rounds one and two.

**Closes when:** the fallback reads through `read_runs` (moving the two doctor
tests onto the verb), or is removed. Ledger only.
