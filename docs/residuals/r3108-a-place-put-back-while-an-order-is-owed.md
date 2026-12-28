---
title: A track Tidal lists with no title or artist, put back there where it first stood while rekordbox's order is still owed, undoes an order made in rekordbox after the sync that skipped a side then
found: at the last merge of R-3108, #1926, 2026-12-28.
issue: no
---

**The mechanism.** Rekordbox's order, still owed, leads a sync that finds the track moved back to where Tidal is known to have had it (R-3161), so no write takes the move, and what that sync keeps says it may still lead (`pair_write._leading`). It then leads over an order made in rekordbox after that sync. Before R-3108 the track stood where it was first known, so it was read as not moved, and the later order led. Moved anywhere else it leads nothing now, where before R-3108 it undid the later order.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 2 served with no title; Tidal put to 2, 1, 3, 4 and rekordbox skipped at its gate; rekordbox put to 1, 2, 4, 3 and Tidal skipped; Tidal put to 1, 2, 3, 4 and rekordbox skipped; rekordbox put to 4, 2, 3, 1. With 2 read again both sides end 1, 2, 4, 3, and before R-3108, and with every track read, 4, 2, 3, 1. One random history of 1,055 comparable, where 169 end right that did not. No track is lost.

**Not mended by letting such a move go at that sync**: `test_a_move_a_sync_took_as_tidals_order_leads_over_none_made_since` has the same history with no order made in rekordbox after, where Tidal's move is the last and must lead. What the sync keeps cannot tell the two apart, since the later order is not made yet.

`test_known_wrong_an_order_made_after_one_put_back_under_an_owed_order_ends_1243_not_4231` pins it.

**Closes when:** the plan, where rekordbox's order changed since the order kept, lets a move lead that `leading` alone names no longer (`pair_plan._stood_in`), driven through `sync pair` with both histories. Ledger only, by the board bar: it needs skipped syncs and a track with no title before it, and no track, row or file is lost.
