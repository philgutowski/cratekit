---
title: After a sync pair stopped at its add with an order still owed to Tidal, a person's move there of that track past only tracks a sync added since the last whole one is undone by the next sync
found: building R-3076, #1894, and at its review round one, 2026-12-25.
issue: no
---

**The mechanism.** R-3076 tells a person's move of a track a stopped sync was adding by where it stands: an add lands last, so one before a track that sync read there was moved. A track the same sync added itself says nothing, since in which order Tidal puts and dates the tracks of one request was never measured, and what a sync is known to have added since the snapshot is kept without saying which sync it was. So a move past those alone reads as no move, and the owed order is sent. A pair no sync has finished yet is as it was too, whatever track was passed, with no snapshot to say which dates are from an older list; that was not driven. The same before R-3076.

**Measured cost.** Driven on fakes through `sync pair`. A pair synced as 1, 2, 3; 4 and 5 added and rekordbox put to 3, 4, 2, 5, 1; both adds landed and the sync stopped there, rekordbox applied or skipped; Tidal put to 1, 2, 3, 5, 4: the next sync left both sides 3, 4, 2, 5, 1. No track is lost, and a move of either past a track that was there before leads.

**Closes when:** a sitting shows in which order Tidal puts and dates the tracks of one add, and a stop's add standing before another reads as moved by a person where that order says so. Ledger only: it needs new tracks changed only with each other between a stop and the next sync.
