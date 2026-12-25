---
title: After a sync pair stopped at its adds with an order still owed to Tidal, a person's change there of those adds among themselves is undone by the next sync
found: building R-3076, #1894, 2026-12-25.
issue: no
---

**The mechanism.** R-3076 tells a person's move of a track a stopped sync was adding by where it stands: an add lands last, so one before a track that sync read there was moved. Two of its own adds changed with each other both still stand after every track it read, and in which order Tidal puts the tracks of one request, or of one that failed part way, was never measured, so that order is read as Tidal's and the owed one is sent. The same before R-3076.

**Measured cost.** Driven on fakes through `sync pair`. A pair synced as 1, 2, 3; 4 and 5 added and rekordbox put to 3, 4, 2, 5, 1; both adds landed and the sync stopped there, rekordbox applied or skipped; Tidal put to 1, 2, 3, 5, 4: the next sync left both sides 3, 4, 2, 5, 1. No track is lost, and a move of either past any other track leads.

**Closes when:** a sitting shows in which order Tidal puts the tracks of one add, and a stop's adds standing in another read as moved by a person. Ledger only: it needs two new tracks changed only with each other between a stop and the next sync.
