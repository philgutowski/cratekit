---
title: Where Tidal withdrew a track and listed it again last with no title or artist, and a row a sync that skipped rekordbox added is put before another such track, the returned track's row goes behind that row on both sides once it reads
found: at the review of the merge of R-3130, #1953, 2026-12-29.
issue: no
---

**The mechanism.** R-3099 keeps a returned track's row in its place in rekordbox once it reads. `pair_plan._with_rows_left` then puts a row that reads behind any track the last whole sync did not hold that Tidal lists ahead of it, unless a person gave the row that place while its track did not read (R-3114). It takes the row our own skipped sync added for a person's. Before R-3130 that row stood behind the unread track, and the returned one never met it.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 3, 1, 4, 2 with 1 served with no title; 3 withdrawn, a whole sync, 3 listed again last with no title; 5 added in rekordbox just before 1, rekordbox skipped, 3 read again, then a whole sync. Both sides end 5, 3, 1, 4, 2. With every track read they end 3, 5, 1, 4, 2, and before R-3130 they ended 3, 1, 5, 4, 2, which is no nearer. The review saw it in 18 of 36 histories written for it, neither end right in any of the 18, and in 5 of 440 random ones with a track withdrawn. No track is lost.

**Closes when:** the script above ends 3, 5, 1, 4, 2 through `sync pair`, a track a person added on Tidal still ahead of the row. Asking `_with_rows_left` to place a returned row as it does a given one mended all 24 of the 36 that differed, in a scratch copy with no suite run on it. Ledger only, by the board bar: it needs a skipped sync and a track with no title before it, and no track, row or file is lost.
