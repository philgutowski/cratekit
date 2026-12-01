---
title: The cloud container has no rclone, so about 130 backup and restore tests stay machine bound on Linux
found: at the census of #1201, U1006, 2026-12-01.
issue: no
---

**The mechanism.** `tests/test_backup_quick.py`, `tests/test_backup_unproven_root.py`, `tests/test_backup_comparison.py`, and most failures in `tests/test_restore_cli.py`, `tests/test_restore.py` and `tests/test_backup_cli.py` drive the real `rclone`, a declared binary of the backup module, and the container has none. A fake would stop proving the transfer, so U1006 left them. Installing rclone in the session was refused by the container's permission rules, so the remedy is the cloud environment's own setup installing a pinned rclone, after which `cloud_battery.py baseline` should lose this group.

**Measured cost.** Maintainer facing: every cloud battery carries the group, and a real backup or restore failure inside it is invisible on Linux. No user pays.

**Closes when:** the cloud environment provides rclone and a baseline measured there no longer lists the group. Ledger only.
