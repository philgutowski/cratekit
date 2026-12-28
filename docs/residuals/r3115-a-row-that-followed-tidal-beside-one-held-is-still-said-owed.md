---
title: Where a sync that skips a side lets one of two tracks Tidal lists with no title or artist follow Tidal and holds the other, the order it keeps says both are owed rekordbox's place, and Tidal's last order is undone
found: at the review of R-3115, #1935, 2026-12-28.
issue: no
---

**The mechanism.** What `_unread_followed` in `src/cratekit/sync/pair_plan.py` follows changes nothing of what it says is still owed, on purpose, since a sync may skip rekordbox. `pair_write` then drops a row the write left where Tidal lists it, but not one that crosses the row held beside it, so the kept order goes on naming both, and the next sync holds the one that had followed.

**Measured cost.** Driven on fakes through `sync pair`: synced whole as 1, 2, 3, 4, then 1 and 3 served with no title; rekordbox put to 1, 4, 3, 2 and a whole sync; rekordbox put to 1, 3, 2, 4 and a sync skipped Tidal; rekordbox put to 5, 1, 4, 3, 2 with 5 added and a sync skipped rekordbox; Tidal put to 4, 1, 2, 3 and a sync skipped Tidal, which held 3 and let 1 follow; 3 read again, Tidal put to 1, 4, 3, 2 and a whole sync. Both sides end 4, 3, 1, 2, 5, where before R-3115 and with every track read they end 1, 4, 3, 2, 5. Of ten other last orders on Tidal, 6 ended worse than before and 4 the same. Before R-3115 the same state was reached with Tidal put to 2, 3, 1, 4 at the fourth sync, and 5 of 26 such scripts ended apart from the read order. Six shorter forms ended as before. No track is lost.

**Closes when:** a row a skipped sync left where Tidal lists it, but for one held beside it, is said owed no more, driven through `sync pair`. Ledger only, by METHOD's rule on song order findings: skipped syncs and tracks with no title come before it, and no track is lost.
