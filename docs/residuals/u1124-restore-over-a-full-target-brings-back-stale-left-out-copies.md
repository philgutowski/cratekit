---
title: A restore into a target that already holds a left out folder copies the mirror's older copies over it
found: at the review of #1541, U1124, 2026-12-16.
issue: no
---

**The mechanism.** U1124 decided that the restore mirror keeps the library's
own excludes, so `crate restore run --from-backup` brings back whatever the
mirror holds of a folder `backup.exclude` names. That copy can be months old,
since the backup stopped sending the folder. Into a target that already holds
the folder, `rclone copy` replaces a newer file whose size or time differ with
the mirror's older one, and brings back files deleted since.

**Measured cost.** Not driven: the container has no rclone. The GUIDE's
restore examples restore into an empty target, where nothing newer exists to
replace; whether a restore into a full target is reachable was not measured.

**Closes when:** the restore mirror leaves out a folder the target already
holds and `backup.exclude` names, or says so in its plan. Ledger only: the
documented use restores into an empty target.
