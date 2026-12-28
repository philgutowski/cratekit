---
title: Where rekordbox is back in the last whole sync's order and one of two tracks Tidal listed with no title or artist reads again, the place still owed the other is let go
found: at the review of R-3115, #1935, 2026-12-28.
issue: no
---

**The mechanism.** `_unread_followed` in `src/cratekit/sync/pair_plan.py` holds no place where the sync that owed it moved nothing on Tidal, told by the tracks that read now standing in two orders in what that sync kept. A track that sync could not read was left out of place on Tidal. Once it reads the two orders differ, so an order that was written looks like one never taken, and the other track's row follows Tidal.

**Measured cost.** Driven on fakes through `sync pair`: synced whole as 1, 2, 3, 4, then 2 and 3 served with no title; rekordbox put to 4, 2, 1, 3, Tidal to 2, 4, 3, 1, and a sync skipped Tidal; rekordbox put back and a sync skipped rekordbox, which left Tidal at 2, 1, 4, 3; 3 read again, Tidal put to 2, 1, 3, 4 and a whole sync. Both sides end 2, 1, 3, 4, Tidal's order, as before R-3115 and as with every track read. In 70 scripts aimed at it the condition let go 15 rows, and in 14 the end changed, each time to that of every track read. No track is lost, and no script ended worse than before R-3115 by it.

**Closes when:** the kept order says whether the sync wrote Tidal, or which tracks it could not read, and the rule asks that. Ledger only, by METHOD's rule on song order findings: skipped syncs and tracks with no title come before it.
