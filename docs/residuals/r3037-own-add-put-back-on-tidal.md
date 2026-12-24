---
title: A track a stopped sync pair write itself added to Tidal, taken off both sides since and put back there, is taken off Tidal again
found: at the build of R-3037, #1848, 2026-12-24.
issue: yes
---

**The mechanism.** R-3037 tells a track put back from one taken off in rekordbox alone by a Tidal
date later than the one the stopped write read. The write's own add was not listed when it read, so
it has no date to hold the later one to, and the time of this machine's clock is no stand in: Tidal's
can run ahead of it, and the add's own date would then read as a person's. So over one stop it reads
as taken off in rekordbox alone (`plan_pair`). Over a second stop that landed part of its write
the date is held to that stop's time instead (R-3025), so there the track is kept, and one the
second stop added itself, taken off in rekordbox alone, comes back where Tidal's clock is ahead by more than
the seconds between the add and that stop.

The same holds, over one stop, for a track Tidal listed with no title as it stopped, which the write
could not read, and for one a later sync asked for, whose date that sync forgets (`_forget_dates`).

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3037. A stop whose add of 3 landed, 3 taken off
both sides and put back on Tidal nine minutes later: the next sync took it off Tidal. Added once more
after that sync, it stays. A second stop that added 4, dated 30 seconds ahead of this clock, 4 then taken off in
rekordbox alone: the next sync put it back there. A track the stop had read, then asked for
by a later sync and put back on Tidal after that: taken off, that request landed or not. How far Tidal's clock runs from a Mac's was not measured.

**Closes when:** the date Tidal gives a write's own add is kept too, read back after it where that costs
no request, and both cases are held to it. Earns an issue by the
board bar's (a): a track a person added is taken off their playlist.
