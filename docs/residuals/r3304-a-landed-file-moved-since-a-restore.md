---
title: A track whose landed file was moved after a restore undid its landing is queued for download beside it
found: at the build of R-3304, #2066, 2026-12-29.
issue: no
---

**The mechanism.** `sync pair` finds the file of a landing a restore undid where the landing's own record says it put it (`intake.undone`), and reads the track's ISRC in that file. Moved or renamed since by hand, no record says where it is, and rekordbox's row of a landed file carries no ISRC, so nothing ties the file to the account's track.

**Measured cost.** Read in the code and driven for the restore, which counts such a file, and says the same command lands it where it is now and that a sync may download its track again. In the sync, a track a pair's job had queued still waits, as before this unit. One no sync had queued is queued for download, also as before, a second copy of a file that is in the library under another name, and landing the moved file with `crate intake file` does not stop it, since no job names the track. The deletion pass's matching rules still read such a pair as twins.

**Closes when:** `crate intake file` records the ISRC its file carries, and a sync reads a row landed by it as the track, driven with the file moved between the restore and the command.
