---
title: A track Tidal lists twice is dated by its first copy alone, so a sync pair about to take it off refuses where that copy went first, and misses a second copy a person added
found: at the build of R-3065, #1880, 2026-12-25.
issue: no
---

**The mechanism.** The listing gives each track one date, its first copy's (`intake/cli._added_dates`). Once that copy is off, the
copy left gives its own, which the check before the write (`pair_check._put_back`) reads as a put back where it is later. A removal goes by
fifty places a request, so a stop parts the two copies where a request boundary falls between them and the second request fails. A person who
takes the first copy off on Tidal between the gates and the write parts them as well. The other way round, a second copy a person adds while the
first is still listed is not told, since the date given is the first one's, and both are taken off, as before R-3065.

**Measured cost.** Driven on fakes through `sync pair` with one place a request: the continue is refused with nothing written, where before
R-3065 it finished. A new sync then takes the copy left off where Tidal dates it before the last whole sync. Where it was added since, the new sync
keeps it and puts the track back in rekordbox. The refusal loses nothing. The copy missed was driven too, and ends as it did before.

**Closes when:** the plan keeps each copy's date. Ledger only: it costs a new sync, and a removal made again.
