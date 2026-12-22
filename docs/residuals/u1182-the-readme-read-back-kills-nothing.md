---
title: The release cut's README read back in write_version kills no test, since it reruns the regexes the write just used
found: at the review of #1684, U1182, 2026-12-22.
issue: no
---

**The mechanism.** `scripts/release.py`'s `write_version` reads the README back after writing it and refuses when `readme_version_problem` finds a pin other than the new version. The read runs the same `README_PIN_RES` the substitution used, so it can disagree only if the file write itself fails without raising. The review replaced the check with `problem = None` and all 49 tests in `tests/test_release.py` still passed.

**Measured cost.** None reached: no input the review built produces a read back that differs, so it is a defensive line, not a guard. A maintainer might read it as a tested guarantee.

**Closes when:** a test drives a write that lands a different text (a fake filesystem whose write is lost), or the line is dropped and the record says the substitution is its own proof. Ledger only.
