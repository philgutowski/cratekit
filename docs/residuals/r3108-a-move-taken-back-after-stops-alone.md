---
title: After sync pairs that stopped and none that skipped a side, a move on Tidal of a track with no title or artist that a write of ours put back undoes an order made in rekordbox since
found: at the last review of R-3108, #1926, 2026-12-28.
issue: no
---

**The mechanism.** `pair_write._leading` lets go of a move whose track stands, in the order kept, where it was last known, only at a sync that skips a side after one that did (`held.side_skipped`), since after stops alone R-3102 keeps a move the stops' own moves carried the rest past. At the first skipped sync after a stop the older move is kept too.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3108: a pair synced as 1, 2, 3, 4; 3 served with no title; rekordbox put to 3, 2, 1, 4 and the sync stopped after its first move; Tidal put to 1, 3, 2, 4 and synced; rekordbox put to 1, 4, 3, 2 and rekordbox skipped at its gate; rekordbox put to 1, 3, 4, 2. With 3 read again both sides end 1, 4, 2, 3, and with every track read 1, 3, 4, 2. Of 370 histories 6 end wrong so that end right without `held.side_skipped`, and none the other way. No track is lost.

**Closes when:** that half is dropped and the script ends 1, 3, 4, 2. Two tests change their end then, `test_a_move_made_before_or_after_a_stop_alone_leads_as_it_did` (its sixth script, 1243, where with every track read it ends 4231) and `test_a_move_of_a_track_not_read_leads_after_stops_alone` (its tenth, 2413, which has no run with every track read to say). Ledger only, by the board bar: it needs a stopped sync, a skipped side and a track with no title before it, and no track, row or file is lost.
