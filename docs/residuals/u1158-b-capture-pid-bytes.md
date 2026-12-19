---
title: The resort rehearsal's record counts the library state's bytes, and a session record's holder pid changes that count with its digits, so two behaviour captures differ
found: at the mutation table of #1629, U1158, 2026-12-19.
issue: no
---

**The mechanism.** `tests/test_behaviour_compare.py::test_two_captures_of_one_commit_are_equal` failed in the battery's compare at the rows' head, in the mutation driver's null control, and in a run beside two adopt and resort test files under `-n 4`, and passed alone. The one run that kept its output named the difference: the `write_resort/a_resort_planned_queued_and_run_by_its_worker` scenario's rehearsal record, `state/cratekit/rehearsals/...json`, reads `library state bytes` 374580 in one capture and 374578 in the other (and `total bytes` with it). The rehearsal counts the bytes of the library state it copies, and that state holds a session record whose `detail.holder` carries the lock holder's `pid` and `started`: 24450 in the first capture and 527 in the second, after the container's process ids wrapped, so the file is two bytes shorter. Every other file compared equal. This is the difference R-2660 could not name, since its driver kept no output; it is the machine's process numbering, not the code under test.

**Measured cost.** Maintainer facing: an INVALID mutation batch or a battery reading one test newly failing, each costing a full suite run. No verdict a person reads changes.

**Closes when:** the capture normalises the holder's pid and start time in a session record before the rehearsal copies it, or the scenario's rehearsal record leaves out the copied byte counts. Ledger only.
