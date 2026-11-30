---
title: A copy made without the fork is refused at the session gates and by setup, not by a verb that writes library state without passing the gates
found: at the build of #1105, U975, 2026-11-30.
issue: no
---

**The mechanism.** The brief asks that every writing verb refuse library state
found on a volume of another identity. U975 put the check in
`session.assert_gates`, the one entry every destructive operation passes
(KTD24), and in `crate setup`. A verb that writes only library state files,
through `config.atomic_write_bytes` or a store's own lock, without opening a
gated session (a sync record, a watermark, a review answer) is not refused on
such a copy. The conservative call was the gate rather than every state
writer, since a check in the write primitive would read the volume record on
every write of every file.

**Measured cost.** Not driven: which verbs write library state on a plain copy
without reaching the gates was not enumerated. On a plain copy every database
writer, restore and backup refuses.

**Closes when:** the verbs that write library state without the gates are
listed, and each either opens a gated session or reads the volume record
before its first write, with a test per verb.
