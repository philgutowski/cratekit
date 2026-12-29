---
title: Where a pair's first sync skips rekordbox, a row standing in rekordbox just before a track Tidal lists with no title or artist goes behind it on both sides at the next sync
found: at the review of R-3130, #1953, 2026-12-27.
issue: no
---

**The mechanism.** The first sync adds the row on Tidal and keeps the unread track behind the one it follows there, so the row lands behind it. R-3081 and R-3130 put such a row back by what the skipped sync says is owed rekordbox's place (`pairs.OrderLeft.owed`). A first sync says nothing of it, so the rule is not asked and the whole sync after takes Tidal's order into rekordbox.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: rekordbox at 4, 6, 1, 3, 2 and a Tidal playlist at 4, 1, 3, 2 with 1 served with no title, paired by a sync with rekordbox skipped, then a whole one: both sides end 4, 1, 6, 3, 2, where they end 4, 6, 1, 3, 2 with every track read. Rekordbox at 4, 3, 2, 6, 1 and Tidal at 4, 3, 2, 1 end 4, 3, 2, 1, 6. No track is lost.

Neither R-3051, whose first sync writes rekordbox, nor R-3132 or R-3133, whose skipped sync comes after a whole one and says the row is owed.

**Closes when:** a first sync that skips rekordbox says which rows it added are owed rekordbox's place, or the next one reads them so, driven through `sync pair`. Ledger only, by the board bar: it needs a skipped sync and a track with no title before it, and no track, row or file is lost.
