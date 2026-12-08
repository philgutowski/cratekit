---
title: A killed backup driver holds Back up now, the swipe review and Sync as a backup running, with no step from the app
found: at the review of #1407, U1081, 2026-12-08.
issue: no
---

**The mechanism.** The app reads a backup as running whenever the glance's
`jobs_running` names `backup.run` (`BackupAvailability.of`, `libraryLine`,
`SwipeReviewOutcome.held`). A `crate backup run --job` driver killed mid item
leaves its job `running`, and the glance reads it so until something
reconciles it (R-2083). Back up now then reads `Backing up...`, the menu's
Library line says a backup is running, and the review says `A backup is
running`, with no step named in the app. Sync and the app's own apply were
held the same way before this unit.

**Measured cost.** Driven by the review with a real `backup run --job` child
killed by SIGKILL over a sleeping rclone stand in: the job stayed `running`,
the glance listed it, and the app's queue call returned `running`, so the app
followed it as under way. A person is told a backup runs when none does, and
cannot start one from the app until `crate job show` or `crate backup run
--job` reconciles the job. The brief requires the button disabled while the
glance names a running backup, so the fix lies in R-2083's reconciliation.

**Closes when:** the glance reconciles a dead driver's job before naming it
running (R-2083), or the app offers the job's drive line, which the driver
lock makes safe, when a backup it reads as running has had no progress for a
set time. Ledger only: it widens R-2083, which owns the cause.
