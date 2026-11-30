---
title: Doctor fails backup.destinations for a library whose drive is unplugged before its first marked backup, saying the record names no backup
found: at the review of #1107, U977, round one, 2026-11-30.
issue: no
---

**The mechanism.** `doctor_backup._check_backup_destinations` reads the files
fact from the library's state folder. With the drive unplugged the fact
cannot be found, so an unmarked mirror holding files reads as no record and
the check fails, telling the person to name an empty folder. The backup
itself refuses `library-root-absent` first, correctly.

**Measured cost.** Driven at the check function, not the verb: a false
instruction in doctor, for a library that has not backed up since U977 and
whose drive is unplugged. It ends at that library's first marked backup.

**Closes when:** the check says the record could not be read when the library
root is absent. Ledger only.
