---
title: A row matched to a track Tidal lists with no title or artist, whose ISRC another row carries too, is put where Tidal lists it at the sync after one that skipped rekordbox
found: at the review of R-3051, #1867, 2026-12-24.
issue: no
---

**The mechanism.** R-3051 places a row no past sync linked only where its match is certain. A sync that skips rekordbox records the match as a link whatever it rests on, and a later sync of a synced pair places a row a past sync linked (R-3043) without asking again. A first sync asks again.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: 5 added on both sides of a synced pair while it does not read, row 3 carrying its ISRC as well, rekordbox skipped once; the next sync put 5 where Tidal lists it.

**Closes when:** a link says whether its match was certain. Ledger only: the place taken is the one Tidal has for the track the pair holds the row to be.
