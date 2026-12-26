---
title: A track taken off Tidal and added again over an old list after a stopped sync pair was finished still has Tidal's own order undo one made in rekordbox
found: at the review of R-3086, #1904, 2026-12-25.
issue: no
---

**The mechanism.** A list that holds the track a sync added is read as from after that add (`pair_stopped.told_since`), and one in none of the orders in doubt ends the doubt. A track that was on Tidal before and was taken off is in lists from before the add too, and those a pair keeps carry no time (`Pair.read_past`), so one of them ends the doubt as it begins.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3086 and after. After a finished stop, track 4 taken off in rekordbox, Tidal put to 2, 1, 3, then 1, 3, 2, all taken by syncs that skipped rekordbox, then 4 added again over 2, 1, 3 served late: both sides end 1, 3, 2, 4 and not 2, 1, 3, 4 as rekordbox was put. No track is lost.

**Closes when:** the readings a pair keeps say when each was made, and only one from after the add tells. Ledger only: it takes a track removed and added again and two orders between, all before a sync that skips no side, and an old list at the end.
