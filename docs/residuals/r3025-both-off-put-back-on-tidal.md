---
title: A track a stopped sync pair write left on both sides, taken off both since and put back on Tidal before the next sync, is taken off Tidal again
found: at the build of R-3025, #1841, 2026-12-24.
issue: yes
---

**The mechanism.** The bases a stopped write that wrote rekordbox leaves hold the track on both
sides. Put back on Tidal it is held there still, and gone from rekordbox, so it reads as taken off
in rekordbox alone. Tidal's date for it, later than that write, is not asked: a track no snapshot
dated is never read as put back (`plan_pair`, R-990's rule). R-3025 reads that date where a later
stop's record stands with the first's; one stop alone, or a second only read beside it, is as it was.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3025 where one stop alone, or
a second only read beside it, is read. A first stop brought 5 into rekordbox; 5 was taken off both sides and put back on Tidal, dated then or not:
the next sync took it off Tidal. The same after a second stop with nothing known to have landed.
Added once more after that sync, it stays. NEW WITH R-3025: over a second stop that landed part of its
write the track is kept by its date, but where Tidal gives none it is taken off, which was kept
before; no producer of a track Tidal does not date was driven. With no date from Tidal nothing tells this from a track
taken off in rekordbox alone.

**Closes when:** the date is read over one stop's bases as it is over several. Earns an issue by the
board bar's (a): a track a person added is taken off their playlist.
