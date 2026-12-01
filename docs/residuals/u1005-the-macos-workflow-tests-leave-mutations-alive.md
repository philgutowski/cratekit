---
title: The macOS battery workflow's text tests let some mutations of the workflow live
found: at the review of #1200, U1005, 2026-12-01.
issue: no
---

**The mechanism.** `tests/test_macos_battery_workflow.py` reads the workflow as YAML and its text. Round one's review killed 10 of 35 mutations; the fix round pinned the verdict lines, the summary's inputs, continue on error and the upload path. What a text test cannot see still lives: a deselect passed through `PYTEST_ADDOPTS` in a step's environment, or a `-k` written attached to its value.

**Measured cost.** No input reaches a wrong verdict today; it was measured by mutation, not by a run.

**Closes when:** the no skip test reads the suite step's environment and every pytest argument, or the run itself is checked against the count of collected tests. Ledger only.
