---
title: A swipe apply answered in the gate window and a backup running do not hold each other, in the app or at the verb
found: at the review of #1407, U1081, 2026-12-08.
issue: no
---

**The mechanism.** Back up now holds against the app's own apply and the
review (`BackupHolds`), but the gate window's Apply on a `swipe.apply` run,
which writes the live database, checks no running job and no backup, and
neither `crate swipe apply` nor `crate backup run` checks for the other the
way `sync_land.preflight` checks for a backup driver. A database snapshot
could be taken while an apply writes the live database, the kind of copy the
backup verb already refuses to take while rekordbox runs. A phone's Approve
starting an apply during a manual backup is the same gap.

**Measured cost.** Not driven: reachability and cost are unmeasured. It needs
both backups fresh, a review brought to its gate, and Apply clicked while a
backup started from the app or the terminal runs.

**Closes when:** the swipe apply refuses while a backup job is running and the
backup's database portion refuses while a database write holds its lock, or
the gate window holds Apply while a backup runs. Ledger only until driven.
