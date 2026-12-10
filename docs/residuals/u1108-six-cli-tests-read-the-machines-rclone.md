---
title: Six backup CLI tests still read the machine's rclone rather than the file's stand in
found: at the review of #1475, U1108, 2026-12-10.
issue: no
---

**The mechanism.** Six tests in `tests/test_backup_cli.py` plan a backup with no rclone fixture, so they pass where rclone resolves (the Mac, by Homebrew) and fail with "rclone was not found" where it does not (the cloud container, where each is one of the base's machine bound failures): `test_no_portion_named_still_runs_the_whole_plan`, `test_a_failing_rehearsal_is_not_reported_as_a_passing_one`, `test_a_half_failed_rehearsal_says_it_too_on_the_other_refusal`, `test_a_record_that_cannot_be_written_does_not_replace_the_transfer_failure`, `test_a_retry_that_fails_another_way_does_not_show_the_last_attempt_s_commands` and `test_a_record_that_cannot_be_staged_does_not_fail_a_completed_backup`. U1108 gave the narrowing test the file's stand in `rclone` and left these alone, out of its scope. Whichever of them runs a database portion that publishes would, given the stand in, also list U1102's rotation through its runner, so each needs reading before it takes it.

**Measured cost.** Driven by U1108's review round one, the file at base and at the branch head with no rclone on PATH: all six fail on both, and pass with rclone on PATH. Maintainer facing: the Linux baseline carries six failures it need not, so a regression in them is read only on the Mac. Nothing a user runs changes.

**Closes when:** each of the six takes the stand in `rclone` (and `rotation_stands_still` where its subject is not the rotation) and passes on Linux. Ledger only.
