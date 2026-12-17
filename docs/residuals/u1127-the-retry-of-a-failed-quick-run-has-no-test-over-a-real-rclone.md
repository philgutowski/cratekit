---
title: The retry of a failed quick run has no test over a real rclone
found: at the build of #1544, U1127, 2026-12-17.
issue: no
---

**The mechanism.** U1127 changed what a quick run that fails leaves: the last good record with its fed paths marked unknown, where before it left none. `tests/test_backup_quick.py` held the old rule over a real rclone (`test_a_quick_run_that_fails_midway_resets_no_age_and_leaves_no_record`). A test that needs a real rclone fails in the cloud container for the machine's reason, and a new or renamed one reads there as the branch's own failure, so the old test was removed and the new rule is held over a stand in at the runner seam (`tests/test_backup_measures.py`): the record kept, its entries, the token, and the next plan's kind and fed paths. What no committed test shows is the remote itself after the retry.

**Measured cost.** Driven once by hand in the container, with rclone 1.60.1 on a local folder remote, before the test was removed: for a failure in the send and in the archive, the retry was a quick run that listed nothing, the mirror then equalled the library, and the run after it was a skip. Nothing a person pays today; a later change to the retry is not caught by the Mac's battery.

**Closes when:** a session on the Mac, where a real rclone is installed, adds that test to `tests/test_backup_quick.py` under a name that says the new rule: an added and a removed file, a `Counting` runner failing `quick-send` and then `quick-archive`, the record read back with both paths unknown, the retry quick with no mirror command, the mirror equal to the library after it, and the plan after that a skip. Ledger only.
