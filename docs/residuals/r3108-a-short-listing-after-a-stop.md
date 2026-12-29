---
title: Two tracks Tidal lists with no title or artist, moved there after a sync pair that stopped, lose that order once they read where the next sync skipped a side and Tidal listed the playlist short of another track
found: at the build of R-3108, #1926, 2026-12-26.
issue: no
---

**The mechanism.** With a stopped write in hand `pair_write._leading` lets go of a move the first known order does not show, since the stop's own moves may read as one. Where Tidal lists the playlist short, a move past the track left out cannot be seen, so a person's own move reads the same and is let go too. Told the other way, one not read put back on Tidal then would undo an order made in rekordbox later. The two read the same off a short listing, so no rule asked there tells them apart.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 2 and 3 served with no title; Tidal put to 2, 3, 1, 4 and rekordbox skipped at its gate; rekordbox put to 4, 1, 2, 3 and the sync stopped before its first move; Tidal put to 2, 1, 4, 3 and Tidal skipped at its gate, its playlist served without 4. With 2 and 3 read again both sides ended 4, 1, 2, 3, and with every track read, and before R-3108, 2, 1, 4, 3. One of 247 comparable histories made of a stop and a short listing; R-3108 mends 27 of them. No track is lost. The short listing is a fake's: whether Tidal serves one in the sync after a stop is not measured.

**Beside it**, in the same function and each its own fault: `r3108-a-move-read-while-a-stopped-write-is-in-hand.md` and `r3108-a-place-put-back-after-a-write-that-sent-nothing.md`.

**Closes when:** the script above ends 2, 1, 4, 3 through `sync pair`, `test_a_short_listing_after_a_stop_says_no_move_was_made_since` holding. Keeping nothing of an unread track off a short listing, and judging it at the next whole one, is the way to try. Ledger only, by the board bar: it needs a stopped sync, a skipped side and a track with no title before it, and no track, row or file is lost.
