---
title: On a GitHub macOS runner the backup comparison checks a file a test says it skips
found: by the nightly macOS run's first full run on the U1005 branch, 2026-12-01.
issue: no
---

**The mechanism.** `tests/test_backup_comparison.py::test_nothing_changed_sends_nothing_and_says_so` (fast and full) and `::test_the_resumed_verb_says_what_the_comparison_did` fail on macos-15: the first pass reports `checked` 1 where the test expects 0. They are machine bound on Linux. The Mac recorded red lines in this file under U980 (#1116); whether they are the same ids was not measured.

**Measured cost.** Three failing ids in every nightly verdict, run https://github.com/philgutowski/cratekit/actions/runs/46663587985. Not driven further.

**Closes when:** the comparison or the test is read on a runner and the difference is named and fixed. Ledger only.
