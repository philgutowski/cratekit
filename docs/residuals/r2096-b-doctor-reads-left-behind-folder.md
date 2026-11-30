---
title: Doctor's backup rows and the status glance read a folder an ejected volume left behind as never recorded, since they ask only the read rule
found: at the review of #1097, R-2096, 2026-11-30.
issue: no
---

**The mechanism.** R-2082 gated doctor's backup rows (`cli/doctor_backup.py`)
and the glance's `backup` (`cli/status_glance.py`) on
`preflight.library_state_is_readable`. `crate session ack` now also asks the
write rule, whose refusal of a folder in an empty mount slot on the system's
own disk is the only signal for that folder where no identity is read. The
two report surfaces do not ask it, so they read the leftover folder as a
library with no backup record.

**Measured cost.** Driven at review round two on Linux, a real tmpfs at
`/media/NAME` unmounted to leave the folder: doctor and the glance say the
portions were never recorded while `session ack` refuses the same root as
the volume. Not produced on a Mac with the identity recorded, where the
leftover folder reads `foreign_volume` and both surfaces already say the
record could not be read.

**Closes when:** the two rules and the mount folder exception the
acknowledgment composes move into `core.preflight` as one question, and
doctor's backup rows and the glance ask it. Ledger only: a report on a
platform with no identity adapter.
