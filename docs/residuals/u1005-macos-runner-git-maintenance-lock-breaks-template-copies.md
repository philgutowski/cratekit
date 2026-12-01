---
title: On a GitHub macOS runner git's maintenance lock breaks the mutation driver's template copies
found: by the nightly macOS run's first full run on the U1005 branch, 2026-12-01.
issue: no
---

**The mechanism.** Four tests in `tests/test_mutation_driver.py` error in setup: `shutil.copytree` of a template repository meets `.git/objects/maintenance.lock`, which the runner's newer git creates and removes in the background, and the copy fails on a file gone mid walk.

**Measured cost.** Four error ids in every nightly verdict, run https://github.com/philgutowski/cratekit/actions/runs/46663587985. Phillip's Mac may meet it too once its git starts background maintenance.

**Closes when:** the fixture makes its template repository with background maintenance off, or copies ignoring that lock. Ledger only.
