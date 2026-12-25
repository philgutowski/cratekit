---
title: After a sync pair that skipped a side, an order made in rekordbox since is undone once a track Tidal listed with no title or artist, moved there before that sync, reads
found: at the build of R-3054, #1870, 2026-12-25.
issue: yes
---

**The mechanism.** A sync that skips a side keeps a track it could not read as moved on Tidal (R-3042), and once it reads that move leads, whatever rekordbox's order was put to since. That is right where the sync did not know of the move. Since R-3054 it does: it counted the move, let Tidal's order lead by it, and a rekordbox order made after is the newer one, as it is with every track read. The rule is older than R-3054 and `test_a_place_rekordbox_was_skipped_for_still_leads` pins it, but R-3054 reaches it from more histories, since a counted move is now kept where Tidal had been put to rekordbox's order around the track. Not the owed order undone in the other residual of this card, where rekordbox was left as it was.

**Measured cost.** Driven on fakes through `sync pair`, the pair synced as 1, 2, 3, 4. On `main` at `39840ad07`: 4 served with no title and put before 3 on Tidal, rekordbox skipped at its gate; rekordbox put to 3, 1, 4, 2 and skipped again; 4 reads, and the next sync puts both sides to 3, 1, 2, 4. With every track read they end 3, 1, 4, 2. No track is lost, and the pair is said to be synced.

**R-3054 reaches it with no stop where `main` did not.** `("unread 1", "rekordbox 1324", "account 2134", "skips rekordbox", "rekordbox 3214", "skips account")`, then 1 reads: ends 2134, on `main` and with every track read 3214. Over 1,180 random histories, and 144 more of stops with adds and removals, before R-3053 was merged in, R-3054 ends 200 better than before it and 8 worse, this one, the second below or the standing rule at the foot in each.

**Why it was not mended there.** A build that kept such a track as moved no longer once rekordbox's later order led a sync was tried on #1870 and taken out: it changed the pinned end of 23 cases of R-3042's tests in `tests/test_sync_pair_order_since.py`, `test_a_move_of_a_track_unread_at_the_skipped_sync_leads_once_it_reads` first among them, since the rule those pin is that such a move leads. What to change is which moves that rule is for.

**Three scripts of that file that R-3054 made end otherwise**, as they stood there, each then followed by `"unread", "syncs", "syncs", "syncs"`. Their openings there now skip rekordbox once more, before its first order, so each still reaches the state it pins.
- `("unread 1", "account 2134", "rekordbox 3124", "skips rekordbox", "rekordbox 2314", "move 2", "account 1234", "rekordbox 2341", "skips rekordbox", "rekordbox 3241", "move 1")`, of `test_a_track_put_back_after_the_stop_is_told_from_one_its_moves_put_there`. Its `"move 2"` now stops nothing, since Tidal's order leads there, so the helper refuses it: drive `"syncs"` in its place. Ends 1324, on `main` too, and with every track read 3241.
- `("unread 4", "account 1243", "rekordbox 1342", "skips rekordbox", "rekordbox 3142", "move 1")`, of `test_a_move_is_kept_where_a_stop_took_the_rest_past_it`: ends 3124, on `main` and with every track read 3142.
- `("unread 4", "account 4123", "rekordbox 2134", "skips account", "rekordbox 3214", "move 1", "account 2134", "syncs", "rekordbox 2314", "skips rekordbox", "rekordbox 1324")`, of `test_a_track_put_back_leads_for_no_order_a_later_sync_kept`. ANOTHER MECHANISM: the skipped sync took the move, and the sync that finished the stopped order kept 4 as moved after the person had put it back last. Ends 4231, an order nobody made, on `main` and with every track read 1324.

`main` ends each the same wrong way when it is driven to the state R-3054 reaches.

**Recheck with it, three histories of the fuzz that end otherwise than on `main`.** In each a person both moved the track on Tidal and reordered rekordbox since the last sync, so Tidal's order leads by the standing rule. That they are right is a judgement, not a check that passed: the fuzz moves a track to a place in the list as it then stands, so with every track read an earlier sync had already put it there, and that run ends as `main` does. Driven with the orders as listed instead, seed 1096 with every track read ends as R-3054 does. Rekordbox's order, then Tidal's, at each sync:
- Seed 1049, 4 not read: 1234 and 1234; 4123 and 1234; 3421 and 4123. Ends 4123, on `main` 3421.
- Seed 1069, 2 not read: 1234 and 4213; 2413 and 4213; 1432 and 2413 with Tidal skipped. Ends 2413, on `main` 1432.
- Seed 1096, 1 and 2 not read: 1243 and 2341; 1342 and 2341; 1234 and 3241 with Tidal skipped. Ends 3241, on `main` 1234.

**Closes when:** a move a skipped sync itself counted leads over no rekordbox order made after that sync, with and without a stop, a track put back since is not kept as moved by the sync that finishes a stopped order, and one no sync knew of still leads, each script above driven through `sync pair` to the end with every track read. An issue: the order a person made is undone and the pair said synced.
