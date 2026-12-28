---
title: A track Tidal lists with no title or artist, put back there after a sync pair whose write stopped before its first move, loses that order once it reads where a sync since skipped a side
found: at the second review of R-3108, #1926, 2026-12-26.
issue: no
---

**The mechanism.** With a stopped write in hand a sync lets go of a track that stands where it was last known before the stop, since that write's own moves may have put it there (`pair_write._leading`, where `PairPlan.stop_ways` is not empty). A write that stopped before its first move has the order it began in as its one way, so it is asked the same, though it moved nothing. The end is what it was before R-3108. Kin to R-3096.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3108: a pair synced as 1, 2, 3, 4; 1 served with no title; Tidal put to 2, 3, 1, 4 and rekordbox skipped at its gate; rekordbox put to 3, 2, 1, 4 and the sync stopped before its first move; Tidal put to 1, 2, 3, 4 and Tidal skipped at its gate. With 1 read again both sides ended 3, 2, 1, 4, and with every track read 1, 2, 3, 4. With no skipped sync after the stop it ends right. No track is lost.

**Tried at the review, each driven and none safe.** Asking whether a stop sent any move mends this and breaks five of 22 histories that end right; asking whether the stop has more than one way is wrong where every move had landed; asking whether the track stands as a way has it undoes R-3108's rule.

**Beside it**, in the same function and each its own fault: `r3108-a-move-read-while-a-stopped-write-is-in-hand.md` and `r3108-a-short-listing-after-a-stop.md`.

**Closes when:** the script above ends 1, 2, 3, 4 through `sync pair`, `test_a_move_a_sync_took_as_tidals_order_leads_over_none_made_since` holding. Ledger only, by the board bar: it needs a stopped sync, a skipped side and a track with no title before it, and no track, row or file is lost.
