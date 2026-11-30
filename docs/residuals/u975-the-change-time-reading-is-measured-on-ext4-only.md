---
title: That a preserving copy cannot set a file's change time was measured on the container's filesystem only
found: at the review of #1105, U975, round two, 2026-11-30.
issue: no
---

**The mechanism.** `last_database_write` in `cli/fork.py` reads the later of
each database file's modification and change times, because a restore copies
the capture's modification time back and the change time it cannot set says
the file changed. That was measured on ext4 in the container. The library
drive's filesystem (APFS, or exFAT on a drive shared with another system) was
not measured, and exFAT keeps no inode change time of its own.

**Measured cost.** Unmeasured, the reachability of a rolled back database
reading as unchanged on the real drive. METHOD's fourth pattern: the
justifying number was taken on a fixture's filesystem.

**Closes when:** the modification and change time of `master.db` after a
restore are read on the real library drive at an attended sitting (named in
U975's OWED paragraph), and the check is held to what that shows.
