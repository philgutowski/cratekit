---
title: A fork stopped between the drive's rename and its first record leaves a renamed empty drive, by any refusal of the checks made again after the rename
found: at the build of #1117, U981, 2026-11-30, widened at review round one.
issue: no
---

**The mechanism.** The rename is the fork's first write, before the fork
record, so every path the fork writes is under the final mount. Several refusals
can follow it before the record: the drive not found again by its identity, a name the
drive reads back other than as given (a FAT volume upper cases, for one,
which the name rule refuses beforehand), and every refusal of the checks made
again where the drive is mounted now (the target's gates, the restore plan,
which lists the snapshot on the remote, and the state). Each leaves the
drive renamed and empty, with no fork record, so a rerun is a new fork: it
asks again, and the name before the rename is no longer known to it.

**Measured cost.** Driven with injected seams: nothing is transferred and the
drive is empty. The cost is the lost "before" name in the report of the rerun.

**Closes when:** the live sitting (A245, #1108) shows the real `diskutil
rename` and remount never take these paths, or a pre rename note is written
to the drive. Ledger only.
