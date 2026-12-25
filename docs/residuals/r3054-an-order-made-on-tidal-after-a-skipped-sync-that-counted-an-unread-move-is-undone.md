---
title: After a sync pair that counted a track's move on Tidal while it had no title or artist and skipped rekordbox, an order made on Tidal is undone where rekordbox is reordered too
found: at the review of R-3054, #1870, 2026-12-25.
issue: yes
---

**The mechanism.** What a skipped sync keeps of a track it could not read (`pairs.OrderLeft`, R-3042) says that it was moved, or that its place says nothing, though the sync counted the move and knew where the track stood (R-3054). So the next sync does not judge a later move of it, or of one it passed, against the order it was left in, reads Tidal as not reordered, and rekordbox's order leads. The same record, read the other way round, is the residual `docs/residuals/r3054-a-track-kept-as-moved-by-a-skipped-sync-undoes-a-later-rekordbox-order.md`, where rekordbox's order is the one undone; one change to what is kept mends both.

**Measured cost.** Driven on fakes through `sync pair`, the pair synced as 1, 2, 3, 4, with no stopped sync. In each both sides were reordered since the skipped sync, so Tidal's order should lead, as it did on `main` at `39840ad07` and does with every track read. No track is lost, and the pair is said to be synced.
- *One not read, put back as it reads.* `("unread 3", "rekordbox 2431", "account 1243", "skips rekordbox", "unread", "account 1234", "rekordbox 2143", "syncs")`: ends 2143, should be 1234. Put back while it still does not read, or moved elsewhere, it ends right. `test_known_wrong_a_track_moved_unread_and_put_back_as_it_reads_is_no_order_on_tidal` pins it.
- *Two not read that passed each other.* `("unread 34", "rekordbox 2143", "account 4123", "skips rekordbox", "account 4132", "rekordbox 2413", "syncs")`: ends 2413, should be 4132. With a second skipped sync at the end, `("unread 13", "account 2341", "rekordbox 1432", "skips rekordbox", "account 3241", "rekordbox 4321", "skips rekordbox")`: ends 3412, should be 3241. `test_known_wrong_a_move_of_the_other_of_two_unread_tracks_that_passed_is_undone` pins the first.

`main` ends each the same wrong way when it is driven to the same kept state: the first with no rekordbox order before the skipped sync, and the same for the third.

**How often.** Of 999 random histories of up to two skipped syncs, one or two tracks not read and both sides reordered, R-3054 ended 216 better than `main` and 3 worse: two were the second shape, and the third passed through the first.

**Depends on** the residual `docs/residuals/r3054-a-track-kept-as-moved-by-a-skipped-sync-undoes-a-later-rekordbox-order.md`, whose issue comes first: one fix serves both. The whole one of its two tested starts ends all three scripts above right; the narrow one, which ended all 45 of its two skip histories right, ends none of these. `test_a_track_moved_unread_and_put_back_does_not_undo_an_order_made_since` pins the end of the first shape's kin and is one of those that start changes.

**Closes when:** each script above ends as it should through `sync pair`, the tests that pin them changed to say so, and a put back that no sync counted still leads nothing. An issue: the order a person made on Tidal is undone and the pair said synced.
