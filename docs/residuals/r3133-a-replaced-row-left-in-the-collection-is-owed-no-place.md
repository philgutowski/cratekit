---
title: Where a sync that skipped rekordbox added a row last on Tidal behind a track with no title, and a person puts another row of the same recording in for that track with the old one still in the collection, a second skipped sync forgets that the added row is owed its place
found: at the merge review of R-3133, #1956, 2026-12-28.
issue: no
---

**The mechanism.** `pair_write._owed` tells what is owed from the links, and the track's link names the old row for as long as the collection holds it. The order the second skipped sync keeps so says nothing of the row, and the next sync puts it where Tidal lists it, last.

**Measured cost.** Driven on fakes through `sync pair`, the same without R-3133: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, rekordbox skipped; another row put in for 1, the first left in the collection; 1 reads again, Tidal skipped, then a whole sync: both sides end 4, 3, 2, 1, 6, where they end 4, 3, 2, 6, 1 with every track read, or without the second skipped sync. The same where the row was put in before the first skipped sync. No track is lost.

**Closes when:** what is owed is told by the row put in for the linked one, as R-3113 reads a move, driven through `sync pair`. Ledger only, by METHOD's board bar: it takes a skipped sync and a track with no title, and nothing is lost.
