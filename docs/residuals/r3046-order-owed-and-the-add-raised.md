---
title: A track put back in rekordbox among others, whose own add landed and raised as a sync of both sides, comes back once taken off in rekordbox where Tidal dates it later than that stop
found: at the review of R-3046, #1859, 2026-12-24.
issue: no
---

**The mechanism.** With an order owed, the stopped write keeps its own record of what each side held (R-3011), which is
read in place of the snapshot. The track was not on Tidal as it read, so nothing there dates it, and only the
time that write asked says whose add it is (R-3026): a later date reads as a person's. The date the
snapshot holds (R-3046) is not asked. R-3045's, for a track the snapshot also held.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3046. 5 off both sides, back in rekordbox placed second, a
sync of both sides whose add landed and raised, 5 off in rekordbox: with Tidal's clock 60 seconds ahead it came back
on both sides; dated five seconds before the stop it stayed off.

**Closes when:** that write's own time is held to the same ten minutes. Ledger only, beside R-3045: it needs a
clock ahead, and taking the track off once more holds.
