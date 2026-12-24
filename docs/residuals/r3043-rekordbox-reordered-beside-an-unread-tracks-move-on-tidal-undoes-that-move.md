---
title: Where only a track Tidal lists with no title or artist was moved on Tidal and rekordbox was reordered too, rekordbox's order leads, and once the track reads the move made on Tidal is undone
found: at the last fuzz of R-3043, #1855, 2026-12-24.
issue: yes
---

**The mechanism.** Which side changed its order is told from the tracks that read, so a move of one that does not alone is no change of Tidal's order, and one made in rekordbox leads (`pair_merge.merge`). Were it seen, both sides would have changed and Tidal's would lead, as it does where another track moved as well. The snapshot then moves with the sides apart on that track, which reads as a place rekordbox gave it. R-3043 changes only what Tidal's order does where it leads, as its card asks, and what R-3042 keeps of such a move is kept only where a side was skipped. Not R-1404, R-1414 or R-1415, which are pairs whose account order is never written.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`, no side skipped: a pair synced as 1, 2, 3, 4; 1 served with no title and put last on Tidal, at 2, 3, 4, 1, and rekordbox put to 1, 2, 4, 3. The sync left rekordbox at 1, 2, 4, 3 and Tidal at 2, 4, 1, 3, and with 1 read again the next put Tidal to 1, 2, 4, 3. No track is lost.

**Closes when:** a move on Tidal of a track with a row in the pair that does not read counts as a change of Tidal's order, driven through `sync pair`, and one the sync's own order made does not. An issue: an order a person made on Tidal is undone and the pair said synced.
