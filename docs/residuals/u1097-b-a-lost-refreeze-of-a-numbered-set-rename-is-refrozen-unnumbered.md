---
title: A set renamed with a number whose job refreeze was lost is refrozen on the unnumbered name by a rerun of playlist redate
found: at the fix of round one of #1452, U1097, 2026-12-10.
issue: no
---

**The mechanism.** `redate._landed` finishes a set whose rename landed while its
jobs were left on the old name by refreezing them on the new name with no
number, since nothing then records which number the rename took. A set renamed
`... may 26 2`, because another playlist already held `... may 26`, whose job's
refreeze then failed, is refrozen on `... may 26`, the other playlist's name.

**Measured cost.** Not driven: it needs the job store's write to fail after the
rekordbox commit, set by set after its account playlist, on a set that took a
number. The account half now refreezes each set before the next, which narrows
it to a failure of the job store itself.

**Closes when:** the rename records its numbered name (on the session record or
the job) and the rerun reads it. Ledger only.
