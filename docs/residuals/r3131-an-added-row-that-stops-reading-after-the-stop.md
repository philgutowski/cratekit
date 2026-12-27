---
title: Where a sync pair stops after adding a row put in rekordbox just before a track Tidal lists with no title or artist, and Tidal then lists the row with none too at the next sync, the row goes behind that track on both sides
found: at the review of R-3131, #1954, 2026-12-27.
issue: no
---

**The mechanism.** `pair_plan._added_unsent` asks for a place only for a row that reads. One that does not is followed where Tidal lists it, which is last, as the add left it.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3131: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox before 1, a sync that stops at the add, 6 served with no title at the next and read after: both sides end 4, 3, 2, 1, 6, where they end 4, 3, 2, 6, 1 with every track read. No track is lost.

**Closes when:** the next sync keeps the place rekordbox has a row in where the stop's own add alone put it last on Tidal, whether the row reads or not. Ledger only: a track has to stop reading in the one interval after a stop.
