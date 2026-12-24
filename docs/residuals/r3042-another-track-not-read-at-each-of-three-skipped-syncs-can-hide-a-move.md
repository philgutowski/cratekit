---
title: Where Tidal does not name another track at each of three sync pairs in a row that skipped a side, a move on Tidal can read as one already taken
found: at the fuzz of R-3042's second fix round, #1854, 2026-12-24.
issue: no
---

**The mechanism.** R-3042 tells whether a track not read was moved from the tracks beside it, by the fewest moves that explain where it stands. Where those beside it were themselves not read a sync earlier, they are placed where they were last known to stand, and a move of one past the track can then be explained by an earlier one a sync took (`pair_write._unseen`).

**Measured cost.** Driven on fakes through `sync pair`, two of 60 random sequences where the track not read changed at nearly every sync, none of 60 where whole syncs came between, and `main` kept Tidal's order in both. A pair synced as 1, 2, 3, 4; 3 unread and 4 put before it on Tidal, rekordbox skipped; 1 and 4 unread, rekordbox put to 1, 4, 2, 3 and 2 put last on Tidal, Tidal skipped; 2 unread and 3 put last on Tidal, rekordbox skipped; rekordbox put to 4, 3, 2, 1 and all read again: the next sync left both sides 4, 3, 2, 1, where 3's own move was to lead. The order it leaves is the last one made in rekordbox. No track is lost. Whether Tidal changes which track it does not name from one sync to the next is not measured.

**Closes when:** what is kept says of each two tracks whether a sync read both since either was moved. Ledger only while no such change of the tracks Tidal does not name is seen.
