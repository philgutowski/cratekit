---
title: A track Tidal lists with no title or artist, moved there while a stopped sync pair's order is still to be finished, undoes an order made in rekordbox since once it reads
found: at the review of R-3108, #1926, 2026-12-26.
issue: yes
---

**The mechanism.** The sync after the stop reads the move and holds the pair as it is, keeping nothing of the move. Rekordbox is reordered and the next sync skips a side: only that one says the track was moved, beside an order made after the move, so Tidal's order leads over it once the track reads. With every track read the order made last in rekordbox leads. R-3108 mended the same end where a sync since the last whole one had already let the move lead (`pair_write._leading`); here the pair was synced whole in that order first, so what the track is judged from is the same order both ways. Not R-3110, which needs no stop.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 2, 3, 1, 4; 1 served with no title; rekordbox put to 1, 3, 4, 2 and the sync stopped after its first move; Tidal put to 4, 1, 2, 3 and synced; rekordbox put to 2, 3, 1, 4 and Tidal skipped at its gate. With 1 read again both sides ended 3, 1, 4, 2, an order nobody made, and with every track read 2, 3, 1, 4. No track is lost. Rare: it needs a stop, two orders and a skipped side before the track reads.

**Closes when:** the script above ends 2, 3, 1, 4 through `sync pair`, one with no order made in rekordbox since still ending 1, 3, 4, 2. An issue: an order a person made in rekordbox is undone and the pair said synced.
