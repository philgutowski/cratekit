---
title: Where a sync pair adds a track on Tidal and stops before moving it to its place, and Tidal then lists it with no title or artist, the next whole sync puts it last in rekordbox too
found: at the focused read of the merge of R-3117, #1937, 2026-12-28.
issue: no
---

**The mechanism.** `pair_plan._put_before_unsent` (R-3081) sets a stopped order aside where it moves no track that reads, asking it of the start and the target without the tracks unread now. A stop whose only move was the track it had itself added then reads as moving nothing once that track stops reading, so nothing is finished, and rekordbox follows Tidal, where the add landed last. It asks first that what is owed be known, so on `main` before R-3117 a stopped or skipped second try, which said not known, kept clear of it. R-3117 has that try say what is owed, so it is reached there too. R-3132 is reached by the same setting aside and is another fault, of a second row added beside one owed its place.

**Measured cost.** Driven on fakes through `sync pair`: synced as 1, 2, 3, 4; 5 added first in rekordbox; a sync that skipped rekordbox added it on Tidal and stopped before its first move; then 5 served with no title, and a whole sync. Both sides end 1, 2, 3, 4, 5, the place given in rekordbox undone, on `main` and since R-3117 alike. With the sync tried again first, and stopped again or run with Tidal skipped, `main` ended 5, 1, 2, 3, 4 and R-3117 ends 1, 2, 3, 4, 5. Of 40 scripts built for that shape 16 end worse since R-3117; of 169 others in the same read, and 400 random histories beside them, none does. Where 5 reads throughout, all end right. No track is lost.

**Closes when:** a stopped order is set aside only where no track it moves is one the stop itself added, driven through `sync pair` with one try and with two. Ledger only, by the bar for song order after a stopped sync.
