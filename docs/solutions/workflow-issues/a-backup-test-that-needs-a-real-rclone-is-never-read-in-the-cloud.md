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

**How it is read in the container now (U1176).** The session hook, `scripts/cloud_session.sh`, fetches the distribution's rclone at every cloud session start and puts it first on PATH for the whole session, the battery included: when no `rclone` resolves it refreshes the package lists if they are empty (a fresh container has none, so `apt-get download` alone answers "Unable to locate package rclone"), then, from the checkout's root,

    apt-get update -qq        # only when /var/lib/apt/lists holds no package lists
    mkdir -p .cloud-rclone/deb && (cd .cloud-rclone/deb && apt-get download -qq rclone)
    dpkg -x .cloud-rclone/deb/rclone_*.deb .cloud-rclone      # extracted, never installed

and writes `export PATH=<checkout>/.cloud-rclone/usr/bin:$PATH` to `CLAUDE_ENV_FILE`. Every step is bounded, and a fetch that fails says so in one line and leaves the session as it was. `cloud_battery.py baseline` records the rclone it measured with in its header, and `compare` and `mutate.py --known-failures` refuse a run with another, so a baseline measured with rclone never reads the backup and restore tests as the machine's, and a session whose fetch failed never reads them as the branch's. A session that started before U1176, or whose fetch failed, runs the same commands by hand and either appends `export PATH="$(pwd -P)/.cloud-rclone/usr/bin:$PATH"` to `CLAUDE_ENV_FILE` or prefixes `PATH="$(pwd -P)/.cloud-rclone/usr/bin:$PATH"` to every battery and driver command, since a PATH set in one shell call lasts only that call. The `macos-battery` workflow keeps Homebrew's rclone.
