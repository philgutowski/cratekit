---
title: A track a sync asked Tidal for itself where no date of that add could be read, taken off both sides and put back on Tidal within ten minutes, is taken off there again
found: at the build of R-3059, #1873, 2026-12-24.
issue: no
---

**The mechanism.** What is left of R-3059. A sync's own add is held to the date Tidal's answer gave it. Where there is
none, the ten minutes of R-3046 stand: the answer was lost, the track was left out of it and found by the read
back, the playlist was served from before the add or gave no date, or the add was one of a second or later
request, after 100 tracks, that failed, where the adapter does not tell one never sent from one in doubt.

**Measured cost.** Driven on fakes through `sync pair`: put back on Tidal two minutes on, the next sync takes the
track off there, as before R-3059, and added once more after that it stays.

**Where the date could be had.** A read back lists each track with its own date, and so does the next sync's listing while the
track stands on both sides. Neither is held.

**Closes when:** those dates are held in place of the ten minutes. Ledger only: it needs a lost answer or a stale
one, and then three acts inside ten minutes.
