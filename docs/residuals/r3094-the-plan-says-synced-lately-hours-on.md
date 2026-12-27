---
title: A pair left out of a plan over an old list is said to be synced lately where its last sync is hours or days past
found: at the build of R-3094, #1908, 2026-12-25.
issue: yes
---

**The mechanism.** A pair that lacks a track a sync put on Tidal has its list read again at the plan however long ago that
sync was (R-3067). Where that read says the list is old, the plan leaves the pair out in the sentence for a pair synced under
six hours ago. R-3094 put the hours into the check before the write alone.

**Measured cost.** Driven on fakes through `sync pair`: seven hours after a sync, 6 taken off on Tidal, 7 and 6 added there,
the list with 7 alone served. The pair is left out, as it must be, and the step named is right, but the message says it `was
synced lately`. The new run R-3094's refusal names says so too while the old list is still served.

**Closes when:** the plan's sentence says the hours past six, as the check's does. Earns an issue: it tells a person something false.
