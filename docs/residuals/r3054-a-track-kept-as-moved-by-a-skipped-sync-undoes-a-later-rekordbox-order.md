---
title: After a sync pair that skipped a side, an order made in rekordbox since is undone once a track Tidal listed with no title or artist, moved there before that sync, reads
found: at the build of R-3054, #1870, 2026-12-25.
issue: yes
---

**The mechanism.** A sync that skips a side keeps a track it could not read as moved on Tidal (R-3042), and once it reads that move leads, whatever rekordbox's order was put to since. That is right where the sync did not know of the move. Since R-3054 it does: it counted the move, let Tidal's order lead by it, and a rekordbox order made after is the newer one, as it is with every track read. The rule is older than R-3054 and `test_a_place_rekordbox_was_skipped_for_still_leads` pins it, but R-3054 reaches it from more histories, since a counted move is now kept where Tidal had been put to rekordbox's order around the track. Not the owed order undone in the other residual of this card, where rekordbox was left as it was.

**Measured cost.** Driven on fakes through `sync pair`. On `main` at `b5705c95f`: a pair synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal, rekordbox skipped at its gate; rekordbox put to 3, 1, 4, 2 and skipped again; 4 reads, and the next sync puts both sides to 3, 1, 2, 4. With every track read they end 3, 1, 4, 2. No track is lost.

**Three scripts R-3054 made end this way**, as they stood in `tests/test_sync_pair_order_since.py`, each then followed by `"unread", "syncs", "syncs", "syncs"`. Their openings there now skip rekordbox once more, before its first order, so each still reaches the state it pins.
- `("unread 1", "account 2134", "rekordbox 3124", "skips rekordbox", "rekordbox 2314", "move 2", "account 1234", "rekordbox 2341", "skips rekordbox", "rekordbox 3241", "move 1")`, of `test_a_track_put_back_after_the_stop_is_told_from_one_its_moves_put_there`: ends 1324, was and should be 3241.
- `("unread 4", "account 4123", "rekordbox 2134", "skips account", "rekordbox 3214", "move 1", "account 2134", "syncs", "rekordbox 2314", "skips rekordbox", "rekordbox 1324")`, of `test_a_track_put_back_leads_for_no_order_a_later_sync_kept`: ends 4231, was and should be 1324.
- `("unread 4", "account 1243", "rekordbox 1342", "skips rekordbox", "rekordbox 3142", "move 1")`, of `test_a_move_is_kept_where_a_stop_took_the_rest_past_it`: ends 3124, was and should be 3142.

`main` ends each the same wrong way when it is driven to the state the branch reaches.

**Recheck with it, three histories of the fuzz that end otherwise than on `main`.** In each a person both moved the track on Tidal and reordered rekordbox since the last sync, so Tidal's order leads by the standing rule. That they are right is a judgement: with every track read an earlier sync had already put the track there, and the script ends as `main` does. Rekordbox's order, then Tidal's, at each sync:
- Seed 1049, 4 not read: 1234 and 1234; 4123 and 1234; 3421 and 4123. Ends 4123, on `main` 3421.
- Seed 1069, 2 not read: 1234 and 4213; 2413 and 4213; 1432 and 2413 with Tidal skipped. Ends 2413, on `main` 1432.
- Seed 1096, 1 and 2 not read: 1243 and 2341; 1342 and 2341; 1234 and 3241 with Tidal skipped. Ends 3241, on `main` 1234.

**Closes when:** a move the skipped sync itself counted leads over no rekordbox order made after that sync, driven through `sync pair` with and without a stop, and one it did not know of still leads. An issue: the order a person made is undone and the pair said synced.
