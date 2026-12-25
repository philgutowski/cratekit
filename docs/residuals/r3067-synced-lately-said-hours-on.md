---
title: The check before the write says a pair was synced lately, and to continue, where a person added on Tidal more than six hours after that sync
found: at the second review round of R-3067, #1881, 2026-12-25.
issue: no
---

**The mechanism.** A plan that takes a row out for a track gone from Tidal has its list read again before the write,
however long ago the pair was written. Where that read says the list is old and it is not the plan's own, `pair_check` uses
the sentence for a pair synced lately and advises to continue the run.

**Measured cost.** Driven on fakes through `sync pair`: seven hours after a sync, 6 taken off on Tidal, then 7 and 6 added there while the
gate waited, the list with 7 alone served. Refused with nothing written, as it must be, but the sentence is wrong and the
continue it advises is refused in turn, since the list has gained tracks. `main` says so at once and names a new run.

**Closes when:** the sentence reads the hours, and the advice whether the list gained tracks. Ledger only: words, and one wasted continue.
