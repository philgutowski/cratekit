---
title: On a GitHub macOS runner git's maintenance lock breaks the mutation driver's template copies
found: by the nightly macOS run's first full run on the U1005 branch, 2026-12-01.
issue: no
---

**The mechanism.** Four tests in `tests/test_mutation_driver.py` error in setup: `shutil.copytree` of a template repository meets `.git/objects/maintenance.lock` and fails on a file gone mid walk. The runner had git 2.56.1; what creates the lock, and whether the Mac's git does, was not measured.

**Measured cost.** Four error ids in every nightly verdict, run https://github.com/philgutowski/cratekit/actions/runs/46663587985. 

**Closes when:** the fixture makes its template repository with background maintenance off, or copies ignoring that lock. Ledger only.
