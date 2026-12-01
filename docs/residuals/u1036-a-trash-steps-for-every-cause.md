---
title: A Trash refused before the write is answered with the Full Disk Access steps whatever is wrong with it
found: at the review of #1280, U1036, 2026-12-01.
issue: no
---

**The mechanism.** `deletion.run._assert_trash_reachable` attaches `TRASH_ACCESS_STEPS` and `grant-path-access` to every unusable status `trash.reachable` returns, so a Trash path that is a regular file, a link to nothing or on another filesystem is answered with the privacy grant, which cannot fix it, and a person already at Terminal is told to apply from Terminal.

**Measured cost.** Driven at the round one review with the Trash path a regular file: the wrong remedy, nothing written. Not driven on a Mac.

**Closes when:** `TrashStatus` carries whether the fault is a denial, and only a denial names Full Disk Access.
