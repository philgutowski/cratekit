---
title: An earlier Tidal order put back while Tidal serves the playlist without one of its tracks is still undone six hours after a stopped sync pair's moves were finished
found: at the review of R-3061, #1875, 2026-12-24.
issue: no
---

**The mechanism.** A list served short of a track does not say where the rest stands, so past the six hours it is judged as it was (`pair_plan._since_finished`). A sync that skips a side while it is short keeps an order pieced together from the list and what was known, and the hours end there, so the whole list, once served, is not read as a person's either.

**Measured cost.** Driven on fakes through `sync pair`: finished as 4, 3, 2, 1, seven hours on, Tidal put to 2, 1, 3, 4 with 2 not listed for three syncs that skipped rekordbox, then listed again: both sides end 4, 3, 2, 1, as before R-3061. No track is lost.

**Closes when:** a sync served short, one side skipped, keeps the order it knew and its hours, and the first whole lists after it are judged against that. Ledger only: it needs a short list at the syncs beside the reorder.
