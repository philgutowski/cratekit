---
title: A library recovered onto a replacement drive after only one backup cannot claim its own mirror, since the mirror never carried its record of backups
found: at the review of #1107, U977, round two, 2026-11-30.
issue: no
---

**The mechanism.** The mirror carries the files fact only from the second
transferring backup on, since the fact is written after each sync and rides
the next one. A library whose drive dies after its first backup is recovered
by `crate restore bare-metal` with no fact; `crate setup --volume-id` then
refuses the mirror marked for the lost drive's identity, and once the person
deletes the markers as the refusal says, the mirror is unmarked, holds files
and is vouched for by nothing, so setup, doctor and backup refuse it as
unmarked. The way on is an empty folder, which uploads the library again.
The refusal, the reserved steps and the guide now say so rather than promise
the claim. No product path moves a marker, the conservative call: a library
made by forking another and keeping its record could use one to take the
first library's mirror.

**Measured cost.** Driven at round two on the local remote fake: one full
backup, two skips, the restore's own mirror command onto a new drive, a new
identity, setup refused, markers deleted, setup refused again. A second
transferring backup before the drive died closed it in two histories driven.
The cost is one re-upload of the library, only for a drive lost after its
first backup since U977.

**Closes when:** a recovery from the mirror records which library it
recovered, so the recovered library's claim rests on the recovery rather than
on a fact the mirror may not carry; asked of Phillip on the card. Ledger only.
