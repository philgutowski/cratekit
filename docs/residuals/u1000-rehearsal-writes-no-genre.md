---
title: swipe apply's rehearsal compares the genre plans on its copy but writes none of them there
found: at the build of #1164, U1000, 2026-12-01.
issue: no
---

**The mechanism.** `swipe apply` rehearses its placement and removal on a copy of
the database with the library state redirected. The genre writes (U1000) go
through `tag set`'s `apply_set`, whose first write is the file itself and whose row
write waits on the file's read back, so they cannot be applied to a copy without
writing the real file. The rehearsal plans them on the copy and its digest must
equal the live one, which proves the plan, not the write. `tag set` itself has no
rehearsal.

**Measured cost.** None driven: the row write is `tag set`'s guarded one, read
back after the commit, and its refusal stops the pass before any row leaves. What
is not had is a rehearsal of the `GenreID` write itself on the copy.

**Closes when:** `tag set`'s row write can be rehearsed on a copy without its
file, or a decision says the plan's equality is enough. Ledger only.
