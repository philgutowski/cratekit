---
title: On a GitHub macOS runner the database portion of a backup also lists the snapshot rotation, where three tests expect only the snapshot and its marker
found: at attended sitting 127, reading the nightly macOS run of 2026-12-10 on 93094ec0, 2026-12-11.
issue: no
---

**The mechanism.** The nightly macOS run (`.github/workflows/macos-battery.yml`)
on `93094ec0` read red on seven ids. One is the timing calibration, which
fails on a runner by design, and three are R-2313's backup comparison ids.
The other three are not in the ledger:
`tests/test_backup_cli.py::test_a_named_portion_runs_only_its_own_half`,
`tests/test_backup_quick.py::test_a_database_change_only_takes_a_snapshot_and_skips_the_files`
and `tests/test_backup_quick.py::test_the_second_reading_of_the_database_waits_on_a_second_scan`.
The first two say the database portion ran `snapshot-database`,
`snapshot-identity` and `list-snapshot-rotation`, the step
`src/cratekit/modules/tools/backup_rotation.py` names `LIST_ROTATION`,
where the test expects the snapshot and its marker alone; the third asserts
False. All three pass on Phillip's Mac: the standing battery of sitting 127
at `7e82058d` read 26921 passed, 1 skipped.

**Measured cost.** None on the Mac. On the runner they keep the nightly
verdict red, so a red night says less than it could.

**Closes when:** the three ids pass on the runner, or a reading shows why
the rotation listing runs there and not here and the tests say which.
