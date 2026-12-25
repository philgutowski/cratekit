---
title: The check before the write advises a continue that is refused where the old list served does not show the track a person added
found: at the build of R-3094, #1908, 2026-12-25.
issue: no
---

**The mechanism.** The advice reads what the list served holds. Where a person puts a track on Tidal while the gate waits and the
list served is the plan's own, the track is seen only by the read from further on, which answers that the list is old and not
why. The same where the track has no date, as one Tidal lists with no title has none, since an older list may show it.
And where the track was put there after the plan read that list and before the plan was held, which is as long as the rest of
the plan takes to read: its date is then from before the moment the check compares.

**Measured cost.** Driven on fakes through `sync pair`: 6 put back while the gate waited, the plan's list served. Refused with
nothing written, the step a wait and a continue, and that continue says the list gained 1 track and names a new run.

**Closes when:** the read from further on says which tracks it found. Ledger only: one wasted continue, which then says why.
