---
title: A lost volume over a mirror a backup before the markers made refuses as another library's, with the wrong remedy
found: at the review of #1123, U984, 2026-11-30.
issue: no
---

**The mechanism.** `backup_owner._files_fact` reads the files fact from the state folder under the library root. On a root that is an emptied mount point that folder is gone, so a mirror written by a backup made before U977 (files, no marker) is read as one the record does not name, and `_plan_files` refuses `backup-destination-foreign` ("set backup.dest to an empty folder") before the walk that would refuse `library-root-unproven` ("mount the volume"). Mounted, the same mirror is claimed with no step.

**Measured cost.** Driven by the reviewer with a real first backup from the build before U977: the plan, the run and the verb refuse `backup-destination-foreign`, exit 30, sending and archiving nothing. A person with a lost volume is told to point `backup.dest` at an empty folder, not to mount the volume. Nothing is lost. A Mac that reads its volume identity refuses `library-root-foreign` first, so the input reaches this check where the identity is not read; a stray state file at the mount point was written by hand, and none of three candidate drivers produced it. Moving the root proof ahead of the ownership refusal returns the input to `library-root-unproven` and fails 1 of 166 tests, the new order test.

**Closes when:** the order, or the remedy text for an unreadable record on a root that proves nothing, is decided and pinned. Ledger only: the cost is the wrong sentence on a refusal that sends nothing.
