---
title: A landing of many tracks that a restore undid is landed again one command and one gate at a time
found: at the build of R-3304, #2066, 2026-12-29.
issue: no
---

**The mechanism.** The restore and the sync name each track with `crate intake file FILE`, the one verb that adds the row of a file already in the library. It takes one file and answers one gate, and `crate intake land` refuses a folder the library owns.

**Measured cost.** Driven with one and two tracks. A restore that undid a landing of 50 names 50 commands, each with its own backup check, write and gate. Backups are kept at most five days old, so a restore to the newest undoes few landings.

**Closes when:** one verb lands every file such a restore named, in one plan behind one gate, and the two messages name it.
