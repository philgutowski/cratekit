---
title: intake missing --run with a run no pass carries writes a list whenever earlier playlists owe something
found: at the review of the U1113 branch, round one, 2026-12-11.
issue: no
---

**The mechanism.** U1113 lets `intake missing --run RUN_ID` list a run that
queued no intake job of its own when the leftovers log or a held playlist owes
anything, so a quiet pass still takes them. Nothing checks that `RUN_ID` is a
run `sync all` recorded, since the listing lives in the intake layer and the
run records are the shell's, so a mistyped run writes `RUN_ID_synced.list.json`
where the base refused it as `job-unknown`.

**Measured cost.** Driven at review (`intake missing --run not-a-run-at-all`
exits 0 and writes the list). Nothing is downloaded or landed without a
further command naming that list, and `sync land` passes only the run it got
from `sync all`.

**Closes when:** a run with no intake job is listed only when the run record
says `sync all` made it, read through a core seam the intake layer may import.
Ledger only: a list nobody downloads costs nothing.
