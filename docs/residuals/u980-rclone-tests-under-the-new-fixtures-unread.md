---
title: The real rclone tests in the comparison suite ran under U980's platform fixture on no machine before it merged
found: at the review of #1116, U980, 2026-11-30.
issue: no
---

**The mechanism.** `tests/test_backup_comparison.py` gained an autouse fixture that makes the platform adapter answer a foreign identity on every platform. Its 24 tests that drive the real rclone error at setup in the cloud container, which has no rclone, so they have not run under the fixture anywhere.

**Measured cost.** Not driven. By reading, the backup reads the volume identity through `backup._not_the_recorded_volume`, which the suite's conftest disarms, so no change is expected; on the Mac the per file fixture replaces the real adapter, which already answered a foreign identity there.

**Closes when:** the next standing macOS battery reads the file green, which the record's OWED paragraph names. Ledger only: it closes at the Mac's standing battery.
