---
title: A track Tidal lists with no title or artist, moved there while a stopped sync pair's order is still to be finished, undoes the order made in rekordbox once it reads and a sync skipped a side
found: at the review of R-3108, #1926, 2026-12-26.
issue: no
---

**The mechanism.** The sync after the stop reads the move and holds the pair as it is, keeping nothing of the move. The next sync skips a side: only that one says the track was moved, so Tidal's order leads once the track reads, over the order the stop was making and over one made in rekordbox since. With every track read rekordbox's order leads. R-3108 mended the same end where a sync since the last whole one had already let the move lead (`pair_write._leading`); here the pair was synced whole in that order first, so what the track is judged from is the same order both ways. Not R-3110, which needs no stop.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 2, 3, 1, 4; 1 served with no title; rekordbox put to 1, 3, 4, 2 and the sync stopped after its first move; Tidal put to 4, 1, 2, 3 and synced; rekordbox put to 2, 3, 1, 4 and Tidal skipped at its gate. With 1 read again both sides ended 3, 1, 4, 2, an order nobody made, and with every track read 2, 3, 1, 4. No track is lost. With no order made in rekordbox after the stop it ends 3, 1, 4, 2 too, and 1, 3, 4, 2 with every track read; with no skipped side after it, right. Rare: it needs a stop, a move on Tidal and a skipped side before the track reads.

**Beside it**, in the same function and each its own fault: `r3108-a-place-put-back-after-a-write-that-sent-nothing.md` and `r3108-a-short-listing-after-a-stop.md`.

**Closes when:** the script above ends 2, 3, 1, 4 through `sync pair`, and the one with no order made in rekordbox since 1, 3, 4, 2. Ledger only, by the board bar: it needs a stopped sync, a skipped side and a track with no title before it, and no track, row or file is lost.
