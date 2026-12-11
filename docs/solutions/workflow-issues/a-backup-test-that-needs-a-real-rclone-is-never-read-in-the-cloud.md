---
title: A backup test that needs a real rclone is never read in the cloud, so a unit changing the backup breaks it unseen
date: 2026-12-10
category: workflow-issues
module: "tests/test_backup_quick.py, tests/test_backup_cli.py, src/cratekit/modules/tools/backup.py"
problem_type: workflow_issue
component: testing_framework
root_cause: missing_workflow_step
resolution_type: test_fix
severity: medium
tags: [backup, rclone, macos-battery, machine-bound, rotation, watch]
symptoms:
  - "Backup tests read red on the Mac's battery and green in the cloud's at the same commit"
  - "A database portion's labels gain list-snapshot-rotation on the Mac only"
---

**What happened.** U1102 added a snapshot rotation after every published database portion and a watch that stops the portion when rekordbox opens. Three tests broke and nobody saw it until a release cut's macOS battery (U1108). In the container every test that takes `real_rclone`, or plans a backup without a stand in, is one of the base's machine bound failures, so `cloud_battery.py compare` reads it as the machine's whatever the branch does to it.

**The cause was not where it looked.** Not the platform and not a real process read: whether rclone resolves. Where it does not, `rotate_after_backup` raises inside its own catch before the runner is asked, so the listing never shows; where it does, the listing reaches the injected runner. The third test's own lister reported rekordbox after the copy, which U1102's watch now stops at, the same on any machine.

**How to read it in the container.** Fetch a real rclone off PATH and put it first on PATH for the backup test files only, never for the battery, whose baseline was measured without it:

    apt-get download rclone && dpkg -x rclone_*.deb <scratch>/x
    PATH=<scratch>/x/usr/bin:$PATH .venv/bin/python -m pytest -n 0 tests/test_backup_quick.py tests/test_backup_cli.py tests/test_backup_on_quit.py

The base reproduced the Mac's three failures exactly. A unit that changes `backup.py`, `backup_rotation.py` or `backup_watch.py` reads those files this way before its review, and the `macos-battery` workflow, dispatched on the branch, reads the rest.
