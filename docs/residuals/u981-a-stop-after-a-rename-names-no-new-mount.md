---
title: A fork stopped after a rename by rekordbox opening or the database changing names no new mount, and the rerun at the old target is told to mount a mounted drive
found: at the review of #1117, U981, round two, 2026-11-30.
issue: no
---

**The mechanism.** After a rename the drive is mounted at a new path. A
failed transfer's refusal names it (the music half in its message, the
database half in its step, quoted for a shell). Two other stops do not:
`rekordbox-running`, a carried slug whose steps `_engine` replaces with the
reservation's remediation, and the database changed during the copy, whose
steps are the backup's. A rerun with the old `--target` then refuses as a
directory that does not exist, with the step to mount the drive.

**Measured cost.** Driven at review round two with `source`, each of five
stops: two name nothing. Each sentence is true alone; the person finds the
drive under its new name in Finder.

**Closes when:** every refusal after the rename carries the mount it was made
at. Ledger only.
