---
title: A track Tidal lists twice, one copy taken off by a sync pair that stopped before the other, refuses the continue where the copy left has the later date
found: at the build of R-3065, #1880, 2026-12-25.
issue: no
---

**The mechanism.** The listing gives each track one date, its first copy's (`intake/cli._added_dates`). Once that copy is off, the
copy left gives its own, which the check before the write (`pair_check._put_back`) reads as a put back where it is later. A removal goes by
fifty places a request, so the two copies are parted only where a request boundary falls between them and the second request fails.

**Measured cost.** Driven on fakes through `sync pair` with one place a request: the continue is refused with nothing written, where before
R-3065 it finished. A new sync then takes the copy left off where Tidal dates it before the last whole sync. Where it was added since, the new sync
keeps it and puts the track back in rekordbox, and one more removal there holds. Nothing is lost.

**Closes when:** the plan keeps each copy's date. Ledger only: it costs a new sync, and at most one more removal.
